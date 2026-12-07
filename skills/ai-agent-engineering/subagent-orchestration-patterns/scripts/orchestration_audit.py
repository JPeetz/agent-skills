#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""orchestration_audit.py -- validate a subagent orchestration plan before you pay for it.

Reads a JSON plan describing a topology and its workers, then checks the things
that actually cause incidents: unbounded fan-out, two workers writing the same
path, missing result contracts, dependency cycles, no failure policy, and a
budget that cannot cover the plan. It also emits a rough cost estimate.

Plan shape (only `workers` is strictly required):

  {
    "objective": "review PR 412",
    "topology": "fan-out",              # supervisor|fan-out|pipeline|debate|ensemble|router
    "parent": {"budget_tokens": 200000},
    "shared_prefix_tokens": 2500,
    "max_width": 10,
    "depth": 1,
    "workers": [
      {
        "id": "review-auth",
        "role": "reviewer",
        "tools": ["read_file", "git_diff"],
        "writes": ["src/auth/"],
        "contract": "ReviewResult",
        "failure_handling": "retry",     # retry|block|fail|partial
        "budget_tokens": 20000,
        "depends_on": []
      }
    ]
  }

Checks (E = error, W = warning):

  E1 unknown topology
  E2 duplicate worker id
  E3 missing result contract
  E4 missing / invalid failure_handling
  E5 two workers may write the same path
  E6 dependency cycle
  E7 fan-out or ensemble worker has dependencies (not independent)
  E8 plan budget exceeds the parent budget
  E9 worker writes without declaring a write scope
  W1 fan-out width above max_width
  W2 nested spawning beyond depth 2
  W3 no workers at all
  W4 worker budget above half the parent budget

Stdlib only, read-only. Exit: 0 clean (warnings allowed), 1 errors, 2 usage.

Usage:
  python3 orchestration_audit.py plan.json
  python3 orchestration_audit.py plan.json --json
  python3 orchestration_audit.py plan.json --price-in 3 --price-out 15
  python3 orchestration_audit.py --self-test
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

VERSION = "1.0.0"

TOPOLOGIES = {"supervisor", "fan-out", "pipeline", "debate", "ensemble", "router"}
INDEPENDENT_TOPOLOGIES = {"fan-out", "ensemble"}
FAILURE_POLICIES = {"retry", "block", "fail", "partial"}
WRITE_TOOLS = {"write_file", "edit_file", "apply_patch", "str_replace", "create_file", "delete_file"}

DEFAULT_BRIEF_TOKENS = 800
DEFAULT_OVERHEAD_FRACTION = 0.05
DEFAULT_INPUT_SHARE = 0.7
DEFAULT_PRICE_IN = 3.0    # USD per 1M input tokens
DEFAULT_PRICE_OUT = 15.0  # USD per 1M output tokens


@dataclass
class Finding:
    level: str  # "error" | "warning"
    code: str
    message: str
    worker: Optional[str] = None

    def as_dict(self) -> Dict[str, Any]:
        d = {"level": self.level, "code": self.code, "message": self.message}
        if self.worker:
            d["worker"] = self.worker
        return d


@dataclass
class Plan:
    topology: str = "supervisor"
    objective: str = ""
    parent_budget: int = 0
    shared_prefix_tokens: int = 0
    max_width: int = 10
    depth: int = 1
    workers: List[Dict[str, Any]] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def load_plan(path: str) -> Plan:
    with open(path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    if not isinstance(raw, dict):
        raise ValueError("plan root must be a JSON object")
    parent = raw.get("parent") or {}
    if not isinstance(parent, dict):
        parent = {}
    workers = raw.get("workers") or []
    if not isinstance(workers, list):
        raise ValueError("'workers' must be a list")
    return Plan(
        topology=str(raw.get("topology", "supervisor")),
        objective=str(raw.get("objective", "")),
        parent_budget=_as_int(parent.get("budget_tokens", raw.get("budget_tokens", 0))),
        shared_prefix_tokens=_as_int(raw.get("shared_prefix_tokens", 0)),
        max_width=_as_int(raw.get("max_width", 10), 10),
        depth=_as_int(raw.get("depth", 1), 1),
        workers=[w for w in workers if isinstance(w, dict)],
        raw=raw,
    )


def _norm_path(p: str) -> str:
    p = str(p).strip().replace("\\", "/")
    while p.startswith("./"):
        p = p[2:]
    return p.rstrip("/")


def paths_overlap(a: str, b: str) -> bool:
    """Conservative: equal paths, or one is an ancestor directory of the other.

    A glob's static prefix is used, so ``src/*.py`` and ``src/auth/x.py`` collide
    when the literal root is shared. Erring toward a warning is intentional.
    """
    a, b = _norm_path(a), _norm_path(b)
    if not a or not b:
        return False
    if a == b:
        return True
    for cut in ("*", "?", "["):
        idx = a.find(cut)
        if idx != -1:
            a = a[:idx]
    for cut in ("*", "?", "["):
        idx = b.find(cut)
        if idx != -1:
            b = b[:idx]
    a, b = a.rstrip("/"), b.rstrip("/")
    if not a or not b:
        return False
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def find_cycle(workers: List[Dict[str, Any]]) -> Optional[List[str]]:
    graph: Dict[str, List[str]] = {}
    for w in workers:
        wid = str(w.get("id", ""))
        deps = [str(d) for d in (w.get("depends_on") or []) if isinstance(d, (str, int))]
        graph[wid] = deps
    state: Dict[str, int] = {}
    stack: List[str] = []

    def visit(node: str) -> Optional[List[str]]:
        state[node] = 1
        stack.append(node)
        for dep in graph.get(node, []):
            if dep not in graph:
                continue
            if state.get(dep) == 1:
                idx = stack.index(dep)
                return stack[idx:] + [dep]
            if state.get(dep, 0) == 0:
                cyc = visit(dep)
                if cyc:
                    return cyc
        stack.pop()
        state[node] = 2
        return None

    for node in graph:
        if state.get(node, 0) == 0:
            cyc = visit(node)
            if cyc:
                return cyc
    return None


def audit(plan: Plan) -> List[Finding]:
    out: List[Finding] = []
    topo = plan.topology

    if topo not in TOPOLOGIES:
        out.append(Finding("error", "E1", f"unknown topology '{topo}'; expected one of {sorted(TOPOLOGIES)}"))

    if not plan.workers:
        out.append(Finding("warning", "W3", "plan has no workers; the parent should just do the work"))
        return out

    seen = set()
    for w in plan.workers:
        wid = str(w.get("id", "")) or "<unnamed>"
        if wid in seen:
            out.append(Finding("error", "E2", f"duplicate worker id '{wid}'", wid))
        seen.add(wid)

        if not w.get("contract"):
            out.append(Finding("error", "E3", "no result contract; the parent cannot integrate this worker", wid))

        policy = w.get("failure_handling")
        if policy is None:
            out.append(Finding("error", "E4", "no failure_handling (retry|block|fail|partial)", wid))
        elif str(policy) not in FAILURE_POLICIES:
            out.append(Finding("error", "E4", f"invalid failure_handling '{policy}'", wid))

        writes = w.get("writes") or []
        if isinstance(writes, str):
            writes = [writes]
        if writes and not w.get("write_roots") and not any(str(t) in WRITE_TOOLS for t in (w.get("tools") or [])):
            out.append(Finding("error", "E9", "declares writes but has no write tool or write_roots", wid))

        if plan.parent_budget and _as_int(w.get("budget_tokens", 0)) > plan.parent_budget // 2:
            out.append(Finding("warning", "W4", "worker budget exceeds half the parent budget", wid))

        if topo in INDEPENDENT_TOPOLOGIES and (w.get("depends_on") or []):
            out.append(Finding("error", "E7", f"{topo} workers must be independent; this one has depends_on", wid))

    # Parallel writer collisions (only meaningful for concurrent topologies).
    if topo in {"fan-out", "ensemble", "supervisor"}:
        writers = []
        for idx, w in enumerate(plan.workers):
            writes = w.get("writes") or []
            if isinstance(writes, str):
                writes = [writes]
            for p in writes:
                writers.append((idx, str(w.get("id", "?")), p))
        for i in range(len(writers)):
            for j in range(i + 1, len(writers)):
                (ia, wa, pa), (ib, wb, pb) = writers[i], writers[j]
                if ia != ib and paths_overlap(pa, pb):
                    out.append(Finding(
                        "error", "E5",
                        f"workers '{wa}' and '{wb}' may write overlapping paths ('{pa}' vs '{pb}'); serialize or partition",
                        wa,
                    ))

    cyc = find_cycle(plan.workers)
    if cyc:
        out.append(Finding("error", "E6", "dependency cycle: " + " -> ".join(cyc)))

    if topo == "fan-out" and len(plan.workers) > plan.max_width:
        out.append(Finding(
            "warning", "W1",
            f"fan-out width {len(plan.workers)} exceeds max_width {plan.max_width}; batch units",
        ))

    if plan.depth > 2:
        out.append(Finding("warning", "W2", f"spawn depth {plan.depth} > 2; recursive trees are hard to bound"))

    total = sum(_as_int(w.get("budget_tokens", 0)) for w in plan.workers)
    overhead = int(plan.parent_budget * DEFAULT_OVERHEAD_FRACTION)
    if plan.parent_budget and total + overhead > plan.parent_budget:
        out.append(Finding(
            "error", "E8",
            f"worker budgets {total:,} + orchestration overhead {overhead:,} exceed parent budget {plan.parent_budget:,}",
        ))

    return out


def estimate(plan: Plan, price_in: float, price_out: float, brief_tokens: int = DEFAULT_BRIEF_TOKENS) -> Dict[str, Any]:
    rows = []
    tot_in = tot_out = 0.0
    tot_cost = 0.0
    for w in plan.workers:
        budget = _as_int(w.get("budget_tokens", 0))
        in_tok = budget * DEFAULT_INPUT_SHARE + plan.shared_prefix_tokens + brief_tokens
        out_tok = budget * (1 - DEFAULT_INPUT_SHARE)
        cost = (in_tok / 1_000_000) * price_in + (out_tok / 1_000_000) * price_out
        rows.append({
            "id": str(w.get("id", "?")),
            "input_tokens": int(round(in_tok)),
            "output_tokens": int(round(out_tok)),
            "cost_usd": round(cost, 6),
        })
        tot_in += in_tok
        tot_out += out_tok
        tot_cost += cost
    overhead_tokens = int(plan.parent_budget * DEFAULT_OVERHEAD_FRACTION)
    overhead_cost = (overhead_tokens / 1_000_000) * price_in
    return {
        "workers": rows,
        "total_input_tokens": int(round(tot_in)) + overhead_tokens,
        "total_output_tokens": int(round(tot_out)),
        "orchestration_overhead_tokens": overhead_tokens,
        "total_cost_usd": round(tot_cost + overhead_cost, 6),
        "assumptions": {
            "input_share": DEFAULT_INPUT_SHARE,
            "brief_tokens_per_worker": brief_tokens,
            "shared_prefix_tokens": plan.shared_prefix_tokens,
            "price_in_per_mtok": price_in,
            "price_out_per_mtok": price_out,
        },
    }


def render(plan: Plan, findings: List[Finding], cost: Dict[str, Any]) -> str:
    lines = [f"orchestration audit v{VERSION}", f"topology: {plan.topology}   workers: {len(plan.workers)}"]
    if plan.objective:
        lines.append(f"objective: {plan.objective}")
    lines.append("")
    if findings:
        for f in findings:
            loc = f" [{f.worker}]" if f.worker else ""
            lines.append(f"  {f.level.upper():7} {f.code}{loc}  {f.message}")
    else:
        lines.append("  OK  no findings")
    lines.append("")
    lines.append("cost estimate (USD):")
    for r in cost["workers"]:
        lines.append(f"  {r['id']:<24} in {r['input_tokens']:>9,}  out {r['output_tokens']:>8,}  ${r['cost_usd']:.4f}")
    lines.append(f"  {'TOTAL':<24} in {cost['total_input_tokens']:>9,}  out {cost['total_output_tokens']:>8,}  ${cost['total_cost_usd']:.4f}")
    errors = sum(1 for f in findings if f.level == "error")
    warnings = len(findings) - errors
    lines.append("")
    lines.append(f"{errors} error(s), {warnings} warning(s)")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# self-test
# --------------------------------------------------------------------------- #

CLEAN_PLAN = {
    "objective": "review PR 412",
    "topology": "fan-out",
    "parent": {"budget_tokens": 200000},
    "shared_prefix_tokens": 2500,
    "max_width": 10,
    "workers": [
        {"id": "rev-auth", "tools": ["read_file", "git_diff"], "contract": "ReviewResult",
         "failure_handling": "retry", "budget_tokens": 20000},
        {"id": "rev-api", "tools": ["read_file", "git_diff"], "contract": "ReviewResult",
         "failure_handling": "retry", "budget_tokens": 20000},
    ],
}

BAD_PLAN = {
    "objective": "ship it",
    "topology": "fan-out",
    "parent": {"budget_tokens": 10000},
    "max_width": 2,
    "depth": 3,
    "workers": [
        {"id": "w1", "tools": ["read_file", "write_file"], "writes": ["src/auth/session.py"],
         "failure_handling": "retry", "budget_tokens": 20000},
        {"id": "w1", "tools": ["write_file"], "writes": ["src/auth/session.py"],
         "contract": "X", "failure_handling": "maybe", "budget_tokens": 20000,
         "depends_on": ["w2"]},
        {"id": "w2", "contract": "X", "failure_handling": "fail", "budget_tokens": 1000,
         "depends_on": ["w1"]},
        {"id": "w3", "contract": "X", "failure_handling": "fail", "budget_tokens": 1000},
        {"id": "w4", "tools": ["read_file"], "writes": ["docs/"], "contract": "X",
         "failure_handling": "fail", "budget_tokens": 1000},
    ],
}


def _self_test() -> int:
    failures = []

    clean = Plan(
        topology=CLEAN_PLAN["topology"], parent_budget=200000, shared_prefix_tokens=2500,
        max_width=10, workers=CLEAN_PLAN["workers"],
    )
    cf = audit(clean)
    if cf:
        failures.append(f"clean plan produced findings: {[f.code for f in cf]}")
    cost = estimate(clean, DEFAULT_PRICE_IN, DEFAULT_PRICE_OUT)
    if cost["total_cost_usd"] <= 0:
        failures.append("cost estimate must be positive")

    bad = Plan(
        topology=BAD_PLAN["topology"], parent_budget=10000, max_width=2, depth=3,
        workers=BAD_PLAN["workers"],
    )
    codes = {f.code for f in audit(bad)}
    for expected in ("E2", "E3", "E4", "E5", "E6", "E7", "E8", "E9", "W1", "W2"):
        if expected not in codes:
            failures.append(f"bad plan missing expected finding {expected} (got {sorted(codes)})")

    # overlap helper
    if not paths_overlap("src/auth/", "src/auth/session.py"):
        failures.append("paths_overlap missed ancestor relation")
    if paths_overlap("src/auth/", "src/api/"):
        failures.append("paths_overlap false positive")

    # round-trip through a temp file
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "plan.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(CLEAN_PLAN, fh)
        loaded = load_plan(p)
        if loaded.parent_budget != 200000 or len(loaded.workers) != 2:
            failures.append("load_plan did not round-trip")

    if failures:
        print("SELF-TEST FAILED")
        for f in failures:
            print("  -", f)
        return 1
    print("self-test: all checks passed")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Audit a subagent orchestration plan.")
    ap.add_argument("plan", nargs="?", help="path to plan JSON")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of text")
    ap.add_argument("--price-in", type=float, default=DEFAULT_PRICE_IN, help="USD per 1M input tokens")
    ap.add_argument("--price-out", type=float, default=DEFAULT_PRICE_OUT, help="USD per 1M output tokens")
    ap.add_argument("--brief-tokens", type=int, default=DEFAULT_BRIEF_TOKENS)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--version", action="version", version=VERSION)
    args = ap.parse_args(argv)

    if args.self_test:
        return _self_test()
    if not args.plan:
        ap.print_help(sys.stderr)
        return 2

    try:
        plan = load_plan(args.plan)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    findings = audit(plan)
    cost = estimate(plan, args.price_in, args.price_out, args.brief_tokens)

    if args.json:
        print(json.dumps({
            "version": VERSION,
            "topology": plan.topology,
            "findings": [f.as_dict() for f in findings],
            "cost": cost,
        }, indent=2))
    else:
        print(render(plan, findings, cost))

    return 1 if any(f.level == "error" for f in findings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
