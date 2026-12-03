# PFTL ML-DSA Batch-Verification Evidence Pack

Can a validator verify blocks of 100, 500, 1,000, and 2,000
ML-DSA-44/65/87 signatures within its block-time budget? This pack
answers with a reproducible, deterministic, stdlib-only harness:
sequential verification vs Türe–Cenk same-signer batch
verification vs shared-A caching, invalid-batch rejection tests,
adversarial worst-case latency, and back-to-back-block budget
modeling — all against published reference times and the pinned
postfiatl1v2 source.

Headline findings:

- **No published random-linear-combination (RLC) batch
  construction for ML-DSA was found in the documented search.**
  The only published construction is Türe & Cenk (ePrint
  2024/1397), same-signer only. No RLC verifier is implemented or
  presented as established in this pack.
- **Sequential verification fits every modelled budget.** Worst
  case, 2,000 ML-DSA-87 signatures take 332.00 ms sequentially
  against even a 1 s assumed interval (published liboqs times);
  batching cuts it to 129.21 ms (a modelled cross-source
  projection, not a measurement). Batching is an optimisation,
  not a necessity.
- **The honest worst case is the poisoned batch:** one bad
  signature forces a full sequential fallback under this pack's
  fallback policy (461.21 ms for 2,000 ML-DSA-87 signatures —
  worse than never batching).
- **Over-norm and wrong-length malformed inputs are cheap:** they
  reject at the pre-checks before any ExpandA work. The expensive
  path is the valid signature. (A bad-challenge input pays the
  full verification path.)
- **postfiatl1v2 has no fixed block interval** (heartbeat default
  300 s; view timer 30 s doubling to 300 s), so all budgets are
  modelled against assumed 1 s / 3 s / 5 s intervals, stated as
  assumptions. Heartbeat default and view timer are source defaults
  from the pinned commit; the heartbeat block and the block clock
  apply only where the genesis sets their activation heights, and
  the live devnet release differs from main since #374 (see
  research-report.md §3). Consensus signatures are 11 per block in
  the core case (optional timeout/attendance votes add more) —
  the volume case is transaction signatures.

## Contents

- `research/research-report.md` — research-first report: the RLC
  investigation, Türe–Cenk, FIPS 204 §6.3 cost drivers, the
  postfiatl1v2 chain facts, and open questions.
- `model/` — the runnable pack:
  - `parameters.py` — published parameter tables with sources
    (FIPS 204 Tables 1–2, Karatay, Qanum, Türe–Cenk).
  - `mldsa_model.py` — structural toy model of ML-DSA verification
    (stdlib-only Python): sequential, cached-A, and Türe–Cenk
    same-signer batch paths, plus adversarial generators.
  - `run.py` — benchmark runner (writes `outputs/`, runs 211
    fail-closed checks).
  - `selftest.py` — 98 deterministic KAT-style self-tests.
- `outputs/` — unedited logs and results: `results.json`
  (deterministic), `sizes_table.txt` (deterministic),
  `timings.json` (wall clock, snapshot-hashed),
  `benchmark.log`, `kat_selftest.log`, `provenance.json`.
- `reports/` — `benchmarks.md`, `claim-index.md` (34 claims with
  exact output pointers), `failure-modes.md`,
  `remediation-guide.md` (severity-ranked).
- `scripts/` — `run_all.sh`, `clean_reproduce.sh`,
  `verify_digests.sh`, `make_manifests.sh`, `mutation_tests.py`,
  `check_claims.py`, `check_narrative.py`, `sync_narrative.py`.
- `CITATIONS.md` — every source for every claim.
- `SHA256SUMS`, `outputs/SHA256SUMS`,
  `outputs/SNAPSHOT-SHA256SUMS`, `MANIFESTS.md` — digests.

## Reproduce

```sh
bash scripts/run_all.sh            # self-tests + benchmarks + manifests + mutations + narrative re-sync + claim/narrative checks
bash scripts/clean_reproduce.sh    # fresh-copy reproduction proof
```

`run_all.sh` runs the whole pipeline end to end, including
re-syncing the reports to the fresh run's timings
(`scripts/sync_narrative.py`) and checking the narrative against
the fresh outputs (`scripts/check_narrative.py`). The manual
equivalents, in pipeline order, are `python3 model/selftest.py`,
`python3 model/run.py outputs`, `python3
scripts/sync_narrative.py`, `bash scripts/make_manifests.sh`,
`bash scripts/verify_digests.sh`, `python3
scripts/check_claims.py`, `python3 scripts/check_narrative.py`,
`python3 scripts/mutation_tests.py`.

Requires Python 3.12 (stdlib only, no dependencies). The
`.github/workflows/reproduce.yml` workflow runs the same pipeline
on every push (fresh clone, committed manifests verified before
any regeneration).

## Toy-model honesty note

The harness is a STRUCTURAL TOY MODEL of ML-DSA verification. It
models the sequence of steps in FIPS 204 §6.3, their order, which
steps are per-signature, and the relative operation counts — using
small deterministic hash/integer work units in place of the real
polynomial arithmetic. It does NOT implement ML-DSA, its timings
are NOT production verification latency, and its challenge is self-consistent by
construction (so a zero response verifies in the toy only — a
pinned limitation, not a claim about real ML-DSA). No slowdown
factor is claimed for the toy's absolute wall clocks: only ratios
between modes and operation counts are meaningful. Production
figures in this pack are cited from the literature, labelled as
such, and never mixed with toy timings; budget-model batch figures
are labelled hypothetical cross-source projections.
