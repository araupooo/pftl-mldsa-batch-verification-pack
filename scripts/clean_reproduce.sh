#!/bin/bash
# Prove reproducibility: copy the pack to a fresh temp directory, wipe
# all generated outputs there, re-run the whole pipeline, and compare
# every DETERMINISTIC regenerated file byte-for-byte against the
# originals. Timing artifacts (timings.json, benchmark.log,
# provenance.json) are NOT byte-compared -- wall-clock values and live
# environment change every run by design -- and are instead
# structurally checked (same operations, same sample counts, all
# values numeric and positive) and integrity-pinned by the snapshot
# manifest (outputs/SNAPSHOT-SHA256SUMS), which is verified against
# the committed files BEFORE any regeneration and is NEVER
# byte-compared against another run's snapshot manifest.
#
# Phase 1b proves the fail-closed fix: the copied (committed)
# manifests are verified against the copied files BEFORE any output
# is wiped or regenerated, so a drifted committed state cannot
# acquire new matching digests and pass. The committed narrative
# (reports vs committed timings) and claim-index pointers are checked
# there too, against the committed snapshot.
#
# The pipeline itself now re-syncs the narrative and checks it after
# every regeneration (scripts/run_all.sh steps 6 and 9), so the
# narrative check is valid against a fresh run as well as the
# committed snapshot — phase 1c still checks the committed pair
# here, and phase 3's run_all.sh checks the regenerated pair there.
#
# Pristine-copy rule (run #17, 2 Dec 2026): the copy MUST be the
# committed snapshot, not the working tree. The CI workflow runs
# the full pipeline in place before this script, so by the time
# phase 1 runs the working tree already holds fresh wall-clock
# timings whose medians legitimately differ from the committed
# ones. Copying the working tree made phase 1c check the reports
# against fresh timings and fail on any runner whose medians round
# differently (Azure: FAILED "committed narrative does NOT match
# committed timings", while the workflow's own check on the same
# committed files passed). With a .git present the copy is taken
# from `git archive HEAD`; without one (standalone staging dir)
# the working tree IS the snapshot and cp -r is correct.
#
# Phase 2 proves the manifest carry-forward fix: the temp copy is made
# into a git checkout (git init) WITH a .git directory present, and the
# regenerated root manifest is diffed against the committed one. If
# make_manifests.sh leaked ./.git/* entries into the manifest, this
# phase fails.
#
# Usage: bash scripts/clean_reproduce.sh   (run from the pack directory)
# The report is written to outputs/clean_reproduce.log (snapshot-hashed
# only, once closed — see scripts/make_manifests.sh) and printed to the
# terminal. While the run is in progress the report lives in a temp file
# outside the pack (see the note at the top of the script) and is
# installed into outputs/ only when complete. Exits non-zero on any
# mismatch. The temp copy is removed on exit. After main() finishes,
# the snapshot manifest is regenerated for the new clean_reproduce.log
# and all three manifests verified.
set -euo pipefail

export PYTHONDONTWRITEBYTECODE=1
export PYTHONHASHSEED=0

PACK="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PACK"

# The run log is written OUTSIDE the pack while the run is in
# progress, and installed into outputs/ only when complete. If
# main() tee'd straight into outputs/clean_reproduce.log, phase 1's
# `cp -r` would copy a half-written log into the temp copy while
# the snapshot manifest still hashes the previous complete log —
# and phase 1b would (correctly) fail the run on the mismatch.
# A log file in the pack is therefore always complete: the previous
# run's, until this run installs its own at the end.

main() {
    FAIL=0
    TMP="$(mktemp -d /tmp/mldsa-repro.XXXXXX)"
    trap 'rm -rf "$TMP"' EXIT
    COPY="$TMP/pack"

    echo "=== clean_reproduce.sh: fresh-temp-copy reproducibility proof ==="
    echo "pack: . (relative path; absolute paths are never printed)"
    echo "temp copy: <mktemp dir>/pack"
    echo ""
    echo "--- 1. copy pack to temp dir (COMMITTED snapshot) ---"
    echo "With a .git present the copy comes from git archive HEAD,"
    echo "never from the working tree (see the header note): the"
    echo "workflow runs the pipeline in place first, so the working"
    echo "tree may already hold fresh timings. Without .git the"
    echo "working tree IS the snapshot, so cp -r is correct."
    mkdir -p "$COPY"
    if [ -d "$PACK/.git" ]; then
        git -C "$PACK" archive HEAD | tar -x -C "$COPY"
        echo "copied from git archive HEAD (committed snapshot)"
    else
        cp -r "$PACK"/. "$COPY"/
        echo "copied (no .git; working tree is the snapshot)"
    fi
    echo ""

    echo "--- 1b. verify the COMMITTED manifests before any regeneration ---"
    echo "The copied manifests must match the copied files as committed;"
    echo "a mismatch here means the committed state itself is inconsistent,"
    echo "and no regeneration may paper over it."
    if (cd "$COPY" && sh scripts/verify_digests.sh > "$TMP/phase1b.log" 2>&1); then
        echo "committed manifests verify (before regeneration)"
    else
        echo "FAILED: committed manifests do NOT verify before regeneration"
        cat "$TMP/phase1b.log"
        FAIL=1
    fi
    echo "--- 1c. check the COMMITTED narrative and claim pointers ---"
    echo "Reports must match the COMMITTED timings (the snapshot), and"
    echo "every claim-index output pointer must resolve. Checked here,"
    echo "before regeneration; the pipeline's own run_all.sh checks"
    echo "the regenerated pair again in phase 3."
    if (cd "$COPY" && PYTHONHASHSEED=0 python3 scripts/check_claims.py > "$TMP/phase1c-claims.log" 2>&1); then
        echo "committed claim-index pointers resolve"
    else
        echo "FAILED: committed claim-index pointers do NOT all resolve"
        cat "$TMP/phase1c-claims.log"
        FAIL=1
    fi
    if (cd "$COPY" && PYTHONHASHSEED=0 python3 scripts/check_narrative.py > "$TMP/phase1c-narrative.log" 2>&1); then
        echo "committed narrative matches committed timings"
    else
        echo "FAILED: committed narrative does NOT match committed timings"
        cat "$TMP/phase1c-narrative.log"
        FAIL=1
    fi
    echo ""

    echo "--- 2. wipe generated outputs in the temp copy ---"
    rm -f "$COPY/outputs/benchmark.log" "$COPY/outputs/results.json" \
          "$COPY/outputs/sizes_table.txt" "$COPY/outputs/timings.json" \
          "$COPY/outputs/provenance.json" "$COPY/outputs/kat_selftest.log" \
          "$COPY/outputs/SHA256SUMS" "$COPY/outputs/SNAPSHOT-SHA256SUMS" \
          "$COPY/outputs/run_all_console.txt" \
          "$COPY/outputs/clean_reproduce.log"
    rm -f "$COPY/SHA256SUMS" "$COPY/MANIFESTS.md"
    echo "wiped outputs/*, SHA256SUMS, MANIFESTS.md"
    echo ""

    echo "--- 3. re-run the whole pipeline in the temp copy ---"
    if (cd "$COPY" && bash scripts/run_all.sh > /dev/null 2>&1); then
        echo "run_all.sh in temp copy: exit 0"
    else
        echo "run_all.sh in temp copy: FAILED (non-zero exit)"
        FAIL=1
    fi
    echo ""

    echo "--- 4. byte-compare DETERMINISTIC regenerated files ---"
    compare() {
        local rel="$1"
        if cmp -s "$PACK/$rel" "$COPY/$rel"; then
            echo "IDENTICAL $rel"
            echo "  SHA-256: $(sha256sum "$PACK/$rel" | awk '{print $1}')"
        else
            echo "MISMATCH $rel"
            FAIL=1
        fi
    }
    compare outputs/results.json
    compare outputs/sizes_table.txt
    compare outputs/kat_selftest.log
    echo ""

    echo "--- 4b. structural check of TIMING artifacts (not byte-compared) ---"
    if PYTHONHASHSEED=0 python3 - "$PACK/outputs/timings.json" "$COPY/outputs/timings.json" <<'PYEOF'
import json, sys
def structure(path):
    with open(path) as f:
        data = json.load(f)
    struct = {}
    for op, stats in data["timings"].items():
        struct[op] = stats["reps"]
        assert all(isinstance(v, (int, float)) and v > 0
                   for v in stats["samples_ms"]), op
        assert stats["median_ms"] > 0, op
    # Rankings must be stable across runs: the slowest operation
    # (block_2000_87_sequential, hundreds of ms) is separated from the
    # next by ~1.6x, so it is stable across machines; the fastest
    # operation (adv_malformed_65 — a malformed signature rejected
    # at the norm pre-check before any ExpandA work) is separated
    # from the next by ~40x, so it is stable too.
    assert data["rankings"]["slowest"]["op"] == "block_2000_87_sequential", data["rankings"]["slowest"]
    assert data["rankings"]["fastest"]["op"] == "adv_malformed_65", data["rankings"]["fastest"]
    return struct
a = structure(sys.argv[1])
b = structure(sys.argv[2])
assert a == b, f"timing structure differs: {set(a.items()) ^ set(b.items())}"
print(f"timings.json structure identical: {len(a)} timed operations, "
      f"same rep counts, all samples numeric and positive, "
      f"rankings agree (slowest block_2000_87_sequential, fastest adv_malformed_65)")
PYEOF
    then
        echo "timing structure check passed"
    else
        echo "FAILED: timing structure check"
        FAIL=1
    fi
    if grep -q "RESULT: all .* checks PASSED" "$COPY/outputs/benchmark.log" \
       && grep -q "RESULT: all .* KAT self-tests PASSED" "$COPY/outputs/kat_selftest.log"; then
        echo "regenerated logs contain the passing RESULT lines"
    else
        echo "FAILED: regenerated logs lack the passing RESULT lines"
        FAIL=1
    fi
    echo ""

    echo "--- 5. regenerate the manifests in the temp copy and diff ---"
    echo "(The snapshot manifest is NOT diffed: fresh wall clocks"
    echo "legitimately change its hashes — it also pins the"
    echo "sync-managed narrative files, which scripts/sync_narrative.py"
    echo "rewrote for the fresh timings. Only the deterministic"
    echo "manifests are byte-compared.)"
    (cd "$COPY" && SNAPSHOT_TRANSCRIPTS=1 bash scripts/make_manifests.sh > /dev/null 2>&1)
    if cmp -s "$PACK/SHA256SUMS" "$COPY/SHA256SUMS"; then
        echo "IDENTICAL SHA256SUMS (root manifest)"
    else
        echo "MISMATCH SHA256SUMS (root manifest)"
        diff "$PACK/SHA256SUMS" "$COPY/SHA256SUMS" || true
        FAIL=1
    fi
    if cmp -s "$PACK/outputs/SHA256SUMS" "$COPY/outputs/SHA256SUMS"; then
        echo "IDENTICAL outputs/SHA256SUMS (per-outputs manifest)"
    else
        echo "MISMATCH outputs/SHA256SUMS (per-outputs manifest)"
        diff "$PACK/outputs/SHA256SUMS" "$COPY/outputs/SHA256SUMS" || true
        FAIL=1
    fi
    echo ""

    echo "--- 6. manifest check WITH a .git present (carry-forward fix) ---"
    (cd "$COPY" && git init -q . && git add -A && git -c user.email=repro@example.invalid -c user.name=repro commit -qm "repro snapshot")
    echo "temp copy is now a git checkout (.git present, committed)"
    (cd "$COPY" && SNAPSHOT_TRANSCRIPTS=1 bash scripts/make_manifests.sh > /dev/null 2>&1)
    if cmp -s "$PACK/SHA256SUMS" "$COPY/SHA256SUMS"; then
        echo "IDENTICAL SHA256SUMS with .git present (no .git entries leaked)"
    else
        echo "MISMATCH SHA256SUMS with .git present"
        diff "$PACK/SHA256SUMS" "$COPY/SHA256SUMS" | head -20 || true
        FAIL=1
    fi
    if grep -q '^\.git\| \./\.git/' "$COPY/SHA256SUMS"; then
        echo "FAIL: regenerated manifest contains .git paths"
        FAIL=1
    else
        echo "no .git paths in regenerated manifest"
    fi
    if (cd "$COPY" && bash scripts/verify_digests.sh > /dev/null 2>&1); then
        echo "verify_digests.sh passes in the git checkout"
    else
        echo "FAILED: verify_digests.sh fails in the git checkout"
        FAIL=1
    fi
    echo ""

    if [ "$FAIL" -eq 0 ]; then
        echo "=== clean_reproduce.sh: REPRODUCIBLE — deterministic outputs byte-identical, timing structure identical ==="
    else
        echo "=== clean_reproduce.sh: FAILED — see MISMATCH lines above ==="
        return 1
    fi
}

CLEAN_LOG_TMP="$(mktemp /tmp/mldsa-cleanrepro-log.XXXXXX)"
# (No EXIT trap here: main() installs its own trap, which would
# replace it. The file is removed explicitly after install below;
# on a failed run it simply stays in /tmp, which is ephemeral.)
main "$@" 2>&1 | tee "$CLEAN_LOG_TMP"

# Install the finished log into the pack (atomically for the next
# run's snapshot), then regenerate the snapshot manifest for the new
# log and verify all three manifests. (A failure here fails the
# whole script.)
cp "$CLEAN_LOG_TMP" "$PACK/outputs/clean_reproduce.log"
rm -f "$CLEAN_LOG_TMP"
echo ""
echo "--- post-run: install finished log, regenerate snapshot manifest ---"
SNAPSHOT_TRANSCRIPTS=1 bash "$PACK/scripts/make_manifests.sh" > /dev/null 2>&1
bash "$PACK/scripts/verify_digests.sh"
echo "snapshot manifest regenerated and verified"
