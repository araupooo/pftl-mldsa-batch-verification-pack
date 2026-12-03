"""Structural toy model of ML-DSA verification (FIPS 204 section 6.3).

STDLIB-ONLY, STRUCTURAL TOY MODEL. This module does NOT implement
ML-DSA. It models the STRUCTURE of ML-DSA.Verify — the sequence of
steps, their order, which steps are per-signature, and the relative
operation counts — using small deterministic integer/hash work
units in place of the real polynomial arithmetic. It is NOT a
cryptographic implementation: toy signatures do not satisfy the
real ML-DSA equations, and toy-model timings are NOT production
verification latency and must never be presented as such — no
slowdown factor is claimed here; the committed run's cold
single-verify medians are reported against the cited anchors in
reports/benchmarks.md section 6, and only RATIOS between modes
are meaningful.

What the toy model CAN legitimately show:
  * relative scaling (sequential vs same-signer batch vs cached-A),
  * operation counts and which step dominates,
  * the shape of the cost (hint/norm checks cheap, ExpandA dear),
  * rejection behaviour: malformed inputs fail fast at pre-checks,
    a poisoned batch rejects and the fallback identifies the bad
    signature.

What it CANNOT show: production latency, real security, or the
soundness of any batch construction. The Ture-Cenk batch path
reorders the same arithmetic (one matrix-matrix product instead of
n matrix-vector products); it accepts exactly when all n sequential
verifications accept, with no new soundness argument. Note the
paper's Algorithm 7 itself returns a per-signature status for each
signature — so in the paper's construction individual failures ARE
identified by the algorithm. THIS toy API returns only a batch
accept/reject verdict and identifies no individual signature: the
sequential fallback in verify_block_batch_with_fallback is this
toy API's chosen policy, not an intrinsic requirement of
Ture-Cenk. There is NO random-linear-combination (RLC) verifier in
this module — no published RLC construction for ML-DSA was found
in the documented search (research/research-report.md section 1),
and none is implemented here. (A self-test asserts this absence.)

Determinism: every value derives from hashlib SHAKE digests of
fixed seeds. No wall clock, no OS randomness, no dict-order
dependence (PYTHONHASHSEED=0 is also set by the runners).
"""

from __future__ import annotations

import hashlib
import math

import parameters as P

# ---------------------------------------------------------------------------
# Work units. One "unit" is a small fixed amount of deterministic work:
#   * expand unit: one SHAKE-128 digest (models SHAKE expansion of A
#     and the Keccak-dominated cost of ExpandA);
#   * arith unit: 8 modular multiply-adds (models one NTT-domain
#     polynomial multiply / hint-coefficient step).
# The absolute cost of a unit is a property of this Python process,
# not of ML-DSA; only RATIOS between modes are meaningful.
# ---------------------------------------------------------------------------

_Q = P.Q


def _expand_unit(seed: bytes, index: int) -> int:
    digest = hashlib.shake_128(seed + index.to_bytes(4, "little")).digest(8)
    return int.from_bytes(digest, "little") % _Q


def _arith_unit(x: int) -> int:
    for _ in range(8):
        x = (x * 1103515245 + 12345) % _Q
    return x


def _challenge(seed: bytes, msg: bytes, w_digest: bytes) -> bytes:
    return hashlib.shake_256(seed + msg + w_digest).digest(16)


# ---------------------------------------------------------------------------
# Toy signatures. A toy signature carries the fields the verifier
# inspects: the parameter set, the signer seed (rho analogue), the
# message, a challenge hash, a response norm, and a hint count.
# ``make_signature`` builds a VALID toy signature (one the toy
# verifier accepts); tampering is applied afterwards by the
# adversarial generators or by passing a different message.
# ---------------------------------------------------------------------------

def make_signature(param: str, signer_seed: bytes, msg: bytes,
                   hint_count: int | None = None,
                   z_norm: int | None = None) -> dict:
    spec = P.ML_DSA[param]
    if hint_count is None:
        hint_count = spec["omega"] // 2
    if z_norm is None:
        z_norm = (spec["gamma1"] - spec["beta"]) // 2
    challenge = _challenge(signer_seed, msg,
                           _w_digest(signer_seed, msg, z_norm, hint_count))
    return {
        "param": param,
        "signer_seed": signer_seed,
        "msg": msg,
        "challenge": challenge,
        "z_norm": z_norm,
        "hint_count": hint_count,
        "sig_bytes": spec["sig_bytes"],
    }


def _w_digest(signer_seed: bytes, msg: bytes, z_norm: int,
              hint_count: int) -> bytes:
    # Toy stand-in for w = A.z - c.t1.2^d: a deterministic digest of
    # the inputs that feed the challenge recomputation.
    material = (signer_seed + msg + z_norm.to_bytes(4, "little")
                + hint_count.to_bytes(2, "little"))
    return hashlib.shake_128(material).digest(16)


def signer_seed(index: int) -> bytes:
    return hashlib.shake_256(b"mldsa-toy-signer-%d" % index).digest(32)


def message(index: int) -> bytes:
    return b"pftl-toy-tx-%d" % index


# ---------------------------------------------------------------------------
# Operation-count model (deterministic; shared by verify and by the
# published op-count tables in outputs/results.json).
# ---------------------------------------------------------------------------

def units_for(param: str, hint_count: int, cached_a: bool = False,
              batch_n: int | None = None) -> dict:
    """Work units for ONE signature in a given mode.

    batch_n: when set, the matvec share is the batch's share of one
    matrix-matrix product: n*k*l*(1-R) spread over n signatures,
    i.e. k*l*(1-R) per signature, with R the per-level published
    Ture-Cenk arithmetic improvement for this parameter set
    (0.2813 / 0.3333 / 0.3125 for ML-DSA-44/65/87, at the paper's
    chosen batch numbers 4/5/4). ExpandA is paid once
    per batch, so 0 per signature here (the caller accounts it once).
    """
    spec = P.ML_DSA[param]
    k, l = spec["k"], spec["l"]
    expand = 0 if (cached_a or batch_n is not None) else k * l
    if batch_n is not None:
        matvec = math.ceil(
            k * l * (1.0 - P.TURE_CENK["arith_by_level"][param]))
    else:
        matvec = k * l
    challenge = 1
    usehint = hint_count
    norm = l
    total = expand + matvec + challenge + usehint + norm
    return {"expand": expand, "matvec": matvec, "challenge": challenge,
            "usehint": usehint, "norm": norm, "total": total}


def block_units(param: str, n: int, mode: str,
                hint_count: int | None = None) -> dict:
    """Deterministic total work units for a block of n signatures.

    mode: "sequential", "cached_a", or "batch" (Ture-Cenk, same signer).
    """
    spec = P.ML_DSA[param]
    if hint_count is None:
        hint_count = spec["omega"] // 2
    k, l = spec["k"], spec["l"]
    if mode == "sequential":
        per = units_for(param, hint_count)
        total = n * per["total"]
        return {"expand": n * per["expand"], "matvec": n * per["matvec"],
                "challenge": n * per["challenge"],
                "usehint": n * per["usehint"], "norm": n * per["norm"],
                "total": total}
    if mode == "cached_a":
        per = units_for(param, hint_count, cached_a=True)
        total = k * l + n * per["total"]
        return {"expand": k * l, "matvec": n * per["matvec"],
                "challenge": n * per["challenge"],
                "usehint": n * per["usehint"], "norm": n * per["norm"],
                "total": total}
    if mode == "batch":
        per = units_for(param, hint_count, batch_n=n)
        matvec = math.ceil(n * k * l
                           * (1.0 - P.TURE_CENK["arith_by_level"][param]))
        total = k * l + matvec + n * (per["challenge"] + per["usehint"]
                                      + per["norm"])
        return {"expand": k * l, "matvec": matvec,
                "challenge": n * per["challenge"],
                "usehint": n * per["usehint"], "norm": n * per["norm"],
                "total": total}
    raise ValueError(f"unknown mode {mode!r}")


# ---------------------------------------------------------------------------
# Toy verifier: ML-DSA.Verify (FIPS 204 section 6.3), structural steps.
# ---------------------------------------------------------------------------

def verify_one(sig, msg: bytes | None = None,
               a_cache: dict | None = None) -> dict:
    """Verify one toy signature. Returns accept/reject stage + units.

    Reject stages, in order: "decode", "norm", "hint-count",
    "challenge". Malformed inputs reject at the pre-checks, before
    the expensive ExpandA/matvec work — the expensive path is the
    VALID signature.
    """
    units = {"expand": 0, "matvec": 0, "challenge": 0, "usehint": 0,
             "norm": 0, "total": 0}

    def done(accepted: bool, stage: str) -> dict:
        units["total"] = (units["expand"] + units["matvec"]
                          + units["challenge"] + units["usehint"]
                          + units["norm"])
        return {"accepted": accepted, "reject_stage": stage,
                "units": dict(units)}

    # 1. Decode: signature must be a dict with the expected size.
    if not isinstance(sig, dict):
        return done(False, "decode")
    param = sig.get("param")
    if param not in P.ML_DSA:
        return done(False, "decode")
    spec = P.ML_DSA[param]
    if sig.get("sig_bytes") != spec["sig_bytes"]:
        return done(False, "decode")
    if msg is None:
        msg = sig.get("msg", b"")
    # 2. Norm check: ||z||_inf < gamma1 - beta, STRICT (FIPS 204
    # Algorithm 8, line 13). A response whose norm EQUALS gamma1-beta
    # is REJECTED; the largest accepted norm is gamma1-beta-1.
    units["norm"] = spec["l"]
    z_norm = sig.get("z_norm")
    if not isinstance(z_norm, int) or z_norm < 0:
        return done(False, "norm")
    if z_norm >= spec["gamma1"] - spec["beta"]:
        return done(False, "norm")
    # 3. Hint-count check: at most omega non-zero hint entries.
    hint_count = sig.get("hint_count")
    if not isinstance(hint_count, int) or hint_count < 0:
        return done(False, "hint-count")
    if hint_count > spec["omega"]:
        return done(False, "hint-count")
    # 4. ExpandA(rho): k*l expansion units (cached per signer if asked).
    seed = sig.get("signer_seed", b"")
    cache_key = (param, seed)
    if a_cache is not None and cache_key in a_cache:
        pass  # cached expanded A: no expansion work
    else:
        acc = 0
        for i in range(spec["k"] * spec["l"]):
            acc = _expand_unit(seed, i) + acc
        units["expand"] = spec["k"] * spec["l"]
        if a_cache is not None:
            a_cache[cache_key] = acc
    # 5. Matrix-vector product: k*l arithmetic units.
    x = z_norm + hint_count
    for _ in range(spec["k"] * spec["l"]):
        x = _arith_unit(x)
    units["matvec"] = spec["k"] * spec["l"]
    # 6. UseHint: one arithmetic unit per hint coefficient.
    for _ in range(hint_count):
        x = _arith_unit(x)
    units["usehint"] = hint_count
    # 7. Challenge recompute and compare.
    w_digest = _w_digest(seed, msg, z_norm, hint_count)
    expected = _challenge(seed, msg, w_digest)
    units["challenge"] = 1
    if sig.get("challenge") != expected:
        return done(False, "challenge")
    return done(True, "ok")


def verify_block_sequential(sigs: list, msg: bytes | None = None) -> dict:
    results = [verify_one(s, msg=msg) for s in sigs]
    return _summarise("sequential", results)


def verify_block_cached_a(sigs: list, msg: bytes | None = None) -> dict:
    cache: dict = {}
    results = [verify_one(s, msg=msg, a_cache=cache) for s in sigs]
    return _summarise("cached_a", results)


def _verify_one_light(sig, msg: bytes | None = None) -> dict:
    """Per-signature steps of a batch verification only.

    Runs decode, norm check, hint-count check, UseHint, and the
    challenge recompute — the steps Ture-Cenk still performs once
    per signature. ExpandA and the matrix-vector product are NOT
    run here: the batch pays them once, as one matrix-matrix
    product (see verify_block_batch). Units account only the work
    actually done.
    """
    units = {"expand": 0, "matvec": 0, "challenge": 0, "usehint": 0,
             "norm": 0, "total": 0}

    def done(accepted: bool, stage: str) -> dict:
        units["total"] = (units["expand"] + units["matvec"]
                          + units["challenge"] + units["usehint"]
                          + units["norm"])
        return {"accepted": accepted, "reject_stage": stage,
                "units": dict(units)}

    if not isinstance(sig, dict):
        return done(False, "decode")
    param = sig.get("param")
    if param not in P.ML_DSA:
        return done(False, "decode")
    spec = P.ML_DSA[param]
    if sig.get("sig_bytes") != spec["sig_bytes"]:
        return done(False, "decode")
    if msg is None:
        msg = sig.get("msg", b"")
    units["norm"] = spec["l"]
    z_norm = sig.get("z_norm")
    if not isinstance(z_norm, int) or z_norm < 0:
        return done(False, "norm")
    if z_norm >= spec["gamma1"] - spec["beta"]:
        return done(False, "norm")
    hint_count = sig.get("hint_count")
    if not isinstance(hint_count, int) or hint_count < 0:
        return done(False, "hint-count")
    if hint_count > spec["omega"]:
        return done(False, "hint-count")
    x = z_norm + hint_count
    for _ in range(hint_count):
        x = _arith_unit(x)
    units["usehint"] = hint_count
    seed = sig.get("signer_seed", b"")
    w_digest = _w_digest(seed, msg, z_norm, hint_count)
    expected = _challenge(seed, msg, w_digest)
    units["challenge"] = 1
    if sig.get("challenge") != expected:
        return done(False, "challenge")
    return done(True, "ok")


def verify_block_batch(sigs: list, msg: bytes | None = None) -> dict:
    """Ture-Cenk same-signer batch verification (ePrint 2024/1397).

    Requires all signatures from ONE signer (one matrix A); raises
    ValueError otherwise. The n matrix-vector products are replaced
    by one matrix-matrix product (modelled with the per-level
    published arithmetic improvement for this parameter set:
    28.13% / 33.33% / 31.25% for ML-DSA-44/65/87, at the paper's
    chosen batch numbers 4/5/4); the per-signature steps
    (challenge recompute, UseHint, norm checks) still run once per
    signature. Accepts exactly when all n sequential verifications
    accept. This is a STRUCTURAL SURROGATE, not a reimplementation
    of Ture-Cenk's matrix-multiplication formulas: the batch path
    executes synthetic work units with the paper's published
    improvement imposed as a parameter.

    A failed batch returns NO per-signature identification — that is
    this toy API's chosen return shape, not the paper's: Ture-Cenk
    Algorithm 7 returns a per-signature status_i for each signature,
    so the paper's construction does identify individual failures.
    Use verify_block_batch_with_fallback for identification here.
    """
    if not sigs:
        return {"mode": "batch", "accepted": True, "n": 0,
                "n_accepted": 0, "bad_indices": [], "units": {
                    "expand": 0, "matvec": 0, "challenge": 0,
                    "usehint": 0, "norm": 0, "total": 0}}
    seeds = {s.get("signer_seed") for s in sigs if isinstance(s, dict)}
    if len(seeds) != 1:
        raise ValueError("batch verification requires a single signer "
                         f"(got {len(seeds)} distinct signer seeds)")
    param = sigs[0].get("param")
    spec = P.ML_DSA[param]
    n = len(sigs)
    # The batch pays ExpandA once and the matrix-matrix product
    # once (real work, matching the unit accounting below).
    seed = sigs[0].get("signer_seed", b"")
    acc = 0
    for i in range(spec["k"] * spec["l"]):
        acc = _expand_unit(seed, i) + acc
    x = acc
    matvec_units = math.ceil(n * spec["k"] * spec["l"]
                             * (1.0 - P.TURE_CENK["arith_by_level"][param]))
    for _ in range(matvec_units):
        x = _arith_unit(x)
    # Per-signature steps still run once each.
    per_sig_units = {"expand": 0, "matvec": 0, "challenge": 0,
                     "usehint": 0, "norm": 0, "total": 0}
    accepted = True
    n_accepted = 0
    for s in sigs:
        r = _verify_one_light(s, msg=msg)
        if not r["accepted"]:
            accepted = False
        else:
            n_accepted += 1
        for key in ("challenge", "usehint", "norm"):
            per_sig_units[key] += r["units"][key]
    units = {
        "expand": spec["k"] * spec["l"],
        "matvec": matvec_units,
        "challenge": per_sig_units["challenge"],
        "usehint": per_sig_units["usehint"],
        "norm": per_sig_units["norm"],
    }
    units["total"] = sum(units.values())
    return {"mode": "batch", "accepted": accepted, "n": n,
            "n_accepted": n_accepted,
            "bad_indices": [], "units": units}


def verify_block_batch_with_fallback(sigs: list,
                                     msg: bytes | None = None) -> dict:
    """Batch first; on failure, re-verify individually (fallback).

    The fallback identifies the bad signature(s) and accepts the
    good ones. Worst-case cost is batch cost + n sequential verifies
    — one bad signature per batch forces the full fallback. This
    fallback is THIS TOY API's chosen policy (the paper's
    Algorithm 7 returns per-signature statuses directly); the
    poisoned-batch figure in the reports is the modelled cost of
    this policy, not an established adversarial worst case of the
    Ture-Cenk construction.
    """
    batch = verify_block_batch(sigs, msg=msg)
    if batch["accepted"]:
        return {"mode": "batch_with_fallback", "accepted": True,
                "n": batch["n"], "n_accepted": batch["n"],
                "bad_indices": [], "fallback_used": False,
                "units": batch["units"]}
    individual = [verify_one(s, msg=msg) for s in sigs]
    bad = [i for i, r in enumerate(individual) if not r["accepted"]]
    fb_units = {k: batch["units"][k] + sum(r["units"][k] for r in individual)
                for k in batch["units"]}
    return {"mode": "batch_with_fallback", "accepted": False,
            "n": len(sigs),
            "n_accepted": sum(1 for r in individual if r["accepted"]),
            "bad_indices": bad, "fallback_used": True, "units": fb_units}


def _summarise(mode: str, results: list) -> dict:
    units = {k: sum(r["units"][k] for r in results)
             for k in ("expand", "matvec", "challenge", "usehint",
                       "norm", "total")}
    return {"mode": mode,
            "accepted": all(r["accepted"] for r in results),
            "n": len(results),
            "n_accepted": sum(1 for r in results if r["accepted"]),
            "bad_indices": [i for i, r in enumerate(results)
                            if not r["accepted"]],
            "units": units}


# ---------------------------------------------------------------------------
# Adversarial generators (brief step 3): malformed hints, maximum-
# weight responses, edge-case encodings, poisoned batches.
# ---------------------------------------------------------------------------

def gen_adversarial(param: str) -> dict:
    """One adversarial signature per class, plus a valid control."""
    spec = P.ML_DSA[param]
    seed = signer_seed(1)
    msg = message(1)
    valid = make_signature(param, seed, msg)
    max_hint = make_signature(param, seed, msg,
                              hint_count=spec["omega"])
    # Maximum VALID norm: gamma1 - beta - 1 (FIPS 204 Algorithm 8
    # line 13 is a STRICT inequality, so gamma1 - beta itself is
    # rejected — see eq_z_norm below).
    max_z = make_signature(param, seed, msg,
                           z_norm=spec["gamma1"] - spec["beta"] - 1)
    eq_z = make_signature(param, seed, msg,
                          z_norm=spec["gamma1"] - spec["beta"])
    over_norm = make_signature(param, seed, msg,
                               z_norm=spec["gamma1"] - spec["beta"] + 1)
    over_hint = make_signature(param, seed, msg,
                               hint_count=spec["omega"] + 1)
    bad_challenge = make_signature(param, seed, msg)
    bad_challenge["challenge"] = b"\x00" * 16
    wrong_length = make_signature(param, seed, msg)
    wrong_length["sig_bytes"] = spec["sig_bytes"] - 1
    empty: dict = {}
    truncated = make_signature(param, seed, msg)
    truncated["sig_bytes"] = 0
    trailing = make_signature(param, seed, msg)
    trailing["sig_bytes"] = spec["sig_bytes"] + 1
    zero_z = make_signature(param, seed, msg, z_norm=0)
    return {
        "valid": valid,
        "max_hint": max_hint,
        "max_z_norm": max_z,
        "eq_z_norm": eq_z,
        "over_norm_z": over_norm,
        "over_hint_count": over_hint,
        "bad_challenge": bad_challenge,
        "wrong_length": wrong_length,
        "empty": empty,
        "truncated": truncated,
        "trailing_bytes": trailing,
        "zero_z": zero_z,
    }


def gen_poisoned_batch(param: str, n: int, bad_index: int) -> list:
    """n valid same-signer signatures with exactly one bad one."""
    seed = signer_seed(2)
    sigs = [make_signature(param, seed, message(i)) for i in range(n)]
    bad = make_signature(param, seed, message(bad_index))
    bad["challenge"] = b"\x00" * 16
    sigs[bad_index] = bad
    return sigs
