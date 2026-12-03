# ML-DSA Batch Verification — Research Report

Condensed from the research prep (3 December 2026). Primary
sources first: FIPS 204, ePrint papers, published benchmarks, and
the postfiatl1v2 / postfiatd source checked out locally. Claims
that could not be verified against a primary source are labelled
UNTESTABLE in the claim index. This report is the research basis
for the pack; the measured and computed claims live in
`reports/claim-index.md`.

## 1. What batch verification for ML-DSA exists

No published random-linear-combination batch-verification
construction for ML-DSA was found in the documented search — that
is the pack's central finding, and it reshapes the whole brief:
a pack that implemented an RLC batch verifier for ML-DSA would be
presenting a novel, unproven construction, not benchmarking an
established one. (Search-scoped claim: the ePrint search below
found none; it is not a proof that none exists anywhere.)

The one published construction is Türe & Cenk, "Efficient Batch
Algorithms for the Post-Quantum Crystals Dilithium Signature Scheme
and Crystals Kyber Encryption Scheme", Cryptology ePrint Archive,
Paper 2024/1397 (https://eprint.iacr.org/2024/1397). Its scope, in
the abstract's own terms, is batch verification of signatures
"from the same user" using Crystals Dilithium. The construction:
the dominant operation in Dilithium verification is the
matrix-vector product with polynomial entries (computing A·z −
c·t). Verifying m signatures from the same signer naively costs m
such products; because the matrix A is the same for all m
signatures (same public key), the m matrix-vector products are
rewritten as one matrix-matrix product, with efficient
matrix-matrix multiplication formulas tuned to the Dilithium
dimensions at each level. The per-signature steps that are not
batched — challenge recomputation (hash), hint application
(UseHint), and the norm checks on z — still run once per
signature. The abstract reports arithmetic-complexity improvements of
28.13%, 33.33%, 31.25% and CPU-cycle-count improvements of
49.88%, 56.60%, 61.08% for Dilithium 2, 3, 5 (= ML-DSA-44, 65,
87) respectively, at the paper's chosen batch numbers (4, 5, 4):
the mapping is in the paper's Table 16 (at p = 4/5/4) and its
section 4.2 cycle table. The percentages are tied to those chosen
batch numbers — Table 16 shows the arithmetic rate varying with
batch number and signature count (e.g. Dilithium 5 reaches 41.25%
at p = 20 for 20 signatures) — and the cycle improvements were
measured on the paper's implementation verifying 20 signatures.
There is no new soundness argument and no probabilistic step: the
batch verifier computes exactly the same values as m sequential
verifications, only with the multiplications regrouped. It accepts
exactly when all m sequential verifications accept. Its
Algorithm 7 returns a per-signature status_i for each signature,
so individual failures ARE identified by the algorithm itself —
the sequential fallback in this pack's toy API is the toy API's
chosen policy, not a requirement of the paper. It is
research-only: not in FIPS 204, and no standardised batch-verification
mode for ML-DSA was found in the NIST/IETF documents reviewed.

The random-linear-combination idea — combine n verification
equations with small random scalars γᵢ, i.e. check
Σ γᵢ(A·sᵢ + eᵢ) ≡ Σ γᵢ·tᵢ (mod q) with γᵢ from a Fiat–Shamir
hash — appears in a Farooq Labs blog post, "Taming Post-Quantum
Witness Bloat: Batching Lattice Signatures with Cross-Input
Aggregation" (https://farooq-labs.web.app/blog/taming-post-quantum-witness-bloat-batching-lattice-signatures-with-cross-input-aggregation,
accessed 3 Dec 2026). That post is informal analysis, not a paper:
no security proof, no implementation, no measurements, and no
citation to a construction that realises the equation for ML-DSA.
It must not be cited as evidence that RLC batch verification for
ML-DSA exists or is sound. A targeted ePrint search (batch
verification + Dilithium, batch verification + lattice signatures,
batch verification + Falcon) returned no other ML-DSA
batch-verification paper. The rest of the hits were threshold
ML-DSA (ePrint 2025/1163), t₀-recovery attacks (ePrint 2024/1373),
and hardware implementations.

Why RLC does not transfer directly from ECDSA/Schnorr to ML-DSA
(grounded in FIPS 204 §6.3): (1) ML-DSA verification is not a
single linear equation — the verifier recomputes a per-signature
challenge hash c̃' = H(μ, w₁'), applies the hint vector through
UseHint (a per-coefficient carry/rounding decision that is
non-linear), and checks ‖z‖∞ < γ₁ − β (strict — FIPS 204
Algorithm 8, line 13) and hint-count ≤ ω per signature. A linear combination of the linear cores produces no
combined w₁', no combined challenge, and no combined hint. (2)
Each signer has a different matrix A (expanded from the per-key
seed ρ), so a linear combination across signers cannot share the
expensive step at all. (3) Even within one signer, a combined
check would need a proof that a bad combination cannot mask an
invalid signature; no such proof exists in the literature found.
(4) A failed batch check carries no information about which
signature is invalid, so any batch design must specify a fallback
and its cost must sit inside the latency budget.

Closest alternatives: Ed25519/Schnorr batch verification is well
established (one multi-scalar multiplication with random scalars;
curve25519-voi verifies 1024 Ed25519 signatures in 31.7 ms vs
76.8 ms serial, ~2.4×, Intel i7-10510U) — classical batching works
because Ed25519 verification is one linear equation per signature.
Falcon batch verification: UNTESTABLE — no construction was found
in this research. Lattice signature aggregation is distinct from
batch verification (aggregation compresses signatures on the wire;
batching only saves verifier CPU). What batching can legitimately
save for ML-DSA today: Türe–Cenk same-signer matrix batching;
caching the expanded matrix A (and its NTT form) per signer; and
parallel verification across cores.

## 2. The RLC hypothesis (unproven — not implemented)

Treated here only as a research hypothesis, because no published
construction was found in the documented search. What an RLC batch
verifier for ML-DSA would need before it could be deployed or even
benchmarked as sound:
(a) a well-defined combined relation — a combined w₁' and a
combined challenge that are actually computable from the batch,
given the per-signature hash and the non-linear UseHint step; (b)
a soundness proof that a passing combined check implies each
individual verification passes with overwhelming probability over
the random scalars, in the presence of the norm and hint-count
checks; (c) a fallback specification with a worst-case cost inside
the block budget; and (d) a reference implementation and
measurements. None of (a)–(d) exists in the literature found.
This pack implements no RLC verifier and benchmarks none. Any
future work that claims an RLC construction must supply (a)–(d)
and be evaluated from scratch.

## 3. The chain being modelled: postfiatl1v2

There are two PFTL chains; the pack models postfiatl1v2 (the live
validator network) and mentions postfiatd only as the legacy
baseline. Repo inspected: postfiatorg/postfiatl1v2, local checkout
at commit ee0d559 ("Add the 3 December handoff (#493)", 3 Dec
2026). Validators: 6, all Foundation-administered on
postfiat-wan-devnet-2; quorum 5 of 6 (q = floor(2n/3)+1, tolerates
f = 1). Consensus: "Consensus v2 (prepare/precommit with a commit
quorum certificate)". A committed block carries 11 consensus
signatures in the core case: 1 proposal + q prepare votes + q precommit
votes (q = 5); optional timeout ancestry or attendance votes add more
(docs/architecture/finality.md:14-23). Block cadence: no
fixed slot interval was found. Scope the cadence facts, because
the source distinguishes three things that must not be presented
as interchangeable (finality.md:81-95): on the live devnet's
release, a certified round starts when an RPC finality submit
reaches a validator; on main since #374, transport-validator-node
adds a block loop to each validator (transactions shared with
every peer, the proposer puts many in one block, a validator that
sees no block within its view timer signs a timeout vote). The
view timer (default 30 s, doubling to 300 s) and the heartbeat
default (300,000 ms = 300 s) are SOURCE DEFAULTS. The heartbeat
block (an empty block after --heartbeat-ms without one) and the
block clock (a proposer time in each block and signed late
attendance votes) apply only to a chain whose genesis sets
heartbeat_block_activation_height / block_clock_activation_height;
a genesis without them hashes, signs and replays exactly as
before. BLOCK_TIME_MAX_FUTURE_DRIFT_MS = 10,000. Implication:
there is no published "N ms per block" budget to model against;
the pack's budget model uses assumed intervals of 1 s / 3 s / 5 s,
stated as assumptions, and the 30 s view timer as the liveness
bound. Signatures: ML-DSA-65 (FIPS 204) for accounts and
validators. Implementation: Rust crate fips204 v0.4.6; all
verification goes through ml_dsa_65_verify /
ml_dsa_65_verify_with_context. No batch-verification code exists
in the repo (grep for batch/Batch in crates/crypto_provider/src/
returns nothing). Per-block consensus signatures are 11 in the core
case (1 proposal + 5 prepare + 5 precommit votes; optional votes add
more) — too few for batching to matter. The volume path is transaction execution
(crates/execution/src/entrypoints.rs), one verify per transaction
signature. Transaction-signature volume per block is UNTESTABLE
here: no block-size / max-transactions-per-block constant was
found.

Legacy postfiatd (commit 0085a1f, XRPL fork): ledgers usually close
every 3–5 seconds; a validator signs one validation per ledger;
verification is STValidation::isValid(). The classical baseline is
one verify per trusted validator per ledger — a trivial load.

## 4. Verification cost drivers and reference performance

FIPS 204 §6.3 ML-DSA.Verify(pk, M, σ, ctx): decode pk (ρ, t₁) and
σ (c̃, z, h); check ‖z‖∞ < γ₁ − β (strict — Algorithm 8, line 13;
a response at exactly γ₁ − β is rejected); check the hint vector
has at most ω non-zero entries; expand Â ← ExpandA(ρ);
reconstruct w ≈ A·z − c·t₁·2^d; apply the hint w₁' ← UseHint(h, w);
recompute the challenge c̃' ← H(μ, w₁'); accept iff c̃' = c̃. Verification
is deterministic, single-pass, with no rejection sampling — unlike
signing, whose rejection sampling is the source of the "20× worst
case" figure (Riou, Park, Anwar, Poschmann & Hutter, ePrint
2026/1333; the 20× figure is about signing, NOT verification).
Matrix expansion (ExpandA) + NTTs + the matrix-vector product
dominate: the NIST PQC 2022 Dilithium update slides state that "in
some cases, 80% of verification is Keccak" (SHAKE expansion of A).
Challenge sampling and hint application are linear in the number
of coefficients and cheap relative to the NTT work; norm checks
are linear scans. Over-norm and wrong-length malformed inputs are
CHEAPER, not slower: the length, norm, and hint-count checks
reject before the expensive NTT work — that claim covers only
those two tested classes; a bad-challenge input passes the
pre-checks and pays the full verification path. The real
adversarial case for a batch verifier is the poisoned batch (one
bad signature forces the fallback).

Reference production times (not re-measured here; do not average
— the 10× spread reflects different liboqs versions, build flags,
and methodology): Karatay 2026 Table 3.2, liboqs reference C,
Intel i7-1165G7, GCC 14.2 -O3, 5,000 iterations, 32-byte messages:
ML-DSA-44 verify 28.03 µs, ML-DSA-65 verify 47.43 µs. Qanum
research data, Zenodo 23721410, liboqs, aarch64 performance core:
ML-DSA-87 verify 166 µs. Optimised native Ed25519 verify is
~35–75 µs — ML-DSA-65 verification is the same order of magnitude,
while signatures are ~38–52× larger (3,309 bytes vs 64 bytes). The
pack's harness is a pure-Python toy model; its timings are NOT
production verification latency and must never be presented as
such — no slowdown factor is claimed. What the toy model
legitimately shows: relative scaling, operation counts, and the
shape of the cost.

FIPS 204 Tables 1–2 (the size anchor): ML-DSA-44 pk 1,312 / sk
2,560 / sig 2,420; ML-DSA-65 pk 1,952 / sk 4,032 / sig 3,309;
ML-DSA-87 pk 2,592 / sk 4,896 / sig 4,627; (k, l) = (4, 4), (6, 5),
(8, 7); τ = 39 / 49 / 60; ω = 80 / 55 / 75; q = 8,380,417,
n = 256. Several secondary sources print Dilithium v3.1 sizes
instead (sk 2,528 / 4,000 / 4,864; sig 2,420 / 3,293 / 4,595) —
those are not FIPS 204 sizes and are not used in this pack.

## 5. Open questions and gaps

1. Batch-size dependence of the Türe–Cenk percentages (the
   published rates hold at the paper's chosen batch numbers 4/5/4
   and vary with batch number and signature count — see Table 16);
   only the per-level figures at the chosen batch numbers are used
   here.
2. Production verification latency of the fips204 crate v0.4.6 on
   validator hardware — the most relevant reference for PFTL, not
   benchmarked in this pack.
3. Transactions per block and the same-signer share of real load
   on postfiatl1v2 — no block-size constant was found; the budget
   model sweeps the brief's sizes as scenarios.
4. A production verification-time variance study (median vs worst
   case for ML-DSA verification) — no published study was found in
   the documented search; the toy model fills the shape of the gap
   only, following Riou et al.'s methodology (per-sample timing,
   quantiles, worst case).
5. Whether a batch-verification construction exists for Falcon
   (FN-DSA), and PQClean-specific ML-DSA benchmark numbers —
   neither was retrieved in this research.
6. Whether the deployment uses the fips204 crate's prepared-key
   acceleration (mldsa-guest-acceleration feature) or the reference
   path — the cost profile differs and the two must not be mixed in
   one measurement.
7. The RLC hypothesis (section 2): a soundness proof, a
   well-defined combined relation, a fallback specification, and a
   reference implementation — none exists in the literature found.
