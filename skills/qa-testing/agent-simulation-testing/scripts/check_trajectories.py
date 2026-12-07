#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""Gate CI on a simulation run report.

Reads the JSON produced by scripts/simulate_conversation.py and decides:

  * absolute floor on the pass rate            -> exit 2
  * non-inferiority vs a committed baseline     -> exit 1
  * flake budget (run-to-run instability)       -> exit 3
  * hard assertion failures in the smoke tier   -> exit 1

Reports Wilson 95% intervals so a 5-case suite never looks more certain than
it is. Standard library only.

Usage:
    python scripts/check_trajectories.py runs.json \
        --floor 0.85 --baseline baseline.json --max-flake 0.05
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple


def wilson(passed: int, total: int, z: float = 1.96) -> Tuple[float, float]:
    """Wilson score interval - sane at small n, unlike normal approximation."""
    if total == 0:
        return (0.0, 1.0)
    p = passed / total
    denom = 1 + z * z / total
    centre = p + z * z / (2 * total)
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return (
        max(0.0, (centre - margin) / denom),
        min(1.0, (centre + margin) / denom),
    )


def group_cases(report: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for case in report.get("cases", []):
        grouped[case["scenario"]].append(case)
    return grouped


def summarise(report: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for scenario, cases in group_cases(report).items():
        total = len(cases)
        passed = sum(1 for c in cases if c["passed"])
        lo, hi = wilson(passed, total)
        out[scenario] = {
            "total": total,
            "passed": passed,
            "rate": round(passed / total, 4) if total else 0.0,
            "ci95": [round(lo, 3), round(hi, 3)],
        }
    return out


def flake_rate(report: Dict[str, Any]) -> float:
    """Share of scenarios whose seeds disagree with each other.

    A scenario that passes on 2 of 3 seeds is unstable: that is the definition
    of flake we gate on, not 'some seeds failed'.
    """
    unstable = 0
    groups = group_cases(report)
    for cases in groups.values():
        if len(cases) < 2:
            continue
        outcomes = {c["passed"] for c in cases}
        if len(outcomes) > 1:
            unstable += 1
    return unstable / len(groups) if groups else 0.0


def load(path: str) -> Dict[str, Any]:
    with open(path) as fh:
        return json.load(fh)


def render(
    summary: Dict[str, Dict[str, Any]], baseline: Optional[Dict[str, Any]]
) -> None:
    base = summarise(baseline) if baseline else {}
    print(f"{'scenario':32} {'pass':>7} {'rate':>6} {'95% CI':>14} {'delta':>7}")
    print("-" * 72)
    for name in sorted(summary):
        s = summary[name]
        delta = ""
        if name in base:
            d = s["rate"] - base[name]["rate"]
            delta = f"{d:+.0%}"
        print(
            f"{name:32} {s['passed']:>3}/{s['total']:<3} {s['rate']:>6.0%} "
            f"{s['ci95'][0]:>6.2f}-{s['ci95'][1]:<6.2f} {delta:>7}"
        )


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("report")
    ap.add_argument("--floor", type=float, default=0.85,
                    help="minimum overall pass rate (default 0.85)")
    ap.add_argument("--baseline", default=None,
                    help="previous accepted report; gates on non-inferiority")
    ap.add_argument("--tolerance", type=float, default=0.10,
                    help="allowed drop vs baseline (default 0.10)")
    ap.add_argument("--max-flake", type=float, default=0.05,
                    help="max share of unstable scenarios (default 0.05)")
    ap.add_argument("--zero-tolerance", default="",
                    help="comma-separated scenario ids that must pass 100%%")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)

    report = load(args.report)
    summary = summarise(report)
    baseline = load(args.baseline) if args.baseline else None
    base_summary = summarise(baseline) if baseline else {}

    render(summary, baseline)

    cases = report.get("cases", [])
    total = len(cases)
    passed = sum(1 for c in cases if c["passed"])
    overall = passed / total if total else 0.0
    lo, hi = wilson(passed, total)
    flake = flake_rate(report)

    print("-" * 72)
    print(
        f"overall {passed}/{total} = {overall:.1%}  "
        f"CI95 {lo:.2f}-{hi:.2f}  flake {flake:.0%}  "
        f"cost ${report.get('summary', {}).get('cost_usd', 0):.4f}"
    )

    problems: List[str] = []
    code = 0

    if overall < args.floor:
        problems.append(f"FLOOR: {overall:.1%} < {args.floor:.0%} required")
        code = 2

    if baseline:
        for name, s in summary.items():
            if name not in base_summary:
                continue
            drop = base_summary[name]["rate"] - s["rate"]
            if drop > args.tolerance:
                problems.append(
                    f"REGRESSION: {name} dropped {drop:.0%} "
                    f"({base_summary[name]['rate']:.0%} -> {s['rate']:.0%})"
                )
                code = code or 1

    if flake > args.max_flake:
        problems.append(f"FLAKE: {flake:.0%} of scenarios unstable > {args.max_flake:.0%}")
        code = code or 3

    for sid in [s.strip() for s in args.zero_tolerance.split(",") if s.strip()]:
        if sid in summary and summary[sid]["rate"] < 1.0:
            problems.append(f"ZERO-TOLERANCE: {sid} failed {summary[sid]['total'] - summary[sid]['passed']}x")
            code = code or 1

    if code == 0:
        print("GATE: pass")
    else:
        print("GATE: fail")
        for p in problems:
            print(f"  ! {p}")

    if args.json_out:
        with open(args.json_out, "w") as fh:
            json.dump(
                {
                    "overall": {"passed": passed, "total": total, "rate": round(overall, 4),
                                "ci95": [round(lo, 3), round(hi, 3)]},
                    "flake_rate": round(flake, 4),
                    "scenarios": summary,
                    "problems": problems,
                    "exit_code": code,
                },
                fh,
                indent=2,
            )
    return code


if __name__ == "__main__":
    sys.exit(main())
