# Severity-Ranked Remediation Guide

Remediations for a validator verifying ML-DSA signatures, ranked
by severity of the failure each one addresses. Every remediation
names the failure mode it fixes (`reports/failure-modes.md`), the
evidence for it, and what to measure after applying it.

## R1 — SEVERITY: CRITICAL — Do not deploy an RLC batch verifier

- **Fixes:** F5 (the RLC trap — silent acceptance).
- **Action:** do not implement or deploy a random-linear-combination
  batch verifier for ML-DSA. No published construction was found
  in the documented search, and there is no soundness proof; a
  combined check that is not proven to imply each individual
  verification could accept a batch containing an invalid signature.
- **Evidence:** claim C06 (no published construction found),
  claim C25 (no RLC verifier in this pack).
- **Measure after:** nothing to measure — the correct outcome is
  the absence of the construction. Any future RLC proposal must
  arrive with a published proof and a reference implementation,
  and must be re-evaluated from scratch.

## R2 — SEVERITY: HIGH — Cache the expanded matrix A per signer (verification caching)

- **Fixes:** F1 (partially — lowers the fallback cost) and the
  dominant cost driver generally.
- **Action:** expand A from the per-key seed ρ once per signer and
  cache it (ideally in NTT domain) across verifications, instead
  of re-expanding per signature. The `fips204` crate's prepared-key
  fast path is the production form of this; determine whether the
  deployment uses the reference path or the accelerated path and
  do not mix them in one measurement.
- **Evidence:** ExpandA is 30 of 93 toy-model units (32%) of a
  single ML-DSA-65 verify; cached-A saves 32% of units at
  ML-DSA-65 x2,000 (186,000 → 126,030, claim C09). The literature
  agrees expansion dominates: "in some cases, 80% of verification
  is Keccak" (Lyubashevsky, NIST PQC 2022).
- **Measure after:** cold-A vs cached-A verification time per
  signature, separately, on the production crate; cache hit rate
  and memory per cached signer.

## R3 — SEVERITY: HIGH — Sequential fallback is mandatory (batch-failure fallback)

- **Fixes:** F1 (poisoned batch).
- **Action:** every batch verifier must specify its fallback
  before deployment: on batch failure, re-verify individually (or
  binary-search the batch) and identify the bad signature(s)
  while accepting the good ones. A failed batch must never accept
  any signature in it, and must never silently drop the good ones
  without a stated policy.
- **Evidence:** claim C22 (fallback identifies index 500, accepts
  999 of 1,000); claim C13 (worst case 461.21 ms for 2,000
  ML-DSA-87 signatures — still inside 1 s, but worse than
  sequential alone).
- **Measure after:** worst-case poisoned-batch latency per block
  size (one bad signature per batch, at every position); the
  fallback's cost must sit inside the per-block budget (R5).

## R4 — SEVERITY: MEDIUM — Batch only within same-signer groups (pre-verification pipelining)

- **Fixes:** F4 (cross-signer batching does nothing).
- **Action:** group signatures by signer before batching and apply
  Türe–Cenk batching within each group only; verify the rest
  sequentially. Pipeline the cheap pre-checks (decode, norm,
  hint-count) ahead of the expensive work so malformed inputs are
  rejected before they enter a batch (pre-verification pipelining).
  Parallelise verification across cores where the validator has
  them — trivially sound, no construction needed.
- **Evidence:** claim C24 (mixed-signer batching raises); claim
  C12 (benefit scales with same-signer share: 47.43 ms at 0% vs
  20.58 ms at 100% for 1,000 ML-DSA-65 signatures); claim C19
  (over-norm and wrong-length malformed inputs reject at the
  pre-checks).
- **Measure after:** the same-signer share of real transaction
  load; the realised batch saving per block; pre-check rejection
  rate and its latency saving.

## R5 — SEVERITY: MEDIUM — Per-block verification budgets (per-block budgets)

- **Fixes:** F6 (no fixed interval) and F1 (fallback cost).
- **Action:** set an explicit per-block verification budget as a
  fraction of the assumed interval (not the whole interval — leave
  headroom for execution, networking, and the fallback), enforce
  it with a block-size or signature-count cap, and alert when
  utilisation crosses it. Use the 30 s view timer as the liveness
  bound, not an invented 1 s budget. Re-measure and re-set the
  budget when the chain publishes a cadence or the transaction
  load changes.
- **Evidence:** claim C11 (worst sequential case 332.00 ms, 33.2%
  of a 1 s interval); claim C14 (10 back-to-back blocks of 2,000
  ML-DSA-65 signatures: 948.60 ms against a 10 s budget);
  claim C13 (poisoned fallback 461.21 ms).
- **Measure after:** per-block verification time (quantiles and
  max, not just means), utilisation against the budget, and the
  count of blocks that hit the fallback path.

## R6 — SEVERITY: MEDIUM — Treat bandwidth as the binding constraint

- **Fixes:** F7 (signature size).
- **Action:** plan block propagation and storage around signature
  bytes, not verify CPU: 2,000 ML-DSA-87 signatures are 9,254,000
  bytes per block (claim C10). If block size becomes the
  constraint, the remedies are block-size limits or protocol-level
  aggregation — a faster verifier does not fix bandwidth.
- **Evidence:** claim C10 (block bytes); claim C11 (verify CPU
  fits every modelled budget).
- **Measure after:** bytes per block attributable to signatures;
  propagation delay vs block size.

## R7 — SEVERITY: LOW — Budget for valid signatures, not invalid ones

- **Fixes:** F2 (malformed inputs are cheap) and F3 (valid worst
  case is bounded).
- **Action:** size the verification budget on valid signatures at
  maximum hint weight and maximum valid norm, not on malformed inputs
  (which reject at the pre-checks) and not on signing-variance
  figures (the 20× figure is about signing, not verification).
  Report per-sample timings with quantiles and max.
- **Evidence:** claim C19 (over-norm and wrong-length malformed
  inputs cheaper); claim C20 (max-hint costlier than median-hint);
  claim C18 (max-hint and max-valid-norm still verify).
- **Measure after:** per-sample verification times at maximum hint
  weight on the production crate; p95 and max vs median.
