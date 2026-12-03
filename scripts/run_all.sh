#!/bin/bash
# Run the full ML-DSA batch-verification benchmark pipeline end to end:
#   KAT self-tests -> benchmarks (unedited log -> outputs/benchmark.log)
#   -> regenerate the deterministic manifests -> verify them (snapshot
#   skipped mid-run) -> mutation tests -> regenerate ALL manifests
#   (including the snapshot manifest, now that the transcripts are
#   closed) -> verify all three manifests.
# Usage: bash scripts/run_all.sh   (run from the pack directory)
# Exit code is non-zero if any step fails. The runner itself exits
# non-zero on any invariant failure (fail closed: a passing exit means
# the invariants passed, not merely that the runner ran), and this
# script fails fast on that exit code instead of announcing success.
#
# The whole run is also written to outputs/run_all_console.txt
# (snapshot-hashed only, once closed — see below) and printed to the
# terminal. The transcript is produced by piping main() through tee
# (not by exec + process substitution, which can hang the shell at exit
# waiting for the tee process).
#
# Determinism note: results.json and sizes_table.txt are deterministic
# (no timestamps, no randomness -- all randomness comes from seeded
# deterministic hashes -- no absolute paths; PYTHONHASHSEED=0 below and
# sorted JSON keys), so the manifests verify both before and after a
# run. timings.json, benchmark.log and provenance.json contain
# wall-clock measurements / live environment and are NOT deterministic;
# they are recorded unedited and integrity-pinned by the snapshot
# manifest (outputs/SNAPSHOT-SHA256SUMS), which is NEVER byte-compared
# across runs. The KAT self-test log is deterministic (PASS/FAIL
# counts only) and IS manifest-pinned. See MANIFESTS.md.
#
# After the benchmarks, scripts/sync_narrative.py re-syncs the
# reports' timing-dependent sentences to the fresh run's medians
# (it is wired into this script as step 6, AFTER tee has closed
# run_all_console.txt, so the mutation RESULT line is complete),
# then the manifests are regenerated and the narrative check
# (scripts/check_narrative.py) runs against the fresh run's
# reports. The narrative check therefore validates EVERY run, not
# just the committed snapshot: a fresh run whose reports went
# stale fails here instead of shipping. reports/benchmarks.md,
# reports/claim-index.md and index.html carry wall-clock medians,
# so they are sync-managed files pinned by the SNAPSHOT manifest,
# not by the deterministic root manifest (see
# scripts/make_manifests.sh).
#
# Snapshot ordering (why there are two manifest generations): the
# snapshot manifest hashes run_all_console.txt, which tee is still
# writing while main() runs — hashing it mid-run would record a
# half-written file. So main() generates the deterministic manifests
# with SNAPSHOT_TRANSCRIPTS=0 and verifies with --skip-snapshot; the
# final step below, AFTER tee has closed, regenerates all manifests
# with SNAPSHOT_TRANSCRIPTS=1 and verifies all three.
set -euo pipefail

# Never write interpreter bytecode into the repo; fix hash seed so
# output does not depend on interpreter hash randomisation.
export PYTHONDONTWRITEBYTECODE=1
export PYTHONHASHSEED=0

PACK="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PACK"

main() {
    echo "=== mldsa batch-verification benchmarking pack ==="
    echo "pack: . (relative path; absolute paths are never printed)"
    echo "python: $(python3 --version)"
    echo ""

    echo "--- 1. self-tests (unedited log -> outputs/kat_selftest.log) ---"
    set +e
    PYTHONHASHSEED=0 python3 model/selftest.py > outputs/kat_selftest.log 2>&1
    KAT_EXIT=$?
    set -e
    echo "self-test exit code: $KAT_EXIT"
    cat outputs/kat_selftest.log
    if [ "$KAT_EXIT" -ne 0 ]; then
        echo "self-tests FAILED (exit $KAT_EXIT); failing fast --"
        echo "no benchmarks run, no manifests regenerated, no success announced"
        return 1
    fi
    echo ""

    echo "--- 2. run the benchmarks (unedited log -> outputs/benchmark.log) ---"
    # Fail fast on the runner's exit code: it exits non-zero on any
    # invariant failure. Capture it explicitly (set -e would otherwise
    # abort before the log is printed).
    set +e
    PYTHONHASHSEED=0 python3 model/run.py outputs > outputs/benchmark.log 2>&1
    RUNNER_EXIT=$?
    set -e
    echo "runner exit code: $RUNNER_EXIT"
    cat outputs/benchmark.log
    if [ "$RUNNER_EXIT" -ne 0 ]; then
        echo "benchmarks FAILED (exit $RUNNER_EXIT); failing fast --"
        echo "no manifests regenerated, no success announced"
        return 1
    fi
    echo ""

    echo "--- 3. regenerate deterministic manifests (snapshot transcripts pending) ---"
    SNAPSHOT_TRANSCRIPTS=0 bash "$PACK/scripts/make_manifests.sh"
    echo ""

    echo "--- 4. verify digests (root + per-outputs; snapshot skipped mid-run) ---"
    bash "$PACK/scripts/verify_digests.sh" --skip-snapshot
    echo ""

    echo "--- 5. mutation tests (broken parameters must FAIL) ---"
    PYTHONHASHSEED=0 python3 "$PACK/scripts/mutation_tests.py"
    echo ""
    echo "=== run_all.sh main pipeline: ALL STEPS PASSED ==="
}

main "$@" 2>&1 | tee outputs/run_all_console.txt

# Step 6, AFTER tee has closed run_all_console.txt: re-sync the
# reports' timing-dependent sentences to this run's medians.
# (sync reads the mutation RESULT line from the closed console, so
# it cannot run inside main() while tee is still writing.)
echo ""
echo "--- 6. re-sync the narrative to this run's timings ---"
PYTHONHASHSEED=0 python3 "$PACK/scripts/sync_narrative.py"
echo ""
echo "--- 7. regenerate all manifests (snapshot incl. closed transcripts) ---"
SNAPSHOT_TRANSCRIPTS=1 bash "$PACK/scripts/make_manifests.sh"
echo ""
echo "--- 8. verify all three manifests ---"
bash "$PACK/scripts/verify_digests.sh"
echo ""
echo "--- 9. claim pointers + narrative vs this run's outputs ---"
PYTHONHASHSEED=0 python3 "$PACK/scripts/check_claims.py"
PYTHONHASHSEED=0 python3 "$PACK/scripts/check_narrative.py"
echo ""
echo "=== run_all.sh: ALL STEPS PASSED ==="
