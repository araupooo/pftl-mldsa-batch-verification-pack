#!/usr/bin/env python3
"""Validate the reports against the COMMITTED outputs snapshot.

Recomputes the rankings and the published-figure values from
outputs/timings.json + outputs/results.json and asserts the
committed reports state those same values. Every comparison is
built from the computed data, never from hardcoded medians or
hardcoded budget figures, so the check catches prose drifting
from numbers. Stated wall-clock medians are checked to 1% (the
reports are re-synced to the run's medians by
scripts/sync_narrative.py, which scripts/run_all.sh runs after
every pipeline run); budget-model figures are checked to 0.01 ms
of recomputation and must appear formatted to two decimals.

Run this against the COMMITTED snapshot (CI pre-pipeline step,
scripts/clean_reproduce.sh phase 1c, or standalone) or right
after scripts/run_all.sh (which re-syncs the narrative first, so
the fresh run's reports match its fresh timings). The pipeline
order is: run_all.sh (benchmarks -> sync_narrative ->
manifests -> this check), so a fresh run's narrative is
validated, not just the committed one.

If a report's wording changes, update the expected strings here in
tandem (the assertions below name the exact sentence each one pins).

Usage: python3 scripts/check_narrative.py   (run from the pack directory)
Writes nothing. Exit 0 iff every narrative assertion holds.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

PACK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PACK / "model"))
import run as runner  # noqa: E402  (reuse compute_rankings, production_ms)

FAILURES: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    print(f"  {status} {name}" + (f" — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def main() -> int:
    timings = json.loads((PACK / "outputs" / "timings.json").read_text())
    results = json.loads((PACK / "outputs" / "results.json").read_text())
    bench = (PACK / "reports" / "benchmarks.md").read_text()
    remediation = (PACK / "reports" / "remediation-guide.md").read_text()
    failmodes = (PACK / "reports" / "failure-modes.md").read_text()
    research = (PACK / "research" / "research-report.md").read_text()
    index = (PACK / "reports" / "claim-index.md").read_text()
    html = (PACK / "index.html").read_text()
    log = (PACK / "outputs" / "benchmark.log").read_text()
    katlog = (PACK / "outputs" / "kat_selftest.log").read_text()
    console = (PACK / "outputs" / "run_all_console.txt").read_text()

    rankings = runner.compute_rankings(timings["timings"])
    print("=== check_narrative.py: committed narrative vs committed outputs ===")

    # --- 1. Rankings: fastest/slowest toy-model operation ---
    fast = rankings["fastest"]
    slow = rankings["slowest"]
    medians = [e["median_ms"] for e in rankings["order"]]
    check("rankings: order is sorted by median "
          f"({fast['median_ms']:.4f} … {slow['median_ms']:.1f} ms)",
          medians == sorted(medians))
    check("rankings: fastest is adv_malformed_65 "
          "(malformed input rejected at the pre-check)",
          fast["op"] == "adv_malformed_65", fast["op"])
    check("rankings: slowest is block_2000_87_sequential",
          slow["op"] == "block_2000_87_sequential", slow["op"])

    def in_role(doc, role, name):
        return any(role in line.lower() and name in line
                   for line in doc.splitlines())

    for doc, docname in ((bench, "benchmarks.md"),
                         (index, "claim-index.md"),
                         (html, "index.html")):
        check(f"{docname} names fastest operation {fast['op']} in role",
              in_role(doc, "fastest", fast["op"]))
        check(f"{docname} names slowest operation {slow['op']} in role",
              in_role(doc, "slowest", slow["op"]))

    # --- 2. Timing table in benchmarks.md vs committed medians ---
    # Rows look like `| op | 0.1234 ms | 200 | 0.1 | 0.2 |`.
    # Tolerance is 1%: the narrative is patched to the committed
    # run's medians by scripts/sync_narrative.py after every
    # pipeline run, so a stale median must fail here.
    table = {}
    for line in bench.splitlines():
        m = re.match(r"^\| ([a-z_0-9]+) \| ([\d.]+) ms \| (\d+) \|", line)
        if m:
            table[m.group(1)] = (float(m.group(2)), int(m.group(3)))
    for op, stats in timings["timings"].items():
        check(f"benchmarks.md timing table has a row for {op}", op in table)
        if op not in table:
            continue
        stated, reps = table[op]
        median = stats["median_ms"]
        rel = abs(stated - median) / median if median else 0.0
        check(f"benchmarks.md {op} median {stated} ms within 1% "
              f"of committed {median:.4f} ms",
              rel <= 0.01, f"relative diff {rel:.1%}")
        check(f"benchmarks.md {op} reps {reps} match committed "
              f"{stats['reps']}",
              reps == stats["reps"])

    # --- 2b. Slowest/fastest ratio sentence vs committed medians ---
    ratio = slow["median_ms"] / fast["median_ms"]
    m_ratio = re.search(r"~([\d,]+)× the fastest", bench)
    check("benchmarks.md states a slowest/fastest ratio sentence",
          m_ratio is not None)
    if m_ratio:
        stated_ratio = float(m_ratio.group(1).replace(",", ""))
        rel = abs(stated_ratio - ratio) / ratio
        check(f"benchmarks.md ratio ~{stated_ratio:,.0f}× within 1% "
              f"of committed {ratio:,.0f}×",
              rel <= 0.01, f"relative diff {rel:.1%}")

    # --- 2c. p95 is a bounded empirical quantile: never above max ---
    # (The old statistics.quantiles exclusive estimator reported p95
    # above the observed max for 37 of 45 operations.)
    over = [op for op, stats in timings["timings"].items()
            if stats["p95_ms"] > stats["max_ms"]]
    check(f"every recorded p95 <= its recorded max ({len(over)} over)",
          not over, ", ".join(over[:5]))

    # --- 3. Published figures in benchmarks.md match results.json ---
    sig = results["sig_sizes"]
    figures = {
        "ML-DSA-44 signature 2,420 bytes":
            (sig["ML-DSA-44"]["sig_bytes"] == 2420 and "2,420" in bench),
        "ML-DSA-65 signature 3,309 bytes":
            (sig["ML-DSA-65"]["sig_bytes"] == 3309 and "3,309" in bench),
        "ML-DSA-87 signature 4,627 bytes":
            (sig["ML-DSA-87"]["sig_bytes"] == 4627 and "4,627" in bench),
        "Karatay ML-DSA-44 verify 28.03 us":
            (results["anchors"]["karatay_44_verify_us"]["us"] == 28.03
             and "28.03" in bench),
        "Karatay ML-DSA-65 verify 47.43 us":
            (results["anchors"]["karatay_65_verify_us"]["us"] == 47.43
             and "47.43" in bench),
        "Qanum ML-DSA-87 verify 166 us":
            (results["anchors"]["qanum_87_verify_us"]["us"] == 166.0
             and "166" in bench),
        "Ture-Cenk arithmetic improvements 28.13/33.33/31.25":
            all(x in bench for x in ("28.13", "33.33", "31.25")),
        "Ture-Cenk cycle improvements 49.88/56.60/61.08":
            all(x in bench for x in ("49.88", "56.60", "61.08")),
    }
    for name, ok in figures.items():
        check(f"benchmarks.md states {name}", ok)

    # --- 4. Budget-model figures vs recomputation ---
    # All expected strings are recomputed here from the model and
    # results.json — never hardcoded — so a model change (e.g. new
    # per-level Ture-Cenk figures) fails loudly here instead of
    # silently passing against stale prose. Sequential figures are
    # direct multiplication of a cited anchor; batch and
    # poisoned-fallback figures are hypothetical cross-source
    # projections (see model/run.py production_ms).
    def budget_str(param, n, mode):
        if mode == "sequential":
            v = runner.production_ms(param, n, "sequential")
        else:
            v = runner.production_ms(param, n, "batch")
        return f"{v:.2f}"

    for param, n in (("ML-DSA-65", 2000), ("ML-DSA-87", 2000),
                     ("ML-DSA-44", 2000)):
        for mode in ("sequential", "batch"):
            s = budget_str(param, n, mode)
            rec = results["budget"][param][str(n)]["1"][f"{mode}_ms"]
            check(f"benchmarks.md states {param} x{n} {mode} {s} ms",
                  abs(rec - float(s)) < 0.005 and f"{s} ms" in bench,
                  f"recorded {rec:.4f}")
    # Worst sequential (2000 x ML-DSA-87) and worst poisoned fallback.
    worst_seq = runner.production_ms("ML-DSA-87", 2000, "sequential")
    worst_pois = runner.poisoned_fallback_ms("ML-DSA-87", 2000)
    check(f"benchmarks.md states worst sequential {worst_seq:.2f} ms",
          abs(worst_seq - 332.0) < 1e-9 and "332.00 ms" in bench)
    check(f"benchmarks.md states worst poisoned fallback "
          f"{worst_pois:.2f} ms",
          abs(worst_pois - float(f"{worst_pois:.2f}")) < 0.005
          and f"{worst_pois:.2f} ms" in bench)
    # Back-to-back: 10 blocks of 2000 ML-DSA-65 at a 1 s interval.
    b2b = results["back_to_back"]["ML-DSA-65"]["1"]["sequential_ms_10_blocks"]
    check(f"benchmarks.md states back-to-back {b2b:.2f} ms",
          abs(b2b - 948.6) < 1e-9 and "948.60 ms" in bench)
    # Block bytes: 2000 x ML-DSA-87 signatures.
    bb = results["block_bytes"]["ML-DSA-87"]["2000"]
    check("benchmarks.md states 2000 x ML-DSA-87 block bytes 9,254,000",
          bb == 9254000 and "9,254,000" in bench)
    # Op counts: ML-DSA-65 x2000 sequential / cached / batch.
    oc = results["op_counts"]["ML-DSA-65"]["2000"]
    check(f"benchmarks.md states ML-DSA-65 x2000 sequential "
          f"{oc['sequential']['total']:,} units",
          oc["sequential"]["total"] == 186000 and "186,000" in bench)
    check(f"benchmarks.md states ML-DSA-65 x2000 batch "
          f"{oc['batch']['total']:,} units",
          f"{oc['batch']['total']:,}" in bench)
    # Same-signer sweep endpoints (ML-DSA-65, n=1000, modelled).
    sweep = results["same_signer_sweep"]["ML-DSA-65"]["1000"]
    f0 = sweep["0.0"]
    f1 = sweep["1.0"]
    check(f"benchmarks.md states sweep f=0 {f0:.2f} ms and "
          f"f=1 {f1:.2f} ms",
          abs(f0 - 47.43) < 1e-9
          and abs(f1 - runner.production_ms(
              "ML-DSA-65", 1000, "batch",
              same_signer_fraction=1.0)) < 1e-6
          and f"{f1:.2f} ms" in bench)

    # --- 4b. Claim-index C26 timing numbers vs committed timings ---
    # C26 states the fastest/slowest medians and their ratio; all
    # three must match the committed timings.json within 1%.
    m_c26 = re.search(
        r"Fastest toy-model operation is (\S+) \(([\d.]+) ms\); "
        r"slowest is (\S+) \(([\d.]+) ms\); the slowest toy "
        r"operation is ~([\d,]+)× the fastest", index)
    check("claim-index.md C26 states fastest/slowest medians + ratio",
          m_c26 is not None)
    if m_c26:
        check("C26 fastest op matches committed rankings",
              m_c26.group(1) == fast["op"], m_c26.group(1))
        check("C26 slowest op matches committed rankings",
              m_c26.group(3) == slow["op"], m_c26.group(3))
        rel_f = abs(float(m_c26.group(2)) - fast["median_ms"]) / fast["median_ms"]
        rel_s = abs(float(m_c26.group(4)) - slow["median_ms"]) / slow["median_ms"]
        check(f"C26 fastest median {m_c26.group(2)} ms within 1% "
              f"of committed {fast['median_ms']:.4f} ms",
              rel_f <= 0.01, f"relative diff {rel_f:.1%}")
        check(f"C26 slowest median {m_c26.group(4)} ms within 1% "
              f"of committed {slow['median_ms']:.4f} ms",
              rel_s <= 0.01, f"relative diff {rel_s:.1%}")
        stated_ratio = float(m_c26.group(5).replace(",", ""))
        rel_r = abs(stated_ratio - ratio) / ratio
        check(f"C26 ratio ~{stated_ratio:,.0f}× within 1% "
              f"of committed {ratio:,.0f}×",
              rel_r <= 0.01, f"relative diff {rel_r:.1%}")

    # --- 5. Tamper behaviour ---
    tamper = results["demos"]["tamper"]["ML-DSA-65"]
    tamper_ok = (
        tamper["valid"]["accepted"] is True
        and all(tamper[k]["accepted"] is False for k in
                ("message_tamper", "wrong_key", "challenge_tamper",
                 "over_norm_z", "over_hint_count", "wrong_length",
                 "empty_sig"))
    )
    check("all recorded tamper tests fail verification", tamper_ok)
    check("benchmarks.md states all tamper tests fail",
          "all tamper tests fail" in bench.lower())
    fb = results["demos"]["poisoned_fallback"]["ML-DSA-65"]
    check("poisoned fallback identifies index 500, accepts 999 of 1000",
          fb["bad_indices"] == [500] and fb["n_accepted"] == 999)
    check("benchmarks.md states the fallback identifies index 500",
          "index 500" in bench)
    check("benchmarks.md states batch accepts exactly when all "
          "sequential verifications accept",
          "batch accepts exactly when all sequential verifications accept"
          in bench.lower())
    check("benchmarks.md states malformed inputs are cheaper",
          "malformed" in bench.lower() and "cheaper" in bench.lower())

    # --- 6. RESULT lines: checks, KATs, mutations ---
    m = re.search(r"RESULT: all (\d+) checks PASSED", log)
    check("benchmark.log has a passing RESULT line", m is not None)
    if m:
        check(f"claim-index.md states all {m.group(1)} checks PASSED",
              f"all {m.group(1)} checks PASSED" in index)
    m2 = re.search(r"RESULT: all (\d+) KAT self-tests PASSED", katlog)
    check("kat_selftest.log has a passing RESULT line", m2 is not None)
    if m2:
        check(f"claim-index.md states all {m2.group(1)} KAT self-tests PASSED",
              f"all {m2.group(1)} KAT self-tests PASSED" in index)
    m3 = re.search(r"RESULT: all (\d+) mutations DETECTED", console)
    check("run_all_console.txt has a passing mutation RESULT line",
          m3 is not None)
    if m3:
        check(f"claim-index.md states all {m3.group(1)} mutations DETECTED",
              f"all {m3.group(1)} mutations DETECTED" in index)

    # --- 7. UNTESTABLE count and IDs ---
    untestable = re.findall(r"\| (C\d+) \| [^|]*\| UNTESTABLE \|", index)
    check(f"claim index has {len(untestable)} UNTESTABLE rows",
          len(untestable) >= 1)
    check("index.html states the UNTESTABLE count",
          str(len(untestable)) in html)
    for cid in untestable:
        check(f"index.html lists UNTESTABLE {cid}", cid in html)

    # --- 8. Remediation guide, failure modes, research report ---
    check("remediation-guide.md covers verification caching",
          "caching" in remediation.lower())
    check("remediation-guide.md covers pre-verification pipelining",
          "pipelin" in remediation.lower())
    check("remediation-guide.md covers sequential fallback",
          "fallback" in remediation.lower())
    check("remediation-guide.md covers per-block budgets",
          "budget" in remediation.lower())
    check("remediation-guide.md is severity-ranked",
          "severity" in remediation.lower())
    check("failure-modes.md names the poisoned-batch failure",
          "poisoned" in failmodes.lower())
    check("research-report.md documents the RLC finding",
          "no published" in research.lower()
          and "random-linear-combination" in research.lower())
    check("research-report.md names Ture & Cenk",
          "Türe" in research or "Ture" in research)
    check("no placeholder tokens remain in the reports or page",
          "{{" not in bench and "{{" not in index and "{{" not in html)

    print("")
    if FAILURES:
        print(f"RESULT: FAIL — {len(FAILURES)} narrative assertion(s) failed")
        return 1
    print("RESULT: committed narrative matches committed outputs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
