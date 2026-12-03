"""Benchmark runner: published ML-DSA tables + toy-model batch verification.

Produces, in the output directory given on the command line:
  results.json    — DETERMINISTIC: FIPS 204 size tables, toy-model
                    operation counts per parameter set / block size /
                    mode, block byte totals, the production budget
                    model computed from published reference verify
                    times, same-signer sweeps, poisoned-fallback
                    costs, and toy-demo outcomes (tamper, adversarial,
                    batch equivalence, fallback identification).
                    Byte-compared across runs.
  sizes_table.txt — DETERMINISTIC human-readable size table.
  timings.json    — NON-DETERMINISTIC: local wall-clock medians for
                    the toy model only. Snapshot-hashed, never
                    byte-compared. NOT production latency.
  provenance.json — NON-DETERMINISTIC: live environment of the run.

Then runs the fail-closed checks (check_parameter_tables +
cross_check). Exit 0 iff every check passes; the runner prints
"RESULT: all N checks PASSED" on success and fails closed otherwise.

Usage: python3 model/run.py <outdir>   (run from the pack directory)
"""

from __future__ import annotations

import json
import math
import platform
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import mldsa_model as M  # noqa: E402
import parameters as P  # noqa: E402

# Fail-closed anchor: the timing label recorded in results.json and
# in parameters.py must equal this literal exactly. The mutation
# tests flip the label in either place and must trip the checks.
REQUIRED_TIMING_LABEL = (
    "toy-model local timings (pure-Python structural toy model "
    "of ML-DSA verification); NOT production verification latency"
)

MODES = ("sequential", "cached_a", "batch")
SAME_SIGNER_FRACTIONS = (0.0, 0.25, 0.5, 0.75, 1.0)

CHECKS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    CHECKS.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'} {name}" + (f" — {detail}" if detail else ""))


# ---------------------------------------------------------------------------
# Budget model (production, computed from published reference times).
# ---------------------------------------------------------------------------

def production_ms(param: str, n: int, mode: str,
                  same_signer_fraction: float = 1.0) -> float:
    """Modelled production verification time for a block of n sigs.

    Sequential: n x the published reference verify time. Batch: the
    same-signer share gets the PER-LEVEL published Ture-Cenk cycle
    improvement for this parameter set (49.88% / 56.60% / 61.08%
    for ML-DSA-44/65/87, at the paper's chosen batch numbers
    4/5/4); the cross-signer share gets no benefit.
    Cached-A has no published production number and is NOT modelled
    here (it is measured only in the toy model). All figures are
    modelled from literature, not measured on production code — and
    the batch figures are HYPOTHETICAL CROSS-SOURCE PROJECTIONS:
    they apply Ture-Cenk's cycle improvements (measured on the
    paper's implementation, 20-signature batches) to the Karatay /
    Qanum reference times (different implementations and hardware).
    Only the sequential figures are straightforward multiplication
    of a cited anchor.
    """
    us = P.REFERENCE_VERIFY_US[param]["us"]
    if mode == "sequential":
        return n * us / 1000.0
    if mode == "batch":
        f = same_signer_fraction
        return n * us * (1.0 - P.TURE_CENK["cycle_by_level"][param] * f) / 1000.0
    raise ValueError(f"no production model for mode {mode!r}")


def poisoned_fallback_ms(param: str, n: int) -> float:
    """Worst case: batch attempt + full individual re-verification."""
    return production_ms(param, n, "batch") + production_ms(param, n, "sequential")


# ---------------------------------------------------------------------------
# Fail-closed checks
# ---------------------------------------------------------------------------

def check_parameter_tables() -> bool:
    """Published anchors vs literals (no results yet)."""
    print("--- parameter-table checks ---")
    # FIPS 204 Table 2 sizes (the pack's central anchor).
    for name, pk, sk, sig in (
            ("ML-DSA-44", 1312, 2560, 2420),
            ("ML-DSA-65", 1952, 4032, 3309),
            ("ML-DSA-87", 2592, 4896, 4627)):
        s = P.ML_DSA[name]
        check(f"tables/{name.lower()}-sizes",
              s["pk_bytes"] == pk and s["sk_bytes"] == sk
              and s["sig_bytes"] == sig,
              f"pk {s['pk_bytes']} sk {s['sk_bytes']} sig {s['sig_bytes']}")
    # FIPS 204 Table 1 parameters.
    for name, k, l, tau, omega in (
            ("ML-DSA-44", 4, 4, 39, 80),
            ("ML-DSA-65", 6, 5, 49, 55),
            ("ML-DSA-87", 8, 7, 60, 75)):
        s = P.ML_DSA[name]
        check(f"tables/{name.lower()}-params",
              s["k"] == k and s["l"] == l and s["tau"] == tau
              and s["omega"] == omega,
              f"(k,l)=({s['k']},{s['l']}) tau={s['tau']} omega={s['omega']}")
    check("tables/q-8380417", P.Q == 8380417)
    check("tables/n-256", P.N == 256)
    # Published reference verify times.
    check("tables/karatay-44-verify",
          P.REFERENCE_VERIFY_US["ML-DSA-44"]["us"] == 28.03)
    check("tables/karatay-65-verify",
          P.REFERENCE_VERIFY_US["ML-DSA-65"]["us"] == 47.43)
    check("tables/qanum-87-verify",
          P.REFERENCE_VERIFY_US["ML-DSA-87"]["us"] == 166.0)
    # Ture-Cenk per-level figures (Dilithium 2/3/5 = ML-DSA-44/65/87,
    # at the paper's chosen batch numbers 4/5/4): arithmetic
    # improvements 28.13/33.33/31.25% (Table 16), cycle improvements
    # 49.88/56.60/61.08% (section 4.2 cycle table), stated
    # "respectively" in the abstract. The minima are retained as
    # derived invariants; the model uses the per-level figures.
    check("tables/ture-cenk-arith-by-level",
          P.TURE_CENK["arith_by_level"] == {
              "ML-DSA-44": 0.2813, "ML-DSA-65": 0.3333,
              "ML-DSA-87": 0.3125}
          and P.TURE_CENK["arith_improvements_pct"]
          == (28.13, 33.33, 31.25)
          and P.TURE_CENK["batch_numbers"] == (4, 5, 4),
          "arith by level 28.13/33.33/31.25% at batch numbers 4/5/4")
    check("tables/ture-cenk-cycle-by-level",
          P.TURE_CENK["cycle_by_level"] == {
              "ML-DSA-44": 0.4988, "ML-DSA-65": 0.5660,
              "ML-DSA-87": 0.6108}
          and P.TURE_CENK["cycle_improvements_pct"]
          == (49.88, 56.60, 61.08),
          "cycle by level 49.88/56.60/61.08%")
    check("tables/ture-cenk-arith-min",
          P.TURE_CENK["arith_min"] == 0.2813
          and min(P.TURE_CENK["arith_improvements_pct"]) == 28.13)
    check("tables/ture-cenk-cycle-min",
          P.TURE_CENK["cycle_min"] == 0.4988
          and min(P.TURE_CENK["cycle_improvements_pct"]) == 49.88)
    check("tables/ture-cenk-arith-range",
          P.TURE_CENK["arith_improvements_pct"] == (28.13, 33.33, 31.25))
    check("tables/ture-cenk-cycle-range",
          P.TURE_CENK["cycle_improvements_pct"] == (49.88, 56.60, 61.08))
    # Ed25519 batch baseline: 76.8 / 31.7 = 2.42x.
    check("tables/ed25519-batch-2-4x",
          abs(P.ED25519_BATCH["speedup"] - 76.8 / 31.7) < 1e-9
          and 2.4 < P.ED25519_BATCH["speedup"] < 2.5)
    # Budget-model scaffolding.
    check("tables/block-sizes-100-500-1000-2000",
          P.BLOCK_SIZES == [100, 500, 1000, 2000])
    check("tables/assumed-intervals-1-3-5",
          P.ASSUMED_INTERVALS_S == [1, 3, 5])
    check("tables/validators-6-quorum-5",
          P.VALIDATORS == 6 and P.QUORUM == 5)
    check("tables/pftl1v2-commit-ee0d559",
          P.PFTL1V2_COMMIT_SHORT == "ee0d559")
    check("tables/fips204-crate-0-4-6",
          P.FIPS204_CRATE_VERSION == "0.4.6")
    check("tables/params-count-3", len(P.ML_DSA) == 3)
    check("tables/timing-label-source",
          P.TIMING_LABEL == REQUIRED_TIMING_LABEL)
    return all(ok for _, ok, _ in CHECKS)


def cross_check(results: dict) -> bool:
    """Recorded results vs recomputation from parameters.py + model."""
    print("--- cross-checks against results.json ---")
    start = len(CHECKS)
    # Signature sizes recomputed.
    for param, spec in P.ML_DSA.items():
        rec = results["sig_sizes"][param]
        check(f"xcheck/sig-{param}",
              rec["pk_bytes"] == spec["pk_bytes"]
              and rec["sk_bytes"] == spec["sk_bytes"]
              and rec["sig_bytes"] == spec["sig_bytes"],
              f"recorded {rec}")
    # Operation counts recomputed for every param / size / mode.
    for param in P.ML_DSA:
        for n in P.BLOCK_SIZES:
            for mode in MODES:
                expected = M.block_units(param, n, mode)
                rec = results["op_counts"][param][str(n)][mode]
                check(f"xcheck/opcount-{param}-{n}-{mode}",
                      rec == expected,
                      f"recorded total {rec['total']} vs {expected['total']}")
    # Block byte totals recomputed.
    for param, spec in P.ML_DSA.items():
        for n in P.BLOCK_SIZES:
            rec = results["block_bytes"][param][str(n)]
            check(f"xcheck/blockbytes-{param}-{n}",
                  rec == n * spec["sig_bytes"],
                  f"recorded {rec} vs {n * spec['sig_bytes']}")
    # Budget model recomputed.
    for param in P.ML_DSA:
        for n in P.BLOCK_SIZES:
            for interval in P.ASSUMED_INTERVALS_S:
                rec = results["budget"][param][str(n)][str(interval)]
                seq = production_ms(param, n, "sequential")
                bat = production_ms(param, n, "batch")
                check(f"xcheck/budget-{param}-{n}-{interval}s",
                      abs(rec["sequential_ms"] - seq) < 1e-9
                      and abs(rec["batch_ms"] - bat) < 1e-9
                      and rec["sequential_fits"] == (seq < interval * 1000)
                      and rec["batch_fits"] == (bat < interval * 1000),
                      f"seq {rec['sequential_ms']:.2f} batch {rec['batch_ms']:.2f}")
    # Back-to-back blocks: 10 consecutive blocks.
    for param in P.ML_DSA:
        rec = results["back_to_back"][param]
        for interval in P.ASSUMED_INTERVALS_S:
            n = 2000
            seq10 = 10 * production_ms(param, n, "sequential")
            check(f"xcheck/backtoback-{param}-{interval}s",
                  abs(rec[str(interval)]["sequential_ms_10_blocks"] - seq10) < 1e-9
                  and rec[str(interval)]["sequential_fits"]
                  == (seq10 < 10 * interval * 1000))
    # Same-signer sweep recomputed (ML-DSA-65, n=1000).
    for f in SAME_SIGNER_FRACTIONS:
        rec = results["same_signer_sweep"]["ML-DSA-65"]["1000"][str(f)]
        expected = production_ms("ML-DSA-65", 1000, "batch",
                                 same_signer_fraction=f)
        check(f"xcheck/sweep-65-1000-f{f}",
              abs(rec - expected) < 1e-9, f"recorded {rec} vs {expected}")
    # Poisoned-fallback worst case recomputed.
    for param in P.ML_DSA:
        for n in P.BLOCK_SIZES:
            rec = results["poisoned_fallback_ms"][param][str(n)]
            check(f"xcheck/poisoned-{param}-{n}",
                  abs(rec - poisoned_fallback_ms(param, n)) < 1e-9)
    # Toy-demo outcomes.
    demos = results["demos"]
    for param in P.ML_DSA:
        tamper = demos["tamper"][param]
        check(f"xcheck/tamper-{param}-valid",
              tamper["valid"]["accepted"] is True)
        for name in ("message_tamper", "wrong_key", "challenge_tamper",
                     "over_norm_z", "over_hint_count", "wrong_length",
                     "empty_sig"):
            check(f"xcheck/tamper-{param}-{name}",
                  tamper[name]["accepted"] is False,
                  f"stage {tamper[name]['reject_stage']}")
    adv = demos["adversarial"]
    for param in P.ML_DSA:
        check(f"xcheck/adv-{param}-max-hint-accepts",
              adv[param]["max_hint"]["accepted"] is True)
        # Maximum VALID norm is gamma1-beta-1 (FIPS 204 Algorithm 8
        # line 13: strict inequality); a response at exactly
        # gamma1-beta must REJECT at the norm stage.
        check(f"xcheck/adv-{param}-max-z-accepts",
              adv[param]["max_z_norm"]["accepted"] is True)
        check(f"xcheck/adv-{param}-eq-z-rejects",
              adv[param]["eq_z_norm"]["accepted"] is False
              and adv[param]["eq_z_norm"]["reject_stage"] == "norm",
              f"stage {adv[param]['eq_z_norm']['reject_stage']}")
        for name in ("over_norm_z", "over_hint_count", "bad_challenge",
                     "wrong_length", "empty", "truncated",
                     "trailing_bytes"):
            check(f"xcheck/adv-{param}-{name}-rejects",
                  adv[param][name]["accepted"] is False)
        # Over-norm and wrong-length malformed inputs are CHEAPER
        # (early exit before ExpandA) — this claim covers ONLY
        # these two tested classes: a bad-challenge input pays the
        # full toy verification path (see claim C19).
        check(f"xcheck/adv-{param}-malformed-cheaper",
              adv[param]["over_norm_z"]["units_total"]
              < adv[param]["valid"]["units_total"]
              and adv[param]["wrong_length"]["units_total"]
              < adv[param]["valid"]["units_total"])
        # Max-hint costs more than median-hint.
        check(f"xcheck/adv-{param}-max-hint-costlier",
              adv[param]["max_hint"]["units_total"]
              > adv[param]["valid"]["units_total"])
    for param in P.ML_DSA:
        be = demos["batch_equivalence"][param]
        check(f"xcheck/batch-equiv-{param}",
              be["valid_batch_accepted"] is True
              and be["valid_all_sequential_accepted"] is True
              and be["poisoned_batch_accepted"] is False
              and be["poisoned_all_sequential_accepted"] is False
              and be["batch_accepts_iff_all_sequential_accept"] is True)
        fb = demos["poisoned_fallback"][param]
        check(f"xcheck/fallback-{param}",
              fb["bad_indices"] == [500]
              and fb["n_accepted"] == 999
              and fb["fallback_used"] is True)
        check(f"xcheck/cached-equiv-{param}",
              demos["cached_equivalence"][param] is True)
    check("xcheck/mixed-signer-raises",
          demos["mixed_signer_raises"] is True)
    check("xcheck/rlc-verifier-absent",
          demos["rlc_verifier_absent"] is True)
    # Timing labels: recorded label and source label vs the anchor.
    check("xcheck/timing-label-source",
          P.TIMING_LABEL == REQUIRED_TIMING_LABEL)
    check("xcheck/timing-label",
          results["timing_label"] == REQUIRED_TIMING_LABEL)
    return all(ok for _, ok, _ in CHECKS[start:])


def compute_rankings(timings: dict) -> dict:
    """Fastest/slowest toy-model operation by median wall clock.

    Reused by scripts/check_narrative.py so the reports' ranking
    claims are recomputed from the committed timings, never hardcoded.
    """
    order = sorted(
        ({"op": op, "median_ms": v["median_ms"]}
         for op, v in timings.items()),
        key=lambda e: e["median_ms"],
    )
    return {"fastest": order[0], "slowest": order[-1], "order": order}


# ---------------------------------------------------------------------------
# Demos (deterministic outcomes; no wall clock involved)
# ---------------------------------------------------------------------------

def run_demos() -> dict:
    tamper: dict = {}
    adversarial: dict = {}
    batch_equivalence: dict = {}
    poisoned_fallback: dict = {}
    cached_equivalence: dict = {}
    for param in P.ML_DSA:
        seed = M.signer_seed(1)
        msg = M.message(1)
        valid = M.make_signature(param, seed, msg)
        msg_tamper = M.make_signature(param, seed, msg)
        wrong_key = M.make_signature(param, seed, msg)
        wrong_key["signer_seed"] = M.signer_seed(99)
        challenge_tamper = M.make_signature(param, seed, msg)
        challenge_tamper["challenge"] = b"\x00" * 16
        over_norm = M.make_signature(param, seed, msg)
        spec = P.ML_DSA[param]
        over_norm["z_norm"] = spec["gamma1"] - spec["beta"] + 1
        over_hint = M.make_signature(param, seed, msg)
        over_hint["hint_count"] = spec["omega"] + 1
        wrong_length = M.make_signature(param, seed, msg)
        wrong_length["sig_bytes"] = spec["sig_bytes"] - 1

        def outcome(sig, verify_msg=None):
            r = M.verify_one(sig, msg=verify_msg)
            return {"accepted": r["accepted"],
                    "reject_stage": r["reject_stage"],
                    "units_total": r["units"]["total"]}

        tamper[param] = {
            "valid": outcome(valid),
            "message_tamper": outcome(valid, verify_msg=b"tampered-tx"),
            "wrong_key": outcome(wrong_key),
            "challenge_tamper": outcome(challenge_tamper),
            "over_norm_z": outcome(over_norm),
            "over_hint_count": outcome(over_hint),
            "wrong_length": outcome(wrong_length),
            "empty_sig": outcome({}),
        }
        adv = M.gen_adversarial(param)
        adversarial[param] = {name: outcome(sig)
                              for name, sig in adv.items()}
        # Batch equivalence: batch accepts iff all sequential accept.
        sigs = [M.make_signature(param, seed, M.message(i))
                for i in range(100)]
        b_valid = M.verify_block_batch(sigs)
        s_valid = M.verify_block_sequential(sigs)
        poisoned = M.gen_poisoned_batch(param, 100, 50)
        b_pois = M.verify_block_batch(poisoned)
        s_pois = M.verify_block_sequential(poisoned)
        batch_equivalence[param] = {
            "valid_batch_accepted": b_valid["accepted"],
            "valid_all_sequential_accepted": s_valid["accepted"],
            "poisoned_batch_accepted": b_pois["accepted"],
            "poisoned_all_sequential_accepted": s_pois["accepted"],
            "batch_accepts_iff_all_sequential_accept":
                (b_valid["accepted"] == s_valid["accepted"]
                 and b_pois["accepted"] == s_pois["accepted"]),
        }
        n = P.TOY_CONFIG["poisoned_batch_size"]
        bad = P.TOY_CONFIG["poisoned_bad_index"]
        fb = M.verify_block_batch_with_fallback(
            M.gen_poisoned_batch(param, n, bad))
        poisoned_fallback[param] = {
            "n": n, "bad_index": bad,
            "bad_indices": fb["bad_indices"],
            "n_accepted": fb["n_accepted"],
            "fallback_used": fb["fallback_used"],
            "batch_units_total": M.verify_block_batch(
                M.gen_poisoned_batch(param, n, bad))["units"]["total"],
            "fallback_units_total": fb["units"]["total"],
            "sequential_units_total":
                M.block_units(param, n, "sequential")["total"],
        }
        cached_equivalence[param] = (
            M.verify_block_cached_a(sigs)["accepted"]
            == M.verify_block_sequential(sigs)["accepted"]
            and M.verify_block_cached_a(sigs)["n_accepted"]
            == M.verify_block_sequential(sigs)["n_accepted"])
    try:
        M.verify_block_batch([
            M.make_signature("ML-DSA-65", M.signer_seed(1), M.message(1)),
            M.make_signature("ML-DSA-65", M.signer_seed(2), M.message(2))])
        mixed_raises = False
    except ValueError:
        mixed_raises = True
    return {
        "tamper": tamper,
        "adversarial": adversarial,
        "batch_equivalence": batch_equivalence,
        "poisoned_fallback": poisoned_fallback,
        "cached_equivalence": cached_equivalence,
        "mixed_signer_raises": mixed_raises,
        "rlc_verifier_absent": not hasattr(M, "rlc_verify"),
    }


# ---------------------------------------------------------------------------
# Timing helpers
# ---------------------------------------------------------------------------

def p95_bounded(samples: list[float]) -> float:
    """Bounded empirical p95: nearest-rank quantile, capped at the
    observed maximum.

    Nearest-rank: sort ascending, take element ceil(0.95 * n) (1-based).
    By construction the result is an OBSERVED sample, so it can never
    exceed the max — unlike statistics.quantiles(..., n=20)[-1],
    whose exclusive estimator interpolates/extrapolates above the max
    (with 3 samples it reported p95 above the observed max for 37 of
    this pack's 45 operations). With 3 reps the p95 IS the max, which
    is honest: a 3-sample tail estimate carries no information beyond
    the max. Medians remain the reported statistic; p95 is shown for
    shape only, never as a bound.
    """
    ordered = sorted(samples)
    rank = math.ceil(0.95 * len(ordered))
    return min(ordered[max(rank, 1) - 1], ordered[-1])


def _time_op(fn, reps: int) -> dict:
    samples = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - t0) * 1000.0)
    return {
        "reps": reps,
        "samples_ms": samples,
        "median_ms": statistics.median(samples),
        "min_ms": min(samples),
        "max_ms": max(samples),
        "p95_ms": p95_bounded(samples),
    }


def measure_timings() -> dict:
    cfg = P.TOY_CONFIG
    timings: dict = {}
    # Per-signature verify: cold (ExpandA every time) vs cached-A.
    for param in P.ML_DSA:
        seed = M.signer_seed(1)
        sig = M.make_signature(param, seed, M.message(1))
        timings[f"verify_single_{param[-2:]}_cold"] = _time_op(
            lambda s=sig: M.verify_one(s), cfg["single_reps"])
        cache: dict = {}
        M.verify_one(sig, a_cache=cache)  # warm the cache
        timings[f"verify_single_{param[-2:]}_cached"] = _time_op(
            lambda s=sig, c=cache: M.verify_one(s, a_cache=c),
            cfg["single_reps"])
    # Block verify: sequential vs cached-A vs Ture-Cenk batch.
    for param in P.ML_DSA:
        seed = M.signer_seed(1)
        full = [M.make_signature(param, seed, M.message(i))
                for i in range(max(P.BLOCK_SIZES))]
        for n in P.BLOCK_SIZES:
            sigs = full[:n]
            timings[f"block_{n}_{param[-2:]}_sequential"] = _time_op(
                lambda s=sigs: M.verify_block_sequential(s),
                cfg["block_reps"])
            timings[f"block_{n}_{param[-2:]}_cached_a"] = _time_op(
                lambda s=sigs: M.verify_block_cached_a(s),
                cfg["block_reps"])
            timings[f"block_{n}_{param[-2:]}_batch"] = _time_op(
                lambda s=sigs: M.verify_block_batch(s),
                cfg["block_reps"])
    # Adversarial timings (ML-DSA-65, the chain's level).
    param = "ML-DSA-65"
    adv = M.gen_adversarial(param)
    timings["adv_max_hint_65"] = _time_op(
        lambda: M.verify_one(adv["max_hint"]), cfg["adversarial_reps"])
    timings["adv_malformed_65"] = _time_op(
        lambda: M.verify_one(adv["over_norm_z"]), cfg["adversarial_reps"])
    poisoned = M.gen_poisoned_batch(
        param, cfg["poisoned_batch_size"], cfg["poisoned_bad_index"])
    timings["adv_poisoned_fallback_1000_65"] = _time_op(
        lambda: M.verify_block_batch_with_fallback(poisoned),
        cfg["block_reps"])
    return timings


# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

def build_results() -> dict:
    demos = run_demos()
    op_counts = {}
    block_bytes = {}
    for param, spec in P.ML_DSA.items():
        op_counts[param] = {
            str(n): {mode: M.block_units(param, n, mode)
                     for mode in MODES}
            for n in P.BLOCK_SIZES}
        block_bytes[param] = {str(n): n * spec["sig_bytes"]
                              for n in P.BLOCK_SIZES}
    budget = {}
    for param in P.ML_DSA:
        budget[param] = {}
        for n in P.BLOCK_SIZES:
            budget[param][str(n)] = {}
            for interval in P.ASSUMED_INTERVALS_S:
                seq = production_ms(param, n, "sequential")
                bat = production_ms(param, n, "batch")
                budget[param][str(n)][str(interval)] = {
                    "sequential_ms": seq,
                    "batch_ms": bat,
                    "sequential_fits": seq < interval * 1000,
                    "batch_fits": bat < interval * 1000,
                    "sequential_utilization_pct":
                        100.0 * seq / (interval * 1000),
                    "batch_utilization_pct":
                        100.0 * bat / (interval * 1000),
                }
    back_to_back = {}
    for param in P.ML_DSA:
        back_to_back[param] = {}
        for interval in P.ASSUMED_INTERVALS_S:
            seq10 = 10 * production_ms(param, 2000, "sequential")
            bat10 = 10 * production_ms(param, 2000, "batch")
            back_to_back[param][str(interval)] = {
                "sequential_ms_10_blocks": seq10,
                "batch_ms_10_blocks": bat10,
                "sequential_fits": seq10 < 10 * interval * 1000,
                "batch_fits": bat10 < 10 * interval * 1000,
            }
    sweep = {"ML-DSA-65": {"1000": {
        str(f): production_ms("ML-DSA-65", 1000, "batch",
                              same_signer_fraction=f)
        for f in SAME_SIGNER_FRACTIONS}}}
    poisoned_ms = {
        param: {str(n): poisoned_fallback_ms(param, n)
                for n in P.BLOCK_SIZES}
        for param in P.ML_DSA}
    return {
        "sig_sizes": {
            param: {"pk_bytes": spec["pk_bytes"],
                    "sk_bytes": spec["sk_bytes"],
                    "sig_bytes": spec["sig_bytes"],
                    "k": spec["k"], "l": spec["l"],
                    "tau": spec["tau"], "omega": spec["omega"],
                    "gamma1": spec["gamma1"],
                    "category": spec["category"]}
            for param, spec in P.ML_DSA.items()},
        "op_counts": op_counts,
        "block_bytes": block_bytes,
        "budget": budget,
        "back_to_back": back_to_back,
        "same_signer_sweep": sweep,
        "poisoned_fallback_ms": poisoned_ms,
        "demos": demos,
        "anchors": {
            "karatay_44_verify_us": {
                "us": P.REFERENCE_VERIFY_US["ML-DSA-44"]["us"],
                "basis": "Karatay 2026, Table 3.2 (liboqs reference C, "
                         "Intel i7-1165G7)",
            },
            "karatay_65_verify_us": {
                "us": P.REFERENCE_VERIFY_US["ML-DSA-65"]["us"],
                "basis": "Karatay 2026, Table 3.2 (liboqs reference C, "
                         "Intel i7-1165G7)",
            },
            "qanum_87_verify_us": {
                "us": P.REFERENCE_VERIFY_US["ML-DSA-87"]["us"],
                "basis": "Qanum research data, Zenodo 23721410 "
                         "(liboqs, aarch64 performance core)",
            },
            "ture_cenk_arith_min": {
                "fraction": P.TURE_CENK["arith_min"],
                "basis": "Ture & Cenk ePrint 2024/1397 abstract "
                         "(minimum of 28.13/33.33/31.25%)",
            },
            "ture_cenk_cycle_min": {
                "fraction": P.TURE_CENK["cycle_min"],
                "basis": "Ture & Cenk ePrint 2024/1397 abstract "
                         "(minimum of 49.88/56.60/61.08%)",
            },
            "ture_cenk_arith_by_level": {
                "by_level": P.TURE_CENK["arith_by_level"],
                "basis": "Ture & Cenk ePrint 2024/1397 Table 16, at "
                         "the paper's chosen batch numbers (4, 5, 4) "
                         "for Dilithium 2/3/5 = ML-DSA-44/65/87",
            },
            "ture_cenk_cycle_by_level": {
                "by_level": P.TURE_CENK["cycle_by_level"],
                "basis": "Ture & Cenk ePrint 2024/1397 section 4.2 "
                         "cycle table (20-signature batches) and "
                         "abstract ('respectively')",
            },
            "ed25519_batch_speedup": {
                "factor": P.ED25519_BATCH["speedup"],
                "basis": "curve25519-voi PERFORMANCE.md "
                         "(1024-batch 31.7 ms vs 76.8 ms serial)",
            },
        },
        "chain": {
            "network": "postfiatl1v2",
            "commit_short": P.PFTL1V2_COMMIT_SHORT,
            "validators": P.VALIDATORS,
            "quorum": P.QUORUM,
            "signature_scheme": "ML-DSA-65",
            "fips204_crate": P.FIPS204_CRATE_VERSION,
            "consensus_signatures_per_block_core_case":
                P.CONSENSUS_SIGS_PER_BLOCK,
            "legacy_baseline": {
                "network": "postfiatd",
                "commit_short": P.POSTFIATD_COMMIT_SHORT,
            },
        },
        "timing_label": P.TIMING_LABEL,
        "labels": {
            "sig_sizes": "SECONDARY: figures from FIPS 204 Table 2; "
                         "not measured here",
            "op_counts": "COMPUTED-FROM-PUBLISHED: operation counts "
                         "from the FIPS 204 structure and the "
                         "per-level Ture-Cenk arithmetic improvements; "
                         "toy-model units, not production cycles. The "
                         "toy work-unit weights (one SHAKE digest per "
                         "ExpandA unit, 8 modular multiply-adds per "
                         "arith unit) are this pack's modelling "
                         "choice, not published measurements.",
            "budget": "COMPUTED-FROM-PUBLISHED: arithmetic on "
                      "published reference verify times and the "
                      "assumed block intervals; not new measurements. "
                      "Sequential figures are direct multiplication "
                      "of a cited anchor; batch and poisoned-fallback "
                      "figures are HYPOTHETICAL CROSS-SOURCE "
                      "PROJECTIONS — they apply Ture-Cenk's "
                      "per-level cycle improvements (measured on the "
                      "paper's implementation, 20-signature batches) "
                      "to anchors from different hardware.",
            "demos": "MEASURED (outcomes): toy model run locally; "
                     "deterministic, no wall clock involved",
            "timings": "MEASURED (wall clock): see outputs/timings.json; "
                       "toy model only, NOT production performance",
        },
    }


def sizes_table_text(results: dict) -> str:
    lines = [
        "ML-DSA signature sizes and block verification model",
        "===================================================",
        "",
        "Signature sizes are FIPS 204 Table 2 (pk / expanded sk / sig):",
        "  ML-DSA-44: 1,312 / 2,560 / 2,420 bytes",
        "  ML-DSA-65: 1,952 / 4,032 / 3,309 bytes",
        "  ML-DSA-87: 2,592 / 4,896 / 4,627 bytes",
        "Dilithium v3.1 sizes (sk 2528/4000/4864, sig 2420/3293/4595)",
        "are NOT FIPS 204 sizes and are NOT used here.",
        "",
        "Block signature bytes (n x sig_bytes):",
    ]
    for param in P.ML_DSA:
        for n in P.BLOCK_SIZES:
            lines.append(f"  {param} x{n:<5}{results['block_bytes'][param][str(n)]:>10,} bytes")
    lines.append("")
    lines.append("Toy-model work units per block (sequential / cached-A / batch):")
    for param in P.ML_DSA:
        for n in P.BLOCK_SIZES:
            row = results["op_counts"][param][str(n)]
            lines.append(
                f"  {param} x{n:<5}seq {row['sequential']['total']:>8,}  "
                f"cached {row['cached_a']['total']:>8,}  "
                f"batch {row['batch']['total']:>8,}")
    lines.append("")
    lines.append("Production budget model (published reference verify times;")
    lines.append("Karatay liboqs 28.03/47.43 us for 44/65, Qanum 166 us for 87):")
    for param in P.ML_DSA:
        for n in P.BLOCK_SIZES:
            b = results["budget"][param][str(n)]["1"]
            lines.append(
                f"  {param} x{n:<5}sequential {b['sequential_ms']:>8.2f} ms  "
                f"batch {b['batch_ms']:>8.2f} ms  (1 s assumed interval)")
    lines.append("")
    lines.append("Worst case (poisoned batch: batch + full sequential fallback):")
    for param in P.ML_DSA:
        for n in P.BLOCK_SIZES:
            lines.append(
                f"  {param} x{n:<5}{results['poisoned_fallback_ms'][param][str(n)]:>8.2f} ms")
    lines.append("")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python3 model/run.py <outdir>")
        return 2
    outdir = Path(argv[1])
    outdir.mkdir(parents=True, exist_ok=True)
    print("=== mldsa batch-verification benchmark ===")
    print(f"python: {sys.version.split()[0]}")
    print("")

    print("--- 1. compute tables from published parameters ---")
    results = build_results()
    (outdir / "results.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n")
    (outdir / "sizes_table.txt").write_text(sizes_table_text(results))
    print("wrote results.json, sizes_table.txt")
    print("")

    print("--- 2. run toy-model demos (deterministic outcomes) ---")
    demos = results["demos"]
    for param in P.ML_DSA:
        t = demos["tamper"][param]
        print(f"{param} tamper: valid={t['valid']['accepted']} "
              f"msg={t['message_tamper']['accepted']} "
              f"key={t['wrong_key']['accepted']} "
              f"challenge={t['challenge_tamper']['accepted']} "
              f"norm={t['over_norm_z']['accepted']} "
              f"hint={t['over_hint_count']['accepted']}")
        fb = demos["poisoned_fallback"][param]
        print(f"{param} poisoned fallback: bad={fb['bad_indices']} "
              f"accepted={fb['n_accepted']}/{fb['n']} "
              f"fallback_used={fb['fallback_used']}")
    print(f"mixed-signer batch raises: {demos['mixed_signer_raises']}")
    print(f"RLC verifier absent: {demos['rlc_verifier_absent']}")
    print("")

    print("--- 3. measure toy-model timings (wall clock, snapshot only) ---")
    timings = measure_timings()
    for op, stats in timings.items():
        print(f"{op}: median {stats['median_ms']:.3f} ms "
              f"(reps {stats['reps']})")
    (outdir / "timings.json").write_text(json.dumps(
        {"timings": timings,
         "rankings": compute_rankings(timings),
         "p95_method": "nearest-rank empirical quantile, capped at "
                       "the observed max (never above max; with 3 "
                       "reps the p95 is the max)",
         "label": P.TIMING_LABEL}, indent=2, sort_keys=True) + "\n")
    provenance = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "pack": "mldsa batch-verification evidence pack",
    }
    (outdir / "provenance.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n")
    print("wrote timings.json, provenance.json")
    print("")

    ok_tables = check_parameter_tables()
    print("")
    ok_xcheck = cross_check(results)
    print("")
    n_total = len(CHECKS)
    n_pass = sum(1 for _, ok, _ in CHECKS if ok)
    if ok_tables and ok_xcheck and n_pass == n_total:
        print(f"RESULT: all {n_total} checks PASSED")
        return 0
    print(f"RESULT: FAIL — {n_total - n_pass} of {n_total} checks FAILED")
    for name, ok, detail in CHECKS:
        if not ok:
            print(f"  FAILED: {name} — {detail}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
