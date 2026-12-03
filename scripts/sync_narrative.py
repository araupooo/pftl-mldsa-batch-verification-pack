#!/usr/bin/env python3
"""Re-sync the reports' timing-dependent sentences to the CURRENT run.

Reads outputs/timings.json, outputs/results.json, outputs/benchmark.log,
outputs/kat_selftest.log, and outputs/run_all_console.txt, then updates
the volatile numbers in reports/benchmarks.md, reports/claim-index.md,
and index.html:

  * the timing table in reports/benchmarks.md between the markers
    <!-- TIMING-TABLE-START --> and <!-- TIMING-TABLE-END -->
    (regenerated from outputs/timings.json, sorted by median);
  * the fastest/slowest operation sentences and the slowest/fastest
    ratio sentence in reports/benchmarks.md, reports/claim-index.md
    (C26) and index.html;
  * the timing-notes sentence in reports/benchmarks.md (cached/cold
    single-verify medians, max-hint median, poisoned-fallback median,
    and the measured cold-single-verify slowdown vs the cited
    liboqs anchors);
  * the RESULT counts (checks / KAT self-tests / mutations) in
    reports/claim-index.md;
  * the modelled budget figures quoted in index.html (ML-DSA-87
    batch time, poisoned-fallback time, same-signer sweep endpoint,
    batch unit-saving range) and the UNTESTABLE count/IDs;
  * the adversarial-latency sentence in reports/benchmarks.md
    section 7 (fastest-operation median).

IDEMPOTENCY (the F8 fix): every substitution is a REGEX match on the
sentence shape, not a one-shot {{TOKEN}} replacement. The old token
scheme was destructive — after one sync the tokens were gone, so a
second sync after a fresh run_all.sh could not update the prose and
the narrative went stale (33 check_narrative assertions failed).
Here each pattern must match EXACTLY ONCE in its file; if a pattern
is missing (because the prose was reworded without updating this
script), sync fails loudly instead of silently leaving stale
numbers. Run AFTER scripts/run_all.sh produces fresh timings;
scripts/run_all.sh runs this script itself, before regenerating
the manifests and running the narrative check.

Usage: python3 scripts/sync_narrative.py   (run from the pack directory)
Writes the three patched files. Exit 0 iff every pattern resolved.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

PACK = Path(__file__).resolve().parent.parent


def _sub_once(text: str, pattern: str, repl: str, where: str) -> str:
    """Replace exactly one regex match; fail closed otherwise."""
    new, n = re.subn(pattern, repl, text, count=1)
    assert n == 1, f"sync pattern matched {n}x (expected 1) in {where}: {pattern}"
    return new


def _fmt(x: float) -> str:
    return f"{x:.4g}"


def main() -> int:
    timings = json.loads((PACK / "outputs" / "timings.json").read_text())
    results = json.loads((PACK / "outputs" / "results.json").read_text())
    log = (PACK / "outputs" / "benchmark.log").read_text()
    katlog = (PACK / "outputs" / "kat_selftest.log").read_text()
    console = (PACK / "outputs" / "run_all_console.txt").read_text()

    order = sorted(timings["timings"].items(),
                   key=lambda kv: kv[1]["median_ms"])
    fastest, slowest = order[0][0], order[-1][0]
    f_med = timings["timings"][fastest]["median_ms"]
    s_med = timings["timings"][slowest]["median_ms"]
    ratio = round(s_med / f_med)

    m = re.search(r"RESULT: all (\d+) checks PASSED", log)
    assert m, "benchmark.log has no passing RESULT line"
    n_checks = m.group(1)
    m2 = re.search(r"RESULT: all (\d+) KAT self-tests PASSED", katlog)
    assert m2, "kat_selftest.log has no passing RESULT line"
    n_kat = m2.group(1)
    m3 = re.search(r"RESULT: all (\d+) mutations DETECTED", console)
    assert m3, "run_all_console.txt has no mutation RESULT line"
    n_mut = m3.group(1)

    # Modelled budget figures quoted in index.html (recomputed from
    # results.json, never hardcoded).
    bat87 = results["budget"]["ML-DSA-87"]["2000"]["1"]["batch_ms"]
    pois87 = results["poisoned_fallback_ms"]["ML-DSA-87"]["2000"]
    sweep_f1 = results["same_signer_sweep"]["ML-DSA-65"]["1000"]["1.0"]
    savings = []
    for param in results["op_counts"]:
        for n, row in results["op_counts"][param].items():
            seq = row["sequential"]["total"]
            savings.append(100.0 * (seq - row["batch"]["total"]) / seq)
    save_lo, save_hi = round(min(savings)), round(max(savings))

    # Measured cold-single-verify slowdown vs the cited liboqs
    # anchors (toy wall clock vs published C times, same machine run).
    anchors_us = {"ML-DSA-44": 28.03, "ML-DSA-65": 47.43,
                  "ML-DSA-87": 166.0}
    slowdown = {}
    for param, us in anchors_us.items():
        op = f"verify_single_{param[-2:]}_cold"
        slowdown[param] = (timings["timings"][op]["median_ms"] * 1000.0 / us)

    # UNTESTABLE claims, read from the claim index itself.
    index_text = (PACK / "reports" / "claim-index.md").read_text()
    untestable = re.findall(r"\| (C\d+) \| [^|]*\| UNTESTABLE \|",
                            index_text)

    # --- reports/benchmarks.md ---
    bench = (PACK / "reports" / "benchmarks.md").read_text()

    table_lines = ["| operation | median | reps | p95 | max |",
                   "|---|---|---|---|---|"]
    for op, stats in order:
        table_lines.append(
            f"| {op} | {stats['median_ms']:.4g} ms | {stats['reps']} | "
            f"{stats['p95_ms']:.4g} ms | {stats['max_ms']:.4g} ms |")
    table_text = "\n".join(table_lines)
    start = "<!-- TIMING-TABLE-START -->"
    end = "<!-- TIMING-TABLE-END -->"
    assert start in bench and end in bench, "timing-table markers missing"
    pre, rest = bench.split(start, 1)
    _, post = rest.split(end, 1)
    bench = pre + start + "\n" + table_text + "\n" + end + post

    bench = _sub_once(
        bench,
        r"Fastest toy-model operation is \S+ \([\d.]+ ms\)",
        f"Fastest toy-model operation is {fastest} ({_fmt(f_med)} ms)",
        "benchmarks.md")
    bench = _sub_once(
        bench,
        r"Slowest toy-model operation is \S+ \([\d.]+ ms\)",
        f"Slowest toy-model operation is {slowest} ({_fmt(s_med)} ms)",
        "benchmarks.md")
    bench = _sub_once(
        bench,
        r"~[\d,]+× the fastest",
        f"~{ratio:,}× the fastest",
        "benchmarks.md")
    # Timing-notes slowdown sentence (was the unsupported
    # "roughly 100–1000x slower" claim; now the measured range).
    # The pattern matches BOTH the old wording and the new wording,
    # so the sync stays idempotent across runs.
    bench = _sub_once(
        bench,
        r"(?:The toy model is roughly 100–1000× slower than\n"
        r"production code in absolute terms — only the RATIOS between modes\n"
        r"are meaningful\.|On the committed run, cold single-verify "
        r"medians ran [\d.]+× \(ML-DSA-44\), [\d.]+× \(ML-DSA-65\), "
        r"and [\d.]+× \(ML-DSA-87\) the cited liboqs anchors — the "
        r"toy's absolute wall clocks happen to land within a few "
        r"multiples of the anchors on this machine, which is "
        r"coincidence, not a performance claim: only the RATIOS "
        r"between modes are meaningful\.)",
        f"On the committed run, cold single-verify medians ran "
        f"{slowdown['ML-DSA-44']:.2f}× (ML-DSA-44), "
        f"{slowdown['ML-DSA-65']:.2f}× (ML-DSA-65), and "
        f"{slowdown['ML-DSA-87']:.2f}× (ML-DSA-87) the cited liboqs "
        f"anchors — the toy's absolute wall clocks happen to land "
        f"within a few multiples of the anchors on this machine, "
        f"which is coincidence, not a performance claim: only the "
        f"RATIOS between modes are meaningful.",
        "benchmarks.md")
    # Per-operation timing-notes sentence (cached/cold, max-hint,
    # poisoned fallback medians).
    cached65 = timings["timings"]["verify_single_65_cached"]["median_ms"]
    cold65 = timings["timings"]["verify_single_65_cold"]["median_ms"]
    maxhint = timings["timings"]["adv_max_hint_65"]["median_ms"]
    pois_fb = timings["timings"]["adv_poisoned_fallback_1000_65"]["median_ms"]
    bench = _sub_once(
        bench,
        r"Per-operation: cached-A single verification is[ \n]"
        r"~[\d.]+(?:–[\d.]+)?× faster than cold-A \(ML-DSA-65: [\d.]+ ms "
        r"cached vs [\d.]+ ms cold\); max-hint verification "
        r"\([\d.]+ ms\) costs more than a median-hint verification; "
        r"the poisoned-batch fallback for 1,000 ML-DSA-65 signatures "
        r"\([\d.]+ ms\) costs roughly the batch plus a full sequential "
        r"re-verification\.",
        f"Per-operation: cached-A single verification is "
        f"~{cold65 / cached65:.1f}× faster than cold-A (ML-DSA-65: "
        f"{_fmt(cached65)} ms cached vs {_fmt(cold65)} ms cold); "
        f"max-hint verification ({_fmt(maxhint)} ms) costs more than "
        f"a median-hint verification; the poisoned-batch fallback "
        f"for 1,000 ML-DSA-65 signatures ({_fmt(pois_fb)} ms) costs "
        f"roughly the batch plus a full sequential re-verification.",
        "benchmarks.md")
    # Adversarial-latency sentence in section 7 (fastest median).
    bench = _sub_once(
        bench,
        r"malformed inputs reject at\nthe pre-checks in ~[\d.]+ ms "
        r"\(toy time\)",
        f"malformed inputs reject at\nthe pre-checks in "
        f"~{_fmt(f_med)} ms (toy time)",
        "benchmarks.md")
    (PACK / "reports" / "benchmarks.md").write_text(bench)
    print("patched reports/benchmarks.md")

    # --- reports/claim-index.md ---
    index = index_text
    index = _sub_once(
        index,
        r"Fastest toy-model operation is \S+ \([\d.]+ ms\); slowest "
        r"is \S+ \([\d.]+ ms\); the slowest toy operation is "
        r"~[\d,]+× the fastest",
        f"Fastest toy-model operation is {fastest} ({_fmt(f_med)} ms); "
        f"slowest is {slowest} ({_fmt(s_med)} ms); the slowest toy "
        f"operation is ~{ratio:,}× the fastest",
        "claim-index.md")
    index = _sub_once(
        index,
        r"all \d+ checks PASSED in the benchmark run",
        f"all {n_checks} checks PASSED in the benchmark run",
        "claim-index.md")
    index = _sub_once(
        index,
        r"all \d+ KAT self-tests PASSED",
        f"all {n_kat} KAT self-tests PASSED",
        "claim-index.md")
    index = _sub_once(
        index,
        r"all \d+ mutations DETECTED",
        f"all {n_mut} mutations DETECTED",
        "claim-index.md")
    (PACK / "reports" / "claim-index.md").write_text(index)
    print("patched reports/claim-index.md")

    # --- index.html ---
    html = (PACK / "index.html").read_text()
    html = _sub_once(
        html,
        r"Fastest toy-model operation is \S+\n\([\d.]+ ms\)",
        f"Fastest toy-model operation is {fastest}\n({_fmt(f_med)} ms)",
        "index.html")
    html = _sub_once(
        html,
        r"Slowest toy-model operation is \S+\n\([\d.]+ ms\)",
        f"Slowest toy-model operation is {slowest}\n({_fmt(s_med)} ms)",
        "index.html")
    html = _sub_once(
        html,
        r"batching (?:halves it to|cuts it to) [\d.]+ ms",
        f"batching cuts it to {bat87:.2f} ms",
        "index.html")
    html = _sub_once(
        html,
        r"Poisoned batch worst case \(batch \+ full sequential fallback\):\n[\d.]+ ms",
        f"Poisoned batch worst case (batch + full sequential fallback):\n{pois87:.2f} ms",
        "index.html")
    html = _sub_once(
        html,
        r"and [\d.]+ ms at 100% \(modelled\)",
        f"and {sweep_f1:.2f} ms at 100% (modelled)",
        "index.html")
    html = _sub_once(
        html,
        r"saves \d+–\d+% of toy-model work units",
        f"saves {save_lo}–{save_hi}% of toy-model work units",
        "index.html")
    html = _sub_once(
        html,
        r"and \d+ UNTESTABLE\n\(C[\d, C]+\)",
        f"and {len(untestable)} UNTESTABLE\n"
        f"({', '.join(untestable)})",
        "index.html")
    (PACK / "index.html").write_text(html)
    print("patched index.html")

    print(f"fastest {fastest} ({f_med:.4f} ms); "
          f"slowest {slowest} ({s_med:.4f} ms); ratio ~{ratio:,}x; "
          f"checks {n_checks}; KAT {n_kat}; mutations {n_mut}; "
          f"UNTESTABLE {len(untestable)} ({', '.join(untestable)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
