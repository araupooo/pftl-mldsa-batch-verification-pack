# Failure Modes

What can go wrong with ML-DSA batch verification on a validator,
what the toy model shows about each failure, and what it costs.
Severity is judged by validator impact: latency-budget breach
first, silent acceptance second (the toy model cannot produce the
second — see F5).

## F1. Poisoned batch: one bad signature forces the full fallback

- **Mechanism:** a batch verifier that accepts exactly when all
  signatures verify cannot identify the bad one from the batch
  result alone. A single invalid signature in a batch of n forces
  re-verification of all n individually (or a binary search over
  the batch, which still costs O(n) in the worst case).
- **Toy-model evidence:** a poisoned batch of 1,000 ML-DSA-65
  signatures with one bad signature is rejected by the batch
  verifier; the fallback identifies the bad signature at index 500
  and accepts the other 999 (claim C22).
- **Production cost (modelled):** batch + full sequential fallback
  for 2,000 ML-DSA-87 signatures is 461.21 ms — worse than never
  batching (332.00 ms). An attacker who can get one bad signature
  into every batch turns batching into a slowdown and can force
  worst-case latency on every block. This is the modelled cost of
  this pack's fallback policy, not an established adversarial worst
  case of the Türe–Cenk construction (the paper's Algorithm 7
  returns per-signature statuses).
- **Severity: HIGH.** Mitigation: sequential fallback is mandatory
  (remediation R3); bound the fallback by capping the batch size
  and by pre-filtering cheaply-rejectable signatures before
  batching (malformed inputs reject at the pre-checks — see F2).

## F2. Malformed inputs: cheap to reject, not a latency attack

- **Mechanism:** length checks, the ||z||∞ norm check, and the
  hint-count check all reject before the expensive ExpandA / NTT
  work. The expensive path is the VALID signature. (Scope: this
  covers the tested over-norm and wrong-length classes — a
  bad-challenge input passes the pre-checks and pays the full
  verification path; see claim C19.)
- **Toy-model evidence:** over-norm and wrong-length signatures
  reject at the pre-checks with fewer work units than a valid
  signature (claim C19); a malformed ML-DSA-65 signature rejects
  in ~0.0014 ms of toy time, the fastest operation measured.
- **Severity: LOW.** Do not budget for invalid signatures as if
  they cost as much as valid ones; do budget for the valid ones.
  (The one exception is a signature that passes all pre-checks
  and fails only at the challenge recompute — it pays the full
  cost. That is the poisoned-batch case, F1.)

## F3. Maximum-hint / maximum-valid-norm signatures: the valid worst case

- **Mechanism:** a signature at the ω hint cap does the maximum
  UseHint work; a response at γ₁ − β − 1 is the largest the
  verifier accepts (the norm bound is strict — a response at
  exactly γ₁ − β is rejected, FIPS 204 Algorithm 8 line 13).
  Both are valid inputs.
- **Toy-model evidence:** maximum-hint and maximum-valid-norm signatures
  verify (claim C18); maximum-hint costs more than median-hint
  (claim C20).
- **Severity: LOW.** The extra cost is bounded and small (ω ≤ 80
  hint coefficients out of k·256). Verification has no rejection
  loop and no data-dependent loop bound, so no input class
  produces a dramatic median-to-worst-case gap in verification.
  The "20× worst case" figure in the literature is about SIGNING,
  not verification, and must not be used as a verification budget
  factor.

## F4. Cross-signer batching silently does nothing

- **Mechanism:** Türe–Cenk batching requires one matrix A, i.e.
  one signer. A batch of signatures from different signers cannot
  share the expensive step at all — each signer has a different A
  (expanded from the per-key seed ρ). Attempting to batch across
  signers either raises an error or silently degrades to
  sequential verification.
- **Toy-model evidence:** batching signatures from two signers
  raises an error (claim C24); the modelled batch benefit scales
  with the same-signer fraction (claim C12: 47.43 ms at 0%
  same-signer share vs 20.58 ms at 100% for 1,000 ML-DSA-65
  signatures).
- **Severity: MEDIUM.** A deployment that batches blindly across
  signers gains nothing and pays the batching machinery's cost.
  Batch only within same-signer groups; measure the same-signer
  share of real load before promising any saving (claim C32:
  unverified).

## F5. The RLC trap: batching without a soundness argument

- **Mechanism:** a random-linear-combination batch check for
  ML-DSA has no published construction found in the documented
  search, and no soundness proof.
  ML-DSA verification is not a single linear equation: the
  per-signature challenge hash, the non-linear UseHint step, and
  the per-signature norm checks do not combine linearly. A
  combined check that is not proven to imply each individual
  verification could accept a batch containing an invalid
  signature — silent acceptance, the worst validator failure.
- **Evidence:** no published RLC construction was found (claim
  C06); no RLC verifier is implemented in this pack (claim C25).
- **Severity: CRITICAL (as a design error).** Do not deploy an
  RLC batch verifier for ML-DSA without a published soundness
  proof. Treat RLC as a research hypothesis only (research
  report section 2).

## F6. No fixed block interval: the budget is an assumption

- **Mechanism:** postfiatl1v2 has no fixed slot interval. Blocks
  are produced on proposal/heartbeat, not on a fixed clock. Scope
  the cadence facts: the 30 s view timer (doubling to 300 s) and
  the 300 s heartbeat default are source defaults; the heartbeat
  block and the block clock apply only to a chain whose genesis
  sets heartbeat_block_activation_height /
  block_clock_activation_height, and the live devnet release
  differs from main since #374 (finality.md:81-95).
  Any "N ms per block" budget is a modelling choice, not a chain
  parameter.
- **Evidence:** the budget model in this pack sweeps assumed
  intervals of 1 s / 3 s / 5 s and states them as assumptions
  (claim C11); all modelled cases fit even the 1 s interval.
- **Severity: MEDIUM.** A validator that hard-codes a 1 s budget
  against a chain with no fixed interval is guarding against a
  number it invented. Use the 30 s view timer as the liveness
  bound and the back-to-back-block model (claim C14) for
  throughput; re-measure when the chain publishes a cadence.

## F7. Signature size: the bandwidth failure, not the CPU failure

- **Mechanism:** 2,000 ML-DSA-87 signatures are 9,254,000 bytes
  per block of signature data alone (claim C10). At high
  transaction volume the binding constraint is block propagation
  and storage, not verification CPU (332.00 ms worst case,
  claim C11) — on the modelled assumptions: no network/storage
  budget or validator-hardware measurement was made, so this is a
  comparison of the modelled figures, not a measured deployment
  fact.
- **Severity: MEDIUM.** Verification batching does not fix
  bandwidth. If block size becomes the constraint, the remedies
  are block-size limits, signature compression at the protocol
  level, or threshold/aggregated schemes — not a faster verifier.
