# Citations

Every measured or specification-derived claim in this pack traces
to one of the sources below. All sources were read or verified live
on 2026-12-03 (WIB) / 2026-12-02 (UTC), or checked in the local
source checkouts named. Labels in `reports/claim-index.md`:
SECONDARY (figure from the source, not re-measured),
COMPUTED-FROM-PUBLISHED (arithmetic on the anchors),
MEASURED (this pack's toy-model harness), UNTESTABLE (could not
be tested here).

## Standards

1. NIST FIPS 204, *Module-Lattice-Based Digital Signature
   Standard*, 13 August 2024, DOI 10.6028/NIST.FIPS.204 —
   https://csrc.nist.gov/pubs/fips/204/final
   — §6.3 ML-DSA.Verify; Algorithm 8, line 13 (the norm bound is
   STRICT: return [‖z‖∞ < γ₁ − β] — a response at exactly γ₁ − β
   is rejected); Tables 1–2 (pk 1312/1952/2592,
   sk 2560/4032/4896, sig 2420/3309/4627; (k, l) = (4, 4), (6, 5),
   (8, 7); τ = 39/49/60; ω = 80/55/75; q = 8,380,417, n = 256).
   Claims C01, C02, C18.
2. NIST IR 8547 (final, 27 Oct 2026) — post-quantum transition
   timeline (context only; no claim in the index rests on it).

## Batch verification

3. Nazlı Deniz Türe and Murat Cenk, "Efficient Batch Algorithms
   for the Post-Quantum Crystals Dilithium Signature Scheme and
   Crystals Kyber Encryption Scheme", Cryptology ePrint Archive,
   Paper 2024/1397, 2024 — https://eprint.iacr.org/2024/1397
   — Same-signer batch verification by rewriting m matrix-vector
   products as one matrix-matrix product. Per-level mapping
   (Dilithium 2/3/5 = ML-DSA-44/65/87) at the paper's chosen batch
   numbers (4, 5, 4): arithmetic-complexity improvements 28.13% /
   33.33% / 31.25% (Table 16) and CPU-cycle-count improvements
   49.88% / 56.60% / 61.08% (section 4.2 cycle table, 20-signature
   batches; "respectively" in the abstract). The rates are tied to
   the chosen batch numbers (Table 16 shows the arithmetic rate
   varying with batch number and signature count). Algorithm 7
   returns a per-signature status_i for each signature. Claims
   C05, C31.
4. Farooq Labs, "Taming Post-Quantum Witness Bloat: Batching
   Lattice Signatures with Cross-Input Aggregation" —
   https://farooq-labs.web.app/blog/taming-post-quantum-witness-bloat-batching-lattice-signatures-with-cross-input-aggregation
   (accessed 3 Dec 2026) — INFORMAL analysis only: no proof, no
   implementation, no measurements. Cited as the source of the
   RLC sketch, not as evidence that RLC batching for ML-DSA
   exists or is sound. Claim C06.
5. Riou, Park, Anwar, Poschmann & Hutter, "Apples, oranges, and
   signatures: Pitfalls and methodology in ML-DSA benchmarking",
   IACR ePrint Archive 2026/1333 —
   https://eprint.iacr.org/2026/1333
   — The "20× worst case" figure is about SIGNING (rejection
   sampling), NOT verification; methodology guidance (fixed input
   sets, per-sample timing, quantiles and worst cases).
   PQShield summary: https://pqshield.com/benchmarking-ml-dsa-pitfalls-and-methodology/
6. curve25519-voi PERFORMANCE.md (Ed25519 batch verification) —
   https://deepwiki.com/grass-dev-pa/curve25519-voi-008/1.2-performance-and-security-model
   — 1024 Ed25519 signatures in 31.7 ms vs 76.8 ms serial
   (Intel i7-10510U), ~2.4×. Claim C15.

## Benchmarks

7. Melike Karatay, "A Computational Benchmark of Standardized
   Lattice-Based Post-Quantum Signature Schemes", *Calculation*
   2(1):26–33 (2026) —
   https://simadp.com/calculation/article/download/calcv2i1-3/160/4531
   — Table 3.2: liboqs reference C, Intel i7-1165G7, GCC 14.2 -O3,
   5,000 iterations, 32-byte messages; ML-DSA-44 verify 28.03 µs,
   ML-DSA-65 verify 47.43 µs. Claim C03.
8. Qanum research data, Zenodo record 23721410 (2026-10-28) —
   https://zenodo.org/records/23721410
   — liboqs, aarch64 performance core: ML-DSA-87 verify 166 µs.
   Different hardware from item 7; do not average. Claim C04.
9. Lyubashevsky, "CRYSTALS-Dilithium Update", NIST PQC 2022 —
   https://CSRC.NIST.gov/csrc/media/Presentations/2022/crystals-dilithium-update/images-media/session-1-lyubashevsky-crystals-dilithium-pqc2022.pdf
   — "In some cases, 80% of verification is Keccak" (SHAKE
   expansion of A dominates verification).
10. Ed25519 verification ~35–75 µs (optimised native verifiers):
    ed25519-wasm benchmarks —
    https://www.00f.net/2026/06/17/ed25519-wasm-signatures/ ;
    pqc-vc-rust performance results —
    https://deepwiki.com/humuhimi/pqc-vc-rust/7.2-performance-results
    (ML-DSA-44 verify 31.9 µs vs Ed25519 34.8 µs, same harness).
    Context for claim C15.

## PFTL source (local checkouts, verified 3 Dec 2026)

11. postfiatorg/postfiatl1v2 @ ee0d559 ("Add the 3 December
    handoff (#493)") — `docs/status/network-status.md:30–34`
    (6 validators, quorum 5 of 6, ML-DSA-65),
    `docs/architecture/finality.md:14–23` (1 proposal + q prepare
    votes + q precommit votes = 11 consensus signatures for q = 5,
    before optional timeout ancestry or attendance),
    `docs/architecture/finality.md:81–95` (live devnet release vs
    main since #374; view timer 30 s doubling to 300 s;
    heartbeat_block_activation_height and
    block_clock_activation_height are genesis-set),
    `docs/status/master-state.md:94` (heartbeat default
    300,000 ms), `crates/types/src/block_clock_types.rs:31`
    (BLOCK_TIME_MAX_FUTURE_DRIFT_MS = 10,000), `Cargo.lock`
    (fips204 0.4.6), `crates/crypto_provider/src/` (no
    batch-verification code). Claims C07, C16.
12. postfiatorg/postfiatd @ 0085a1f (merge of PR #50) —
    `src/xrpld/consensus/ConsensusParms.h:81–87`
    (ledgerMIN_CONSENSUS 1950 ms, ledgerIDLE_INTERVAL 15 s),
    `src/libxrpl/protocol/STValidation.cpp:123–139`
    (validation verification). Claim C08.
13. XRPL.org, Ledgers / Ledger Close Times —
    https://jakeatripple.github.io/xrpl-dev-portal/ledgers.html
    — new ledger versions "usually close about every 3 to 5
    seconds". Claim C08.

## Cross-checks (sizes, section numbers)

14. Lamarr Labs FIPS 204 field guide —
    https://fieldguide.lamarrlabs.com/FIPS-204-(ML-DSA)
15. PyCryptodome ML-DSA docs —
    https://www.pycryptodome.org/src/signature/mldsa
16. GHSA-CP57-FQ8G-QH6V (libcrux ML-DSA norm-check bug) —
    https://www.ox.security/ox-radar/cve/GHSA-CP57-FQ8G-QH6V/
    — evidence that the ‖z‖∞ check is load-bearing.
