"""Published parameters for the ML-DSA batch-verification pack.

Label conventions in this module:
  SECONDARY — a figure taken from the standard, paper, or benchmark
    named in the ``source`` field, not measured in this environment.
  COMPUTED-FROM-PUBLISHED — arithmetic on published anchors (the
    budget model in model/run.py, the toy-model operation counts);
    the toy-model work-unit weights (one SHAKE digest per ExpandA
    unit, 8 modular multiply-adds per arith unit) are this pack's
    modelling choice, not published measurements.
  MEASURED — toy-model outcomes and timings produced locally by
    model/mldsa_model.py (a STRUCTURAL TOY MODEL of ML-DSA
    verification, stdlib-only Python). Toy-model timings are NOT
    production verification latency and must never be presented
    as such.
  EXPLICIT ASSUMPTION — a modelling input stated as an assumption
    (the budget model's 1 s / 3 s / 5 s block intervals; the
    brief's block sizes as scenarios). Not a chain fact.
  CONFIGURATION — a fixed choice of this pack (sample counts,
    seeds, the pinned commit under test).
  UNTESTABLE — a claim this pack could not test; the claim index
    records such claims with no output pointer. (The research
    report uses UNTESTABLE the same way; there is no separate
    UNVERIFIED label anywhere in this pack.)

The benchmark runner (model/run.py) computes block sizes,
operation counts, and budget-model figures from these published
anchors; those results are labelled COMPUTED-FROM-PUBLISHED in
outputs/results.json.

Size conventions (FIPS 204 Table 2 — verified against the standard):
  pk 1312/1952/2592 B, expanded sk 2560/4032/4896 B,
  sig 2420/3309/4627 B for ML-DSA-44/65/87.
  WARNING: several secondary sources print the Dilithium round-3
  (v3.1) sizes instead (sk 2528/4000/4864, sig 2420/3293/4595).
  Those are NOT FIPS 204 sizes and are NOT used anywhere here.
  The runner asserts the FIPS 204 sizes and fails closed on mismatch.

Batch-verification status (the pack's central finding):
  No published random-linear-combination (RLC) batch construction
  for ML-DSA was found in the documented search
  (research/research-report.md section 1). The only published
  ML-DSA batch construction found is Ture & Cenk (ePrint
  2024/1397), which batches signatures from the SAME signer by
  rewriting repeated matrix-vector products as one matrix-matrix
  product. This pack benchmarks that construction, plus shared-A
  caching, against the sequential baseline. RLC is documented as
  an unproven hypothesis only; no RLC verifier is implemented in
  this pack. (Wording note: the RLC sentence is the search-scoped
  claim — the documented ePrint search found none. It is not a
  proof that none exists anywhere.)
"""

from __future__ import annotations

Q = 8380417  # FIPS 204 modulus q
N = 256  # ring degree n

# ---------------------------------------------------------------------------
# ML-DSA parameter sets (FIPS 204 Tables 1-2).
# gamma2 is (q-1)/88 for ML-DSA-44 and (q-1)/32 for ML-DSA-65/87.
# ---------------------------------------------------------------------------
ML_DSA = {
    "ML-DSA-44": {
        "category": 2,
        "k": 4, "l": 4,
        "gamma1": 2 ** 17,
        "gamma2": (Q - 1) // 88,
        "tau": 39,
        "omega": 80,
        "beta": 78,
        "pk_bytes": 1312,
        "sk_bytes": 2560,
        "sig_bytes": 2420,
        "standard": "NIST FIPS 204, Tables 1-2",
        "url": "https://doi.org/10.6028/NIST.FIPS.204",
    },
    "ML-DSA-65": {
        "category": 3,
        "k": 6, "l": 5,
        "gamma1": 2 ** 19,
        "gamma2": (Q - 1) // 32,
        "tau": 49,
        "omega": 55,
        "beta": 196,
        "pk_bytes": 1952,
        "sk_bytes": 4032,
        "sig_bytes": 3309,
        "standard": "NIST FIPS 204, Tables 1-2",
        "url": "https://doi.org/10.6028/NIST.FIPS.204",
    },
    "ML-DSA-87": {
        "category": 5,
        "k": 8, "l": 7,
        "gamma1": 2 ** 19,
        "gamma2": (Q - 1) // 32,
        "tau": 60,
        "omega": 75,
        "beta": 120,
        "pk_bytes": 2592,
        "sk_bytes": 4896,
        "sig_bytes": 4627,
        "standard": "NIST FIPS 204, Tables 1-2",
        "url": "https://doi.org/10.6028/NIST.FIPS.204",
    },
}

# FIPS 204 section 6.3: ML-DSA.Verify(pk, M, sigma, ctx).
# Steps the toy model mirrors structurally: decode, norm check
# (||z||_inf < gamma1 - beta, STRICT — FIPS 204 Algorithm 8 line 13;
# a response with norm exactly gamma1 - beta is REJECTED),
# hint-count check (<= omega), ExpandA(rho), w = A.z - c.t1.2^d,
# w1' = UseHint(h, w), challenge recompute c~' = H(mu, w1'),
# accept iff c~' = c~.
VERIFY_SECTION = "FIPS 204 section 6.3"

# ---------------------------------------------------------------------------
# Published batch-verification results: Ture & Cenk, ePrint 2024/1397.
# Per-level mapping (Dilithium 2/3/5 = ML-DSA-44/65/87), at the
# paper's chosen batch numbers (p = 4, 5, 4):
#   arithmetic-complexity improvements 28.13% / 33.33% / 31.25%
#     (paper Table 16, at p = 4/5/4; the rate varies with the batch
#     number and the signature count — e.g. Table 16 shows Dilithium
#     5 reaching 41.25% at p = 20 for 20 signatures — so these
#     figures are tied to the paper's chosen batch numbers, not
#     universal constants);
#   CPU-cycle-count improvements 49.88% / 56.60% / 61.08%
#     (paper section 4.2 cycle table, batch sizes 4/5/4; measured
#     on the paper's implementation verifying 20 signatures, and
#     stated "respectively" in the abstract).
# This pack uses the per-level figures (not just the minima).
# Applying the cycle improvements to the Karatay/Qanum anchors is
# a cross-source projection (different implementations and
# hardware): the budget-model batch figures are hypothetical
# projections, labelled as such wherever they appear.
# ---------------------------------------------------------------------------
TURE_CENK = {
    "paper": "Ture & Cenk, ePrint 2024/1397",
    "url": "https://eprint.iacr.org/2024/1397",
    "scope": "batch verification of signatures from the same user",
    "arith_improvements_pct": (28.13, 33.33, 31.25),
    "cycle_improvements_pct": (49.88, 56.60, 61.08),
    "batch_numbers": (4, 5, 4),
    "arith_by_level": {
        "ML-DSA-44": 0.2813,
        "ML-DSA-65": 0.3333,
        "ML-DSA-87": 0.3125,
    },
    "cycle_by_level": {
        "ML-DSA-44": 0.4988,
        "ML-DSA-65": 0.5660,
        "ML-DSA-87": 0.6108,
    },
    "arith_min": 0.2813,
    "cycle_min": 0.4988,
    "note": "Per-level mapping: Dilithium 2/3/5 = ML-DSA-44/65/87, "
            "at the paper's chosen batch numbers (4, 5, 4) — "
            "Table 16 and the section 4.2 cycle table, and "
            "'respectively' in the abstract. The minima are "
            "retained as derived invariants only; the model uses "
            "the per-level figures.",
}

# ---------------------------------------------------------------------------
# Published production verification times (SECONDARY; NOT re-measured).
# Karatay 2026: liboqs reference C, Intel i7-1165G7, GCC 14.2 -O3,
# 5,000 iterations, 32-byte messages. ML-DSA-87 was not measured there.
# Qanum 2026: liboqs, aarch64 performance core, ML-DSA-87 only.
# Different hardware — do NOT average, do NOT compare across rows as
# if they were one benchmark. Ed25519 range is the classical baseline.
# ---------------------------------------------------------------------------
REFERENCE_VERIFY_US = {
    "ML-DSA-44": {
        "us": 28.03,
        "source": "Karatay 2026, Table 3.2 (liboqs reference C, "
                  "Intel i7-1165G7, GCC 14.2 -O3, 5,000 iters, 32 B msgs)",
        "url": "https://simadp.com/calculation/article/download/calcv2i1-3/160/4531",
    },
    "ML-DSA-65": {
        "us": 47.43,
        "source": "Karatay 2026, Table 3.2 (liboqs reference C, "
                  "Intel i7-1165G7, GCC 14.2 -O3, 5,000 iters, 32 B msgs)",
        "url": "https://simadp.com/calculation/article/download/calcv2i1-3/160/4531",
    },
    "ML-DSA-87": {
        "us": 166.0,
        "source": "Qanum research data, Zenodo 23721410 (liboqs, "
                  "aarch64 performance core)",
        "url": "https://zenodo.org/records/23721410",
    },
}

# Classical batch-verification baseline (SECONDARY): Ed25519 batch
# verification, curve25519-voi (Go), Intel i7-10510U: 1024 signatures
# in 31.7 ms vs 76.8 ms serial, about a 2.4x speedup.
ED25519_BATCH = {
    "batch_1024_ms": 31.7,
    "serial_1024_ms": 76.8,
    "speedup": 76.8 / 31.7,
    "source": "curve25519-voi PERFORMANCE.md (Go, Intel i7-10510U)",
    "url": "https://deepwiki.com/grass-dev-pa/curve25519-voi-008/1.2-performance-and-security-model",
}

ED25519_VERIFY_US_RANGE = (35.0, 75.0)  # optimised native verifiers

# The "20x worst case" figure is about SIGNING (rejection sampling),
# NOT verification (Riou et al., ePrint 2026/1333, via Lin 2026/1925).
SIGNING_WORST_CASE_MULTIPLE = 20.0

# ---------------------------------------------------------------------------
# Validator budget model (EXPLICIT ASSUMPTIONS, not chain facts).
# postfiatl1v2 has NO fixed block interval: heartbeat default 300 s,
# view timer 30 s doubling to 300 s. The budget model therefore sweeps
# assumed intervals 1 s / 3 s / 5 s and states them as assumptions.
# Block sizes are the brief's 100 / 500 / 1,000 / 2,000 signatures.
# Transaction signatures per block on postfiatl1v2 are UNTESTABLE
# here (no block-size / max-transactions constant was found); the
# sweep covers the brief's sizes as scenarios, not as chain
# measurements.
# Consensus signatures per block are 11 in the core case (1 proposal + q
# prepare votes + q precommit votes, q = 5 for 6 validators —
# postfiatl1v2 docs/architecture/finality.md:14-23). Optional timeout
# ancestry or attendance votes add more, so 11 is the core-case count,
# not an upper bound — still too few for batching to matter. The 30 s view timer and the 300 s heartbeat
# default are SOURCE DEFAULTS from the pinned source; the heartbeat
# block and the block clock apply only to a chain whose genesis
# sets heartbeat_block_activation_height /
# block_clock_activation_height (finality.md:81-95), and the live
# devnet release differs from main since #374 — the three must not
# be presented as interchangeable (see research-report.md §3).
# ---------------------------------------------------------------------------
BLOCK_SIZES = [100, 500, 1000, 2000]
ASSUMED_INTERVALS_S = [1, 3, 5]
BACK_TO_BACK_BLOCKS = 10
CONSENSUS_SIGS_PER_BLOCK = 11  # core case: 1 proposal + 5 prepare + 5 precommit (optional votes add more)
VALIDATORS = 6
QUORUM = 5

# postfiatl1v2 pinned commit (local checkout, verified
# 3 Dec 2026): 6 validators, quorum 5 of 6, ML-DSA-65 via fips204
# crate v0.4.6, no fixed block interval, no batch-verification code.
PFTL1V2_COMMIT = "ee0d5592afcc2d0ccf202d84873526342c3700e0"
PFTL1V2_COMMIT_SHORT = "ee0d559"
PFTL1V2_REPO = "postfiatorg/postfiatl1v2"
FIPS204_CRATE_VERSION = "0.4.6"
# Legacy postfiatd pinned commit (XRPL fork; baseline only).
POSTFIATD_COMMIT_SHORT = "0085a1f"
POSTFIATD_REPO = "postfiatorg/postfiatd"

# ---------------------------------------------------------------------------
# Timing label: the local toy-model timings are NOT production
# performance. This literal is the fail-closed anchor: run.py's
# cross-check compares the recorded label against
# REQUIRED_TIMING_LABEL (defined in run.py), and the mutation tests
# flip this value and must trip xcheck/timing-label-source.
# ---------------------------------------------------------------------------
TIMING_LABEL = ("toy-model local timings (pure-Python structural toy model "
                "of ML-DSA verification); NOT production verification latency")

# Toy-model benchmark configuration (deterministic sample counts).
TOY_CONFIG = {
    "single_reps": 200,
    "block_reps": 3,
    "adversarial_reps": 20,
    "hint_median_fraction": 0.5,
    "poisoned_batch_size": 1000,
    "poisoned_bad_index": 500,
    "seed": 20261203,
}
