"""KAT-style self-tests for the ML-DSA batch-verification toy model.

Deterministic: every test derives from fixed seeds and the published
parameter tables. Prints one PASS/FAIL line per test and a final
"RESULT: all N KAT self-tests PASSED" line. Exit 0 iff all pass.

The tests pin the pack's load-bearing facts: FIPS 204 Table 2 sizes
(never the Dilithium v3.1 sizes), the FIPS 204 section 6.3 verify
structure (including the STRICT norm bound ||z||_inf < gamma1 -
beta, FIPS 204 Algorithm 8 line 13), Ture-Cenk batch equivalence
(batch accepts exactly when all sequential verifications accept),
cached-A equivalence, the poisoned-batch fallback, and the absence
of any RLC verifier (no published RLC construction for ML-DSA was
found in the documented search; none is implemented here).

Usage: python3 model/selftest.py   (run from the pack directory)
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import mldsa_model as M  # noqa: E402
import parameters as P  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []


def test(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(ok), detail))
    print(f"  {'PASS' if ok else 'FAIL'} {name}" + (f" — {detail}" if detail else ""))


def main() -> int:
    print("=== mldsa batch-verification KAT self-tests ===")
    print("")

    # --- 1. FIPS 204 Table 2 sizes (and NOT the v3.1 sizes) ---
    for param, pk, sk, sig in (
            ("ML-DSA-44", 1312, 2560, 2420),
            ("ML-DSA-65", 1952, 4032, 3309),
            ("ML-DSA-87", 2592, 4896, 4627)):
        s = P.ML_DSA[param]
        test(f"sizes/{param.lower()}",
             s["pk_bytes"] == pk and s["sk_bytes"] == sk
             and s["sig_bytes"] == sig,
             f"pk {pk} sk {sk} sig {sig}")
    # The wrong (Dilithium v3.1) sizes must NOT appear anywhere.
    wrong_sigs = {2420, 3293, 4595}
    wrong_sks = {2528, 4000, 4864}
    for param in P.ML_DSA:
        s = P.ML_DSA[param]
        test(f"sizes/{param.lower()}-not-v31",
             not (s["sig_bytes"] in wrong_sigs and s["sig_bytes"] != 2420
                  or s["sk_bytes"] in wrong_sks),
             "v3.1 sizes rejected")
    # FIPS 204 Table 1 parameters.
    for param, k, l, tau, omega in (
            ("ML-DSA-44", 4, 4, 39, 80),
            ("ML-DSA-65", 6, 5, 49, 55),
            ("ML-DSA-87", 8, 7, 60, 75)):
        s = P.ML_DSA[param]
        test(f"params/{param.lower()}",
             (s["k"], s["l"], s["tau"], s["omega"]) == (k, l, tau, omega))
    test("params/q", P.Q == 8380417)
    test("params/n", P.N == 256)

    # --- 2. Valid signatures verify; verification is deterministic ---
    for param in P.ML_DSA:
        seed = M.signer_seed(1)
        sig = M.make_signature(param, seed, M.message(1))
        r1 = M.verify_one(sig)
        r2 = M.verify_one(sig)
        test(f"verify/{param.lower()}-accepts",
             r1["accepted"] is True and r1["reject_stage"] == "ok")
        test(f"verify/{param.lower()}-deterministic",
             r1 == r2)
        # Max-hint (omega) and maximum-VALID-norm signatures still
        # verify. Maximum valid norm is gamma1-beta-1: the norm bound
        # is STRICT (FIPS 204 Algorithm 8 line 13), so a response at
        # exactly gamma1-beta must REJECT.
        adv = M.gen_adversarial(param)
        test(f"verify/{param.lower()}-max-hint-accepts",
             M.verify_one(adv["max_hint"])["accepted"] is True,
             f"hint_count={P.ML_DSA[param]['omega']}")
        test(f"verify/{param.lower()}-max-z-accepts",
             M.verify_one(adv["max_z_norm"])["accepted"] is True,
             f"z_norm=gamma1-beta-1={P.ML_DSA[param]['gamma1'] - P.ML_DSA[param]['beta'] - 1}")
        test(f"verify/{param.lower()}-eq-z-rejects",
             M.verify_one(adv["eq_z_norm"])["accepted"] is False
             and M.verify_one(adv["eq_z_norm"])["reject_stage"] == "norm",
             "z_norm=gamma1-beta rejects (strict inequality)")

    # --- 3. Tamper classes reject at the right stage ---
    for param in P.ML_DSA:
        seed = M.signer_seed(1)
        sig = M.make_signature(param, seed, M.message(1))
        test(f"tamper/{param.lower()}-message",
             M.verify_one(sig, msg=b"other-message")["accepted"] is False
             and M.verify_one(sig, msg=b"other-message")["reject_stage"]
             == "challenge")
        wrong_key = M.make_signature(param, seed, M.message(1))
        wrong_key["signer_seed"] = M.signer_seed(99)
        test(f"tamper/{param.lower()}-wrong-key",
             M.verify_one(wrong_key)["accepted"] is False)
        bad = M.make_signature(param, seed, M.message(1))
        bad["challenge"] = b"\x00" * 16
        test(f"tamper/{param.lower()}-challenge",
             M.verify_one(bad)["reject_stage"] == "challenge")
        adv = M.gen_adversarial(param)
        test(f"tamper/{param.lower()}-over-norm",
             M.verify_one(adv["over_norm_z"])["reject_stage"] == "norm")
        test(f"tamper/{param.lower()}-over-hint",
             M.verify_one(adv["over_hint_count"])["reject_stage"]
             == "hint-count")
        test(f"tamper/{param.lower()}-wrong-length",
             M.verify_one(adv["wrong_length"])["reject_stage"] == "decode")
        test(f"tamper/{param.lower()}-empty",
             M.verify_one(adv["empty"])["reject_stage"] == "decode")
        test(f"tamper/{param.lower()}-truncated",
             M.verify_one(adv["truncated"])["reject_stage"] == "decode")
        test(f"tamper/{param.lower()}-trailing",
             M.verify_one(adv["trailing_bytes"])["reject_stage"]
             == "decode")
        # Over-norm and wrong-length malformed inputs are cheaper
        # than valid ones (early exit before ExpandA): the expensive
        # path is the valid signature. This covers ONLY these two
        # tested classes — a bad-challenge input pays the full toy
        # verification path (see claim C19).
        test(f"tamper/{param.lower()}-malformed-cheaper",
             M.verify_one(adv["over_norm_z"])["units"]["total"]
             < M.verify_one(adv["valid"])["units"]["total"]
             and M.verify_one(adv["wrong_length"])["units"]["total"]
             < M.verify_one(adv["valid"])["units"]["total"])
        # Max-hint costs more than median-hint (UseHint scales with h).
        test(f"tamper/{param.lower()}-max-hint-costlier",
             M.verify_one(adv["max_hint"])["units"]["total"]
             > M.verify_one(adv["valid"])["units"]["total"])
        # Toy-model limitation, pinned so it cannot be misread: the
        # toy challenge is self-consistent by construction, so a
        # zero response verifies in the TOY ONLY. Real ML-DSA would
        # reject it at the challenge recompute; this is not a claim
        # about real ML-DSA.
        test(f"tamper/{param.lower()}-zero-z-toy-limitation",
             M.verify_one(adv["zero_z"])["accepted"] is True,
             "toy-only: challenge self-consistent by construction")

    # --- 4. Batch equivalence (Ture-Cenk): batch accepts exactly when
    # all sequential verifications accept. ---
    for param in P.ML_DSA:
        seed = M.signer_seed(1)
        sigs = [M.make_signature(param, seed, M.message(i))
                for i in range(100)]
        b = M.verify_block_batch(sigs)
        s = M.verify_block_sequential(sigs)
        test(f"batch/{param.lower()}-valid-accepts",
             b["accepted"] is True and s["accepted"] is True)
        test(f"batch/{param.lower()}-equiv-valid",
             b["accepted"] == s["accepted"])
        poisoned = M.gen_poisoned_batch(param, 100, 50)
        bp = M.verify_block_batch(poisoned)
        sp = M.verify_block_sequential(poisoned)
        test(f"batch/{param.lower()}-poisoned-rejects",
             bp["accepted"] is False and sp["accepted"] is False)
        test(f"batch/{param.lower()}-equiv-poisoned",
             bp["accepted"] == sp["accepted"])
        # A failed batch identifies NO individual signature by itself
        # IN THIS TOY API. The paper's Algorithm 7 returns a
        # per-signature status for each signature; this toy API
        # returns only a batch verdict, so identification here needs
        # the sequential fallback (the toy API's chosen policy).
        test(f"batch/{param.lower()}-no-identification",
             bp["bad_indices"] == [])
        # Fallback identifies the bad index and accepts the rest.
        fb = M.verify_block_batch_with_fallback(poisoned)
        test(f"batch/{param.lower()}-fallback-identifies",
             fb["bad_indices"] == [50] and fb["n_accepted"] == 99
             and fb["fallback_used"] is True)
        # Batch costs fewer units than sequential; cached-A sits between.
        seq = M.block_units(param, 100, "sequential")["total"]
        cac = M.block_units(param, 100, "cached_a")["total"]
        bat = M.block_units(param, 100, "batch")["total"]
        test(f"batch/{param.lower()}-cheaper-than-sequential",
             bat < seq, f"batch {bat} < seq {seq}")
        test(f"batch/{param.lower()}-cached-between",
             bat < cac < seq, f"batch {bat} < cached {cac} < seq {seq}")
        # Cached-A gives identical outcomes to sequential.
        test(f"batch/{param.lower()}-cached-equiv",
             M.verify_block_cached_a(sigs)["accepted"]
             == M.verify_block_sequential(sigs)["accepted"]
             and M.verify_block_cached_a(sigs)["n_accepted"]
             == M.verify_block_sequential(sigs)["n_accepted"])
        # ExpandA share: expansion is a large share of one verify.
        one = M.units_for(param, P.ML_DSA[param]["omega"] // 2)
        share = one["expand"] / one["total"]
        test(f"batch/{param.lower()}-expand-share",
             0.15 < share < 0.45, f"expand share {share:.2f}")

    # --- 5. Batching requires one signer; mixed signers raise. ---
    try:
        M.verify_block_batch([
            M.make_signature("ML-DSA-65", M.signer_seed(1), M.message(1)),
            M.make_signature("ML-DSA-65", M.signer_seed(2), M.message(2))])
        test("batch/mixed-signer-raises", False, "no ValueError raised")
    except ValueError:
        test("batch/mixed-signer-raises", True)

    # --- 6. No RLC verifier exists in this pack. ---
    test("rlc/no-rlc-verifier",
         not hasattr(M, "rlc_verify")
         and not hasattr(M, "rlc_batch_verify")
         and "rlc" not in [n.lower() for n in dir(M)
                           if n.startswith("verify")],
         "no RLC construction implemented")

    # --- 7. Timing label anchor. ---
    test("label/toy-model-not-production",
         P.TIMING_LABEL.startswith("toy-model local timings")
         and "NOT production" in P.TIMING_LABEL)

    # --- 8. Bounded p95 estimator (model/run.py p95_bounded). ---
    # Nearest-rank, capped at the observed max: the p95 can never
    # exceed the max (the old statistics.quantiles exclusive
    # estimator reported p95 above max for 37 of 45 operations).
    import run as R  # noqa: E402
    test("p95/three-samples-is-max",
         R.p95_bounded([1.0, 2.0, 100.0]) == 100.0,
         "ceil(0.95*3)=3rd of 3 samples")
    test("p95/twenty-samples-nearest-rank",
         R.p95_bounded([float(i) for i in range(1, 21)]) == 19.0,
         "ceil(0.95*20)=19th of 20 samples")
    test("p95/never-above-max",
         all(R.p95_bounded(s) <= max(s) for s in
             ([1.0, 2.0, 100.0], [5.0], [3.0, 1.0, 2.0, 9.0, 4.0])))
    # NOTE: the recorded p95s in outputs/timings.json are checked by
    # scripts/check_narrative.py (which runs AFTER the benchmarks
    # regenerate timings), not here: self-tests run BEFORE the
    # benchmarks in run_all.sh, so a check here would pin the
    # PREVIOUS run's timings and block regeneration.

    print("")
    n_total = len(RESULTS)
    n_pass = sum(1 for _, ok, _ in RESULTS if ok)
    if n_pass == n_total:
        print(f"RESULT: all {n_total} KAT self-tests PASSED")
        return 0
    print(f"RESULT: FAIL — {n_total - n_pass} of {n_total} KAT self-tests FAILED")
    for name, ok, detail in RESULTS:
        if not ok:
            print(f"  FAILED: {name} — {detail}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
