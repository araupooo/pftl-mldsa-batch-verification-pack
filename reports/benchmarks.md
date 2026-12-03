# ML-DSA Batch-Verification Benchmarks

Can a validator verify blocks of 100, 500, 1,000, and 2,000
ML-DSA-44/65/87 signatures within its block-time budget? Short
answer: **yes — sequentially, with room to spare, at published
production speeds; batching is an optimisation, not a necessity.**
The honest complications are (a) no published
random-linear-combination batch construction for ML-DSA was found
in the documented search, so the only published batching is
Türe–Cenk same-signer batching; (b) the live chain has no fixed
block interval, so every budget below is modelled against assumed
intervals, stated as assumptions; and (c) one bad signature per
batch forces a full sequential fallback under this pack's fallback
policy, which is the modelled worst case — not an established
adversarial worst case of the Türe–Cenk construction itself
(the paper's Algorithm 7 returns a per-signature status for each
signature, so the paper's construction does identify individual
failures; the fallback is this toy API's chosen policy).

> All wall-clock figures in this report are toy-model local
> timings (pure-Python structural toy model), NOT production
> verification latency. Production figures are cited from the
> literature and labelled as such. A third category, the
> budget-model batch and poisoned-fallback figures in section 5,
> are HYPOTHETICAL CROSS-SOURCE PROJECTIONS: they apply Türe–Cenk's
> per-level cycle improvements (measured on the paper's
> implementation, 20-signature batches) to the Karatay/Qanum
> reference times (different implementations and hardware). Only
> the sequential budget figures are straightforward multiplication
> of a cited anchor. The three categories — local toy measurements,
> literature figures, modelled projections — are never mixed
> without a label.

## 1. The headline finding: no published RLC construction found

No published random-linear-combination (RLC) batch-verification
construction for ML-DSA was found in the documented search (see
`research/research-report.md` section 1 for the search scope).
The only published ML-DSA batch construction found is Türe & Cenk
(ePrint 2024/1397), which batches signatures **from the same
signer** by rewriting repeated matrix-vector products as one
matrix-matrix product. The Farooq
Labs post that sketches an RLC equation for lattice signatures is
informal analysis — no proof, no implementation, no measurements —
and is not evidence that RLC batch verification for ML-DSA exists
or is sound. This pack therefore benchmarks Türe–Cenk same-signer
batching, shared-A caching, and the sequential baseline, and treats
RLC as an explicitly-labelled unproven hypothesis (see
`research/research-report.md` section 1). No RLC verifier is
implemented in this pack.

## 2. Signature sizes (FIPS 204 Table 2)

| Parameter set | pk | expanded sk | signature |
|---|---|---|---|
| ML-DSA-44 | 1,312 | 2,560 | 2,420 |
| ML-DSA-65 | 1,952 | 4,032 | 3,309 |
| ML-DSA-87 | 2,592 | 4,896 | 4,627 |

All sizes in bytes. Warning: several secondary sources print the
Dilithium round-3 (v3.1) sizes instead (sk 2,528/4,000/4,864, sig
2,420/3,293/4,595). Those are NOT FIPS 204 sizes and are NOT used
here; the harness asserts the FIPS 204 sizes and fails closed on
mismatch.

Block signature bytes alone (n × signature size): 2,000 ML-DSA-87
signatures are 9,254,000 bytes (~9.25 MB) per block; 2,000 ML-DSA-65
signatures are 6,618,000 bytes; 2,000 ML-DSA-44 signatures are
4,840,000 bytes. Hypothesis (not measured): under the modelled
assumptions, the migration cost of ML-DSA for a validator at high
volume would be dominated by bandwidth and storage, not verify CPU —
this compares modelled figures only (signature bytes per block vs
modelled verify time); no network/storage budget and no
validator-hardware measurement were made in this pack, so this is a
hypothesis to test against a real deployment, not a measured conclusion.

## 3. Published production verification times

| Parameter set | Verify time | Source |
|---|---|---|
| ML-DSA-44 | 28.03 µs | Karatay 2026, Table 3.2 (liboqs reference C, Intel i7-1165G7) |
| ML-DSA-65 | 47.43 µs | Karatay 2026, Table 3.2 (liboqs reference C, Intel i7-1165G7) |
| ML-DSA-87 | 166 µs | Qanum research data, Zenodo 23721410 (liboqs, aarch64 perf core) |

Do NOT average these: the ML-DSA-87 figure comes from different
hardware. For scale, optimised native Ed25519 verification is
~35–75 µs — ML-DSA-65 verification (47.43 µs) is the same order of
magnitude. The classical batch baseline is Ed25519 batch
verification at ~2.4× (1024 signatures in 31.7 ms vs 76.8 ms
serial, curve25519-voi, Intel i7-10510U).

Türe & Cenk (ePrint 2024/1397) report arithmetic-complexity
improvements of 28.13%, 33.33%, 31.25% and CPU-cycle-count
improvements of 49.88%, 56.60%, 61.08% for Dilithium 2, 3, 5
(= ML-DSA-44, 65, 87) respectively, at the paper's chosen batch
numbers (4, 5, 4): the mapping is in the paper's Table 16 (at
p = 4/5/4) and its section 4.2 cycle table, and "respectively" in
the abstract. The percentages are tied to those chosen batch
numbers — Table 16 shows the arithmetic rate varying with batch
number and signature count (e.g. Dilithium 5 reaches 41.25% at
p = 20 for 20 signatures) — and the cycle improvements were
measured on the paper's implementation verifying 20 signatures.
This pack uses the per-level figures (not just the minima) in both
the toy-model operation counts and the production budget model.

The widely quoted "20× worst case" figure (Riou et al., ePrint
2026/1333) is about SIGNING (rejection sampling), NOT verification.
Verification has no rejection loop, so the 20× figure does not
transfer. This pack reports per-sample timings (quantiles and max,
not just means) following the same paper's methodology.

## 4. Toy-model operation counts

Work units per block (toy-model units; ExpandA + matrix-vector
product + challenge + UseHint + norm checks):

| Parameter set | n | sequential | cached-A | batch |
|---|---|---|---|---|
| ML-DSA-44 | 100 | 7,700 | 6,116 | 5,666 |
| ML-DSA-44 | 500 | 38,500 | 30,516 | 28,266 |
| ML-DSA-44 | 1,000 | 77,000 | 61,016 | 56,516 |
| ML-DSA-44 | 2,000 | 154,000 | 122,016 | 113,015 |
| ML-DSA-65 | 100 | 9,300 | 6,330 | 5,331 |
| ML-DSA-65 | 500 | 46,500 | 31,530 | 26,531 |
| ML-DSA-65 | 1,000 | 93,000 | 63,030 | 53,032 |
| ML-DSA-65 | 2,000 | 186,000 | 126,030 | 106,033 |
| ML-DSA-87 | 100 | 15,700 | 10,156 | 8,406 |
| ML-DSA-87 | 500 | 78,500 | 50,556 | 41,806 |
| ML-DSA-87 | 1,000 | 157,000 | 101,056 | 83,556 |
| ML-DSA-87 | 2,000 | 314,000 | 202,056 | 167,056 |

The batch path executes synthetic work units with the paper's
published per-level arithmetic improvement imposed as a parameter
(28.13% / 33.33% / 31.25% for ML-DSA-44/65/87) — it is a
structural surrogate for Türe–Cenk's regrouped arithmetic, not a
reimplementation of the paper's matrix-multiplication formulas,
and not the actual Türe–Cenk implementation. The toy work-unit
weights (one SHAKE digest per ExpandA unit, 8 modular
multiply-adds per arith unit) are this pack's modelling choice,
not published measurements.

Batching saves 26–47% of toy-model units versus sequential
(ML-DSA-65 x2000: 186,000 sequential, 126,030 cached-A, 106,033
batch). Cached-A alone saves 32% at ML-DSA-65 x2000 — ExpandA is
30 of 93 units (32%) of a single ML-DSA-65 verify — which is why
caching the expanded matrix A per signer is the largest single
optimisation and the first remediation (see
`reports/remediation-guide.md`).

## 5. Production budget model (computed from published times)

Assumed block intervals 1 s / 3 s / 5 s (EXPLICIT ASSUMPTIONS —
postfiatl1v2 has no fixed block interval; heartbeat default 300 s,
view timer 30 s doubling to 300 s). Heartbeat default and view timer
are source defaults from the pinned commit; the heartbeat block and
the block clock apply only where the genesis sets their activation
heights, and the live devnet release differs from main since #374
(finality.md:81-95) — see research-report.md §3. Sequential time is n × the
published reference verify time; batch time applies the per-level
published Türe–Cenk cycle improvement (49.88% / 56.60% / 61.08%
for ML-DSA-44/65/87) to the same-signer share (fraction 1.0 here;
see the sweep below). Batch figures are HYPOTHETICAL
CROSS-SOURCE PROJECTIONS — the cycle improvements were measured
on the paper's implementation and hardware, the reference times
on Karatay's / Qanum's — not measurements. Only the sequential
figures are direct multiplication of a cited anchor.

| Parameter set | n | sequential (1 s interval) | batch (1 s interval) |
|---|---|---|---|
| ML-DSA-44 | 100 | 2.80 ms | 1.40 ms |
| ML-DSA-44 | 500 | 14.02 ms | 7.02 ms |
| ML-DSA-44 | 1,000 | 28.03 ms | 14.05 ms |
| ML-DSA-44 | 2,000 | 56.06 ms | 28.10 ms |
| ML-DSA-65 | 100 | 4.74 ms | 2.06 ms |
| ML-DSA-65 | 500 | 23.71 ms | 10.29 ms |
| ML-DSA-65 | 1,000 | 47.43 ms | 20.58 ms |
| ML-DSA-65 | 2,000 | 94.86 ms | 41.17 ms |
| ML-DSA-87 | 100 | 16.60 ms | 6.46 ms |
| ML-DSA-87 | 500 | 83.00 ms | 32.30 ms |
| ML-DSA-87 | 1,000 | 166.00 ms | 64.61 ms |
| ML-DSA-87 | 2,000 | 332.00 ms | 129.21 ms |

Every cell fits even the tightest assumed 1 s interval: the worst
case, 2,000 ML-DSA-87 signatures verified sequentially, takes
332.00 ms — 33.2% of a 1 s budget, 11.1% of a 3 s budget. Batching
cuts it to 129.21 ms (modelled cross-source projection, not a
measurement). Sequential verification is NOT the bottleneck at
published speeds; batching is an optimisation, not a necessity.

Same-signer fraction sweep (ML-DSA-65, n=1,000, modelled): with
0% of signatures sharing a signer the batch time is 47.43 ms (no
benefit); at 25% it is 40.72 ms; at 50% it is 34.01 ms; at 75% it
is 27.30 ms; at 100% it is 20.58 ms. Türe–Cenk batching only helps
in proportion to the same-signer share — and the same-signer share
of real transaction load is unverified (see claim C32).

Back-to-back blocks: 10 consecutive blocks of 2,000 ML-DSA-65
signatures take 948.60 ms sequentially against a 10 s budget at
1 s intervals (9.5% utilisation); 411.69 ms batched (modelled
projection). No backlog accumulates at any modelled size or interval.

Poisoned-batch worst case (batch attempt + full sequential
fallback, under this pack's fallback policy): 2,000 ML-DSA-87
signatures take 461.21 ms — still inside a 1 s interval, but it
is worse than never batching (332.00 ms sequential alone). One bad
signature per batch is the modelled worst case, and the fallback
cost must sit inside the budget (see `reports/failure-modes.md`).
It is not an established adversarial worst case of the Türe–Cenk
construction: the paper's Algorithm 7 returns per-signature
statuses, so a construction-level fallback need not re-verify
everything.

Consensus signatures are not the volume case: 11 per block in the core case
(1 proposal + 5 prepare votes + 5 precommit votes, q = 5 for 6
validators — postfiatl1v2 `docs/architecture/finality.md:14-23`);
optional timeout ancestry or attendance votes add more, so 11 is the
core-case count, not an upper bound — batching the 11 core-case votes
saves ~0.30 ms per block (11 ×
47.43 µs × 56.60% modelled saving) against a 30 s view timer.
The volume case is transaction signatures inside a block, and
transactions-per-block is unverified — the sweep above covers the
brief's sizes as scenarios, not as chain measurements.

## 6. Toy-model timings (NOT production latency)

Fastest toy-model operation is adv_malformed_65 (0.001488 ms): an over-norm malformed signature rejected at the norm pre-check before any ExpandA work — over-norm and wrong-length malformed inputs are cheaper than valid ones (see section 7 for the tested classes), because the expensive path is the valid signature.
Slowest toy-model operation is block_2000_87_sequential (580.5 ms): 2,000 sequential ML-DSA-87 verifies.
The slowest toy operation is ~390,141× the fastest — a ratio dominated by the early-exit malformed case, not by any scaling law; read the per-operation table, not the ratio.

<!-- TIMING-TABLE-START -->
| operation | median | reps | p95 | max |
|---|---|---|---|---|
| adv_malformed_65 | 0.001488 ms | 20 | 0.002243 ms | 0.003164 ms |
| verify_single_65_cached | 0.05836 ms | 200 | 0.07912 ms | 0.1478 ms |
| verify_single_44_cold | 0.08304 ms | 200 | 0.1498 ms | 25.56 ms |
| verify_single_44_cached | 0.08411 ms | 200 | 0.1123 ms | 0.1368 ms |
| verify_single_87_cached | 0.09198 ms | 200 | 0.1136 ms | 0.2105 ms |
| verify_single_65_cold | 0.1079 ms | 200 | 0.1842 ms | 0.2322 ms |
| adv_max_hint_65 | 0.1372 ms | 20 | 0.1929 ms | 0.219 ms |
| verify_single_87_cold | 0.1856 ms | 200 | 0.258 ms | 26.71 ms |
| block_100_65_batch | 5.608 ms | 3 | 6.766 ms | 6.766 ms |
| block_100_44_cached_a | 6.254 ms | 3 | 6.568 ms | 6.568 ms |
| block_100_44_batch | 7.655 ms | 3 | 10.48 ms | 10.48 ms |
| block_100_87_batch | 8.243 ms | 3 | 34.92 ms | 34.92 ms |
| block_100_65_cached_a | 8.246 ms | 3 | 8.762 ms | 8.762 ms |
| block_100_44_sequential | 9.067 ms | 3 | 34.29 ms | 34.29 ms |
| block_100_87_cached_a | 9.702 ms | 3 | 9.703 ms | 9.703 ms |
| block_100_65_sequential | 13.33 ms | 3 | 39.37 ms | 39.37 ms |
| block_100_87_sequential | 21.9 ms | 3 | 42.44 ms | 42.44 ms |
| block_500_44_batch | 28.23 ms | 3 | 53.55 ms | 53.55 ms |
| block_500_65_batch | 31.3 ms | 3 | 57.7 ms | 57.7 ms |
| block_500_87_batch | 40.03 ms | 3 | 63.56 ms | 63.56 ms |
| block_500_44_cached_a | 55.55 ms | 3 | 60.1 ms | 60.1 ms |
| block_500_65_cached_a | 59.21 ms | 3 | 67.6 ms | 67.6 ms |
| block_500_44_sequential | 77.03 ms | 3 | 85.76 ms | 85.76 ms |
| block_500_87_cached_a | 78.91 ms | 3 | 79.74 ms | 79.74 ms |
| block_1000_65_batch | 81.21 ms | 3 | 86.83 ms | 86.83 ms |
| block_1000_44_batch | 84.34 ms | 3 | 107 ms | 107 ms |
| block_1000_65_cached_a | 89.95 ms | 3 | 95.01 ms | 95.01 ms |
| block_500_65_sequential | 93.68 ms | 3 | 93.78 ms | 93.78 ms |
| block_1000_44_cached_a | 97.57 ms | 3 | 99.54 ms | 99.54 ms |
| block_1000_87_batch | 106.9 ms | 3 | 119.7 ms | 119.7 ms |
| block_1000_44_sequential | 125.6 ms | 3 | 165.4 ms | 165.4 ms |
| block_1000_87_cached_a | 152.9 ms | 3 | 173.6 ms | 173.6 ms |
| block_1000_65_sequential | 164.9 ms | 3 | 193.8 ms | 193.8 ms |
| block_2000_65_batch | 166.5 ms | 3 | 170.5 ms | 170.5 ms |
| block_500_87_sequential | 172.3 ms | 3 | 178.8 ms | 178.8 ms |
| block_2000_65_cached_a | 178.6 ms | 3 | 182.9 ms | 182.9 ms |
| block_2000_44_batch | 186.1 ms | 3 | 186.2 ms | 186.2 ms |
| block_2000_44_cached_a | 191.4 ms | 3 | 195.3 ms | 195.3 ms |
| block_2000_87_batch | 224.1 ms | 3 | 258 ms | 258 ms |
| adv_poisoned_fallback_1000_65 | 237.5 ms | 3 | 264.7 ms | 264.7 ms |
| block_2000_44_sequential | 271.6 ms | 3 | 281.1 ms | 281.1 ms |
| block_1000_87_sequential | 292.6 ms | 3 | 293.8 ms | 293.8 ms |
| block_2000_87_cached_a | 297.1 ms | 3 | 311 ms | 311 ms |
| block_2000_65_sequential | 331.7 ms | 3 | 381.7 ms | 381.7 ms |
| block_2000_87_sequential | 580.5 ms | 3 | 595.2 ms | 595.2 ms |
<!-- TIMING-TABLE-END -->

Timing notes: single-signature ops use 200 reps; block ops use 3
reps; adversarial ops use 20 reps (poisoned fallback 3 reps).
Medians are of the run that produced the committed
`outputs/timings.json`; a fresh re-run produces slightly different
wall clocks. On the committed run, cold single-verify medians ran 2.96× (ML-DSA-44), 2.28× (ML-DSA-65), and 1.12× (ML-DSA-87) the cited liboqs anchors — the toy's absolute wall clocks happen to land within a few multiples of the anchors on this machine, which is coincidence, not a performance claim: only the RATIOS between modes are meaningful. Per-operation: cached-A single verification is ~1.8× faster than cold-A (ML-DSA-65: 0.05836 ms cached vs 0.1079 ms cold); max-hint verification (0.1372 ms) costs more than a median-hint verification; the poisoned-batch fallback for 1,000 ML-DSA-65 signatures (237.5 ms) costs roughly the batch plus a full sequential re-verification. p95 is a nearest-rank empirical quantile, capped at the observed max (with 3 reps the p95 is the max); medians are the reported statistic.

## 7. Invalid-batch rejection and adversarial latency

All tamper tests fail: a valid toy signature verifies, and a
tampered message, a wrong-key signature, a tampered challenge, an
over-norm response, an over-count hint vector, a wrong-length
encoding, and an empty signature are all rejected, at the
decode / norm / hint-count / challenge stages respectively.
Maximum-hint (ω) and maximum-valid-norm (γ₁−β−1) signatures still
verify — they are the valid worst case, not invalid inputs. A
response at exactly γ₁−β is REJECTED: the norm bound is a strict
inequality (FIPS 204 Algorithm 8, line 13). A poisoned batch of
1,000 signatures with one bad signature is rejected by the batch
verifier, and the sequential fallback identifies the bad signature
at index 500 and accepts the other 999. The batch accepts exactly when all sequential verifications accept, for all-valid and poisoned batches at all three levels. A failed batch on its own
identifies no individual signature in this toy API — that is why
the fallback is mandatory, not optional, here. (The paper's
Algorithm 7 itself returns a per-signature status for each
signature; the no-identification property belongs to this toy API,
not to Türe–Cenk.)

Adversarial latency in the toy model: malformed inputs reject at
the pre-checks in ~0.001488 ms (toy time), before any ExpandA work;
maximum-hint signatures cost more than median-hint ones (UseHint
scales with the hint count); there is no data-dependent loop bound
in verification, so no input class produces a dramatic
median-to-worst-case gap in verification — unlike signing, where
rejection sampling can make one signing operation take up to 20×
the average. Over-norm and wrong-length malformed inputs are
cheaper than valid ones because they reject at the pre-checks —
that claim covers only those two tested classes: a bad-challenge
input passes the pre-checks and pays the full toy verification
path. The one amplification that exists is the
poisoned-batch fallback (see section 5).

## 8. What this pack does not establish

- Production verification latency on validator hardware (the
  `fips204` crate v0.4.6 actually used by postfiatl1v2 was not
  benchmarked here).
- Per-level Türe–Cenk percentages (the mapping is now established
  — Table 16 and the section 4.2 cycle table — but the rates are
  tied to the paper's chosen batch numbers 4/5/4 and vary with
  batch number and signature count).
- Transactions per block or the same-signer share of real load on
  postfiatl1v2.
- Any RLC batch construction for ML-DSA (none found in the
  documented search; the hypothesis section in the research report
  states what a proof would need).
- A production verification-time variance study (no published one
  was found; the toy model fills the shape of the gap only).
