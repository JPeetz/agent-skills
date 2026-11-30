#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""budget_plan.py -- token budget planner for agent prompts.

Given a context window and the sizes of the segments you intend to put in it,
this tool produces the four-segment budget table (system / task / retrieved /
output reserve), utilization against the usable window, cost estimates, and a
list of actionable warnings for the usual context-engineering failures:

  - output reserve missing or too small (truncated generation)
  - retrieved share too high (lost-in-the-middle, distractor dilution)
  - system prompt too fat (rules drowning each other, cache cost)
  - window over budget (hard failure) or in the "saturated/diluted" zone
  - compaction threshold advice (compact at 75% of usable, not at the wall)

Stdlib only. Read-only. Emits markdown (default) or JSON.

Usage:
  python3 budget_plan.py --window 128000 \
      --segment "system=8000" --segment "task=14000" \
      --segment "retrieved=60000" --reserve-pct 20
  python3 budget_plan.py --config plan.json
  python3 budget_plan.py --config plan.json --json
  python3 budget_plan.py --print-schema
  python3 budget_plan.py --self-test
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

VERSION = "1.0.0"

# Canonical segment kinds and their healthy share of the *usable* window.
# (low, high) as fractions. "output" is handled via reserve.
SEGMENT_GUIDES: Dict[str, Tuple[float, float]] = {
    "system": (0.05, 0.18),
    "task": (0.15, 0.40),
    "retrieved": (0.10, 0.50),
}
RESERVE_GUIDE = (0.10, 0.25)   # share of total window
COMPACT_AT = 0.75              # fraction of usable window that triggers compaction
DILUTION_ZONE = 0.90           # usable utilization above which quality dilutes

SEGMENT_ALIASES = {
    "sys": "system", "policy": "system", "instructions": "system",
    "prompt": "system", "tools": "system", "tool_defs": "system",
    "working": "task", "state": "task", "plan": "task", "history": "task",
    "context": "retrieved", "reference": "retrieved", "docs": "retrieved",
    "retrieval": "retrieved", "files": "retrieved", "rag": "retrieved",
}


def canon_kind(name: str) -> str:
    n = name.strip().lower().replace(" ", "_").replace("-", "_")
    if n in SEGMENT_GUIDES:
        return n
    return SEGMENT_ALIASES.get(n, n)


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

@dataclass
class Segment:
    name: str
    tokens: int
    share_usable: float = 0.0
    share_window: float = 0.0
    guide: Optional[Tuple[float, float]] = None


@dataclass
class Plan:
    window: int
    reserve_tokens: int
    reserve_pct: float
    usable: int
    segments: List[Segment] = field(default_factory=list)
    used: int = 0
    utilization: float = 0.0           # of usable
    utilization_total: float = 0.0     # of window, including reserve
    headroom: int = 0
    compact_at_tokens: int = 0
    warnings: List[Dict[str, str]] = field(default_factory=list)
    cost: Optional[Dict[str, Any]] = None

    @property
    def ok(self) -> bool:
        return not any(w["level"] == "error" for w in self.warnings)


def _warn(plan: Plan, level: str, code: str, msg: str) -> None:
    plan.warnings.append({"level": level, "code": code, "message": msg})


def build_plan(window: int, reserve_pct: float, segments: List[Tuple[str, int]],
               price_per_mtok: Optional[float] = None,
               calls: int = 1000) -> Plan:
    if window <= 0:
        raise ValueError("window must be positive")
    if not (0 <= reserve_pct < 100):
        raise ValueError("reserve_pct must be in [0, 100)")
    if any(t < 0 for _, t in segments):
        raise ValueError("segment token counts must be >= 0")

    reserve_tokens = int(round(window * reserve_pct / 100.0))
    usable = window - reserve_tokens
    plan = Plan(window=window, reserve_tokens=reserve_tokens,
                reserve_pct=reserve_pct, usable=usable)

    for name, tokens in segments:
        kind = canon_kind(name)
        plan.segments.append(Segment(
            name=name, tokens=tokens,
            share_usable=(tokens / usable if usable else 0.0),
            share_window=tokens / window,
            guide=SEGMENT_GUIDES.get(kind),
        ))
    plan.used = sum(s.tokens for s in plan.segments)
    plan.utilization = plan.used / usable if usable else 0.0
    plan.utilization_total = (plan.used + reserve_tokens) / window
    plan.headroom = usable - plan.used
    plan.compact_at_tokens = int(compact_at(usable) * usable)

    # --- warnings ---------------------------------------------------------
    rp = reserve_pct / 100.0
    if reserve_tokens == 0:
        _warn(plan, "error", "NO_OUTPUT_RESERVE",
              "No output reserve. Generation will truncate mid-structure and "
              "tool-call JSON will break. Reserve 10-20% of the window.")
    elif rp < RESERVE_GUIDE[0]:
        _warn(plan, "warn", "SMALL_OUTPUT_RESERVE",
              f"Output reserve is {reserve_pct:.0f}% of the window; guide is "
              f"10-20%. Long or structured outputs may clip.")
    elif rp > RESERVE_GUIDE[1]:
        _warn(plan, "info", "LARGE_OUTPUT_RESERVE",
              f"Output reserve is {reserve_pct:.0f}% of the window; that is a lot "
              f"of unused capacity unless outputs are very long.")

    if plan.headroom < 0:
        _warn(plan, "error", "OVER_BUDGET",
              f"Segments exceed the usable window by {-plan.headroom} tokens. "
              f"Cut {abs(plan.headroom)} tokens or the request will be rejected "
              f"or silently truncated.")
    elif plan.utilization > DILUTION_ZONE:
        _warn(plan, "warn", "DILUTION_ZONE",
              f"Usable window is {plan.utilization*100:.0f}% full (>90%). Expect "
              f"lost-in-the-middle and distractor dilution; fetch less / compact.")
    elif plan.utilization > COMPACT_AT:
        _warn(plan, "info", "COMPACT_SOON",
              f"Usable window is {plan.utilization*100:.0f}% full. Plan a "
              f"compaction at {plan.compact_at_tokens:,} tokens (75% of usable), "
              f"not at the wall.")

    # Per-kind share guidance
    by_kind: Dict[str, int] = {}
    for s in plan.segments:
        k = canon_kind(s.name)
        by_kind[k] = by_kind.get(k, 0) + s.tokens
    for kind, (lo, hi) in SEGMENT_GUIDES.items():
        if kind not in by_kind or usable == 0:
            continue
        share = by_kind[kind] / usable
        if share > hi + 1e-9:
            _warn(plan, "warn", f"{kind.upper()}_TOO_LARGE",
                  f"'{kind}' is {share*100:.0f}% of the usable window "
                  f"(guide <= {hi*100:.0f}%). "
                  + {"system": "Rules will drown each other; cut to principles.",
                     "task": "The agent will restate the plan instead of acting.",
                     "retrieved": "Fetch on demand instead of preloading; the "
                                  "middle is where attention dies."}.get(kind, ""))
        elif share < lo - 1e-9 and kind in ("task", "retrieved"):
            _warn(plan, "info", f"{kind.upper()}_SMALL",
                  f"'{kind}' is only {share*100:.0f}% of the usable window "
                  f"(guide >= {lo*100:.0f}%); check you are not starving the task.")

    # Unknown kinds
    for k in by_kind:
        if k not in SEGMENT_GUIDES:
            _warn(plan, "info", "UNCLASSIFIED_SEGMENT",
                  f"Segment '{k}' has no guide; classify it as system/task/"
                  f"retrieved so the budget is meaningful.")

    # --- cost -------------------------------------------------------------
    if price_per_mtok is not None and price_per_mtok >= 0:
        in_tokens = min(plan.used, usable) + reserve_tokens  # input side approx
        per_call = in_tokens / 1_000_000 * price_per_mtok
        plan.cost = {
            "price_per_mtok": price_per_mtok,
            "input_tokens_per_call": in_tokens,
            "cost_per_call": round(per_call, 6),
            "cost_per_1k_calls": round(per_call * calls, 4),
            "calls": calls,
            "note": "input-only estimate; excludes cached-token discounts and "
                    "output pricing",
        }
    return plan


def compact_at(usable: int) -> float:
    return COMPACT_AT


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render_markdown(plan: Plan) -> str:
    lines: List[str] = []
    lines.append(f"# Context budget plan (v{VERSION})")
    lines.append("")
    lines.append(f"- window: **{plan.window:,}** tokens")
    lines.append(f"- output reserve: **{plan.reserve_tokens:,}** "
                 f"({plan.reserve_pct:.1f}% of window)")
    lines.append(f"- usable: **{plan.usable:,}** tokens")
    lines.append(f"- used by segments: **{plan.used:,}** "
                 f"({plan.utilization*100:.1f}% of usable, "
                 f"{plan.utilization_total*100:.1f}% of window)")
    lines.append(f"- headroom: **{plan.headroom:,}** tokens")
    lines.append(f"- compact at: **{plan.compact_at_tokens:,}** tokens "
                 f"(75% of usable)")
    lines.append("")

    lines.append("## Segment table")
    lines.append("")
    lines.append("| Segment | Tokens | % usable | % window | guide (of usable) |")
    lines.append("|---|---:|---:|---:|---|")
    for s in plan.segments:
        guide = (f"{s.guide[0]*100:.0f}-{s.guide[1]*100:.0f}%"
                 if s.guide else "—")
        flag = ""
        if s.guide and (s.share_usable > s.guide[1] + 1e-9):
            flag = " ⚠"
        elif s.guide and (s.share_usable < s.guide[0] - 1e-9):
            flag = " ↓"
        lines.append(f"| {s.name}{flag} | {s.tokens:,} | "
                     f"{s.share_usable*100:.1f}% | {s.share_window*100:.1f}% | "
                     f"{guide} |")
    lines.append(f"| **output reserve** | {plan.reserve_tokens:,} | — | "
                 f"{plan.reserve_pct:.1f}% | 10-25% of window |")
    lines.append(f"| **total** | {plan.used + plan.reserve_tokens:,} | — | "
                 f"{plan.utilization_total*100:.1f}% | — |")
    lines.append("")

    if plan.cost:
        c = plan.cost
        lines.append("## Cost estimate")
        lines.append("")
        lines.append(f"- price: ${c['price_per_mtok']}/1M input tokens")
        lines.append(f"- input tokens per call: {c['input_tokens_per_call']:,}")
        lines.append(f"- cost per call: ${c['cost_per_call']}")
        lines.append(f"- cost per {c['calls']:,} calls: "
                     f"${c['cost_per_1k_calls']:,}")
        lines.append(f"- _{c['note']}_")
        lines.append("")

    lines.append("## Warnings")
    lines.append("")
    if not plan.warnings:
        lines.append("- none — budget is balanced.")
    for w in plan.warnings:
        icon = {"error": "✗", "warn": "⚠", "info": "·"}.get(w["level"], "·")
        lines.append(f"- {icon} **{w['code']}** — {w['message']}")
    lines.append("")
    lines.append(f"**Verdict:** {'FAIL — fix errors' if not plan.ok else 'PASS'}")
    return "\n".join(lines)


def to_json(plan: Plan) -> Dict[str, Any]:
    return {
        "tool": "budget_plan",
        "version": VERSION,
        "window": plan.window,
        "reserve_tokens": plan.reserve_tokens,
        "reserve_pct": plan.reserve_pct,
        "usable": plan.usable,
        "used": plan.used,
        "utilization_usable": round(plan.utilization, 4),
        "utilization_window": round(plan.utilization_total, 4),
        "headroom": plan.headroom,
        "compact_at_tokens": plan.compact_at_tokens,
        "segments": [
            {"name": s.name, "tokens": s.tokens,
             "share_usable": round(s.share_usable, 4),
             "share_window": round(s.share_window, 4),
             "guide": list(s.guide) if s.guide else None}
            for s in plan.segments
        ],
        "cost": plan.cost,
        "warnings": plan.warnings,
        "verdict": "pass" if plan.ok else "fail",
    }


SCHEMA = {
    "window": {"type": "int", "required": True,
               "help": "total context window in tokens"},
    "reserve_pct": {"type": "float", "default": 15.0,
                    "help": "percent of window held for output (10-20 typical)"},
    "segments": {"type": "list[{name, tokens}]", "required": True,
                 "help": "named segments; names mapping to system/task/retrieved "
                         "get share guidance (aliases supported)"},
    "price_per_mtok": {"type": "float", "optional": True,
                       "help": "input price per million tokens for cost estimate"},
    "calls": {"type": "int", "default": 1000,
              "help": "call count for the cost estimate"},
}


def load_config(path: str) -> Tuple[int, float, List[Tuple[str, int]], Optional[float], int]:
    with open(path, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)
    if "window" not in cfg or "segments" not in cfg:
        raise ValueError("config requires 'window' and 'segments'")
    segs: List[Tuple[str, int]] = []
    for s in cfg["segments"]:
        if isinstance(s, dict):
            segs.append((str(s["name"]), int(s["tokens"])))
        elif isinstance(s, (list, tuple)) and len(s) == 2:
            segs.append((str(s[0]), int(s[1])))
        else:
            raise ValueError(f"bad segment: {s!r}")
    return (int(cfg["window"]), float(cfg.get("reserve_pct", 15.0)), segs,
            (float(cfg["price_per_mtok"]) if cfg.get("price_per_mtok") is not None else None),
            int(cfg.get("calls", 1000)))


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

def _selftest() -> int:
    checks: List[Tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        checks.append((name, bool(cond), detail))

    # 1. Balanced plan
    p = build_plan(128000, 20, [("system", 8000), ("task", 14000),
                                ("retrieved", 40000)])
    check("balanced has no errors", p.ok, str(p.warnings))
    check("usable = window - reserve", p.usable == 128000 - 25600, str(p.usable))
    check("headroom correct", p.headroom == p.usable - 62000, str(p.headroom))
    check("utilization sane", abs(p.utilization - 62000 / p.usable) < 1e-9)

    # 2. No reserve -> error
    p = build_plan(100000, 0, [("system", 5000), ("task", 5000)])
    check("no reserve errors",
          any(w["code"] == "NO_OUTPUT_RESERVE" and w["level"] == "error"
              for w in p.warnings) and not p.ok, str(p.warnings))

    # 3. Over budget -> error and negative headroom
    p = build_plan(10000, 10, [("system", 4000), ("task", 4000),
                               ("retrieved", 4000)])
    check("over budget errors",
          any(w["code"] == "OVER_BUDGET" for w in p.warnings)
          and p.headroom < 0, str(p.headroom))

    # 4. Retrieved too large -> warn
    p = build_plan(100000, 15, [("system", 8000), ("task", 10000),
                                ("retrieved", 70000)])
    check("retrieved-too-large warns",
          any(w["code"] == "RETRIEVED_TOO_LARGE" for w in p.warnings),
          str([w["code"] for w in p.warnings]))

    # 5. System too large -> warn
    p = build_plan(100000, 15, [("system", 20000), ("task", 20000),
                                ("retrieved", 20000)])
    check("system-too-large warns",
          any(w["code"] == "SYSTEM_TOO_LARGE" for w in p.warnings),
          str([w["code"] for w in p.warnings]))

    # 6. Aliases map to canonical kinds
    check("alias mapping", canon_kind("working") == "task"
          and canon_kind("docs") == "retrieved"
          and canon_kind("policy") == "system")

    # 7. Compaction point is 75% of usable
    p = build_plan(100000, 20, [("system", 5000)])
    check("compact at 75% usable", p.compact_at_tokens == int(0.75 * 80000),
          str(p.compact_at_tokens))

    # 8. Dilution zone warn at >90%
    p = build_plan(100000, 10, [("system", 5000), ("task", 20000),
                                ("retrieved", 61000)])
    check("dilution zone warns",
          any(w["code"] == "DILUTION_ZONE" for w in p.warnings),
          str([w["code"] for w in p.warnings]))

    # 9. Cost math
    p = build_plan(100000, 20, [("system", 10000), ("task", 10000)],
                   price_per_mtok=3.0, calls=1000)
    # input ≈ used + reserve = 40000 tokens -> 0.04 * 3 = 0.12 per call
    check("cost per call", p.cost is not None and
          abs(p.cost["cost_per_call"] - 0.12) < 1e-9, str(p.cost))
    check("cost per 1k", p.cost is not None and
          abs(p.cost["cost_per_1k_calls"] - 120.0) < 1e-6, str(p.cost))

    # 10. Determinism + JSON round-trip
    a = json.dumps(to_json(p), sort_keys=True)
    b = json.dumps(to_json(build_plan(100000, 20,
                                      [("system", 10000), ("task", 10000)],
                                      price_per_mtok=3.0, calls=1000)),
                   sort_keys=True)
    check("deterministic", a == b)

    # 11. Markdown contains the table and verdict
    md = render_markdown(build_plan(128000, 20, [("system", 8000)]))
    check("markdown table", "| Segment | Tokens |" in md and "Verdict" in md)

    # 12. Zero segments is valid but warns if reserve missing
    check("empty segments ok", build_plan(1000, 10, []).ok)

    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        status = "PASS" if ok else "FAIL"
        line = f"  [{status}] {name}"
        if not ok and detail:
            line += f"  ({detail})"
        print(line)
    print(f"\n{passed}/{len(checks)} checks passed")
    return 0 if passed == len(checks) else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="budget_plan.py",
        description="Plan a token budget for an agent prompt/context window.",
    )
    p.add_argument("--config", help="JSON config: {window, reserve_pct, segments, ...}")
    p.add_argument("--window", type=int, help="context window in tokens")
    p.add_argument("--reserve-pct", type=float, default=None,
                   help="percent of window reserved for output (default 15)")
    p.add_argument("--segment", action="append", default=[],
                   metavar="NAME=TOKENS", help="repeatable segment spec")
    p.add_argument("--price-per-mtok", type=float, default=None,
                   help="input price per 1M tokens for the cost estimate")
    p.add_argument("--calls", type=int, default=1000,
                   help="call count for cost estimate (default 1000)")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--print-schema", action="store_true")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = p.parse_args(argv)

    if args.self_test:
        return _selftest()
    if args.print_schema:
        print(json.dumps(SCHEMA, indent=2))
        return 0

    try:
        if args.config:
            window, reserve_pct, segs, price, calls = load_config(args.config)
            if args.reserve_pct is not None:
                reserve_pct = args.reserve_pct
            if args.price_per_mtok is not None:
                price = args.price_per_mtok
        else:
            if args.window is None:
                print("error: pass --window or --config", file=sys.stderr)
                return 2
            window = args.window
            reserve_pct = 15.0 if args.reserve_pct is None else args.reserve_pct
            segs = []
            for spec in args.segment:
                if "=" not in spec:
                    print(f"error: bad --segment {spec!r} (use NAME=TOKENS)",
                          file=sys.stderr)
                    return 2
                name, val = spec.rsplit("=", 1)
                try:
                    segs.append((name.strip(), int(val.replace(",", ""))))
                except ValueError:
                    print(f"error: bad token count in {spec!r}", file=sys.stderr)
                    return 2
            price = args.price_per_mtok
            calls = args.calls

        plan = build_plan(window, reserve_pct, segs,
                          price_per_mtok=price, calls=calls)
    except (ValueError, OSError, KeyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    print(json.dumps(to_json(plan), indent=2) if args.json
          else render_markdown(plan))
    return 0 if plan.ok else 1


if __name__ == "__main__":
    sys.exit(main())
