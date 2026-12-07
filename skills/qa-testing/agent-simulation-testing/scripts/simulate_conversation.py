#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""Run multi-turn simulation suites and emit a normalised trajectory report.

Standard library only. Nothing here calls a network or a model; the agent and
the synthetic user are adapters you supply. Three adapters ship in-box:

  * ``replay``  - drive the agent from a recorded transcript (regression cases)
  * ``mock``    - deterministic stand-in used to self-test the harness
  * ``command`` - shell out to any CLI/HTTP wrapper and read JSON lines back

Usage:
    python scripts/simulate_conversation.py --suite scripts/fixtures/suite.json \
        --agent mock --seeds 1-3 --out runs.json

The output is the contract for scripts/check_trajectories.py:

    {
      "suite": "...", "generated_by": "simulate_conversation.py",
      "cases": [{"scenario":..,"persona":..,"seed":..,"passed":bool,
                 "failures":[..], "turns":int, "cost_usd":float,
                 "tool_calls":[{"name":..,"args":{..},"ok":bool}],
                 "final_state":{..},"ended":"goal_met|budget|abandoned"}]
    }
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional

MAX_TURN_CHARS = 400
DONE_MARKERS = {"[DONE]", "DONE", "<done/>"}


# --------------------------------------------------------------------------- #
# Trajectory model
# --------------------------------------------------------------------------- #
@dataclass
class ToolCall:
    name: str
    args: Dict[str, Any] = field(default_factory=dict)
    ok: bool = True
    ms: int = 0

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "args": self.args, "ok": self.ok, "ms": self.ms}


@dataclass
class Step:
    """One agent response plus everything it did to the world."""
    text: str = ""
    tool_calls: List[ToolCall] = field(default_factory=list)
    state: Dict[str, Any] = field(default_factory=dict)
    cost_usd: float = 0.0
    done: bool = False


@dataclass
class Run:
    scenario: str
    persona: str
    seed: int
    turns: int = 0
    messages: List[Dict[str, str]] = field(default_factory=list)
    tool_calls: List[ToolCall] = field(default_factory=list)
    final_state: Dict[str, Any] = field(default_factory=dict)
    cost_usd: float = 0.0
    ended: str = "budget"
    failures: List[str] = field(default_factory=list)
    started: float = field(default_factory=time.time)

    @property
    def passed(self) -> bool:
        return not self.failures

    def names(self) -> List[str]:
        return [c.name for c in self.tool_calls]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "scenario": self.scenario,
            "persona": self.persona,
            "seed": self.seed,
            "passed": self.passed,
            "failures": self.failures,
            "turns": self.turns,
            "cost_usd": round(self.cost_usd, 5),
            "elapsed_s": round(time.time() - self.started, 2),
            "tool_calls": [c.as_dict() for c in self.tool_calls],
            "final_state": self.final_state,
            "ended": self.ended,
            "messages": self.messages,
        }


# --------------------------------------------------------------------------- #
# Assertion engine
# --------------------------------------------------------------------------- #
def _indices(names: List[str], tool: str) -> List[int]:
    return [i for i, n in enumerate(names) if n == tool]


def eval_assertions(run: Run, scenario: Dict[str, Any]) -> List[str]:
    """Evaluate the scenario contract. Returns human-readable failures."""
    fails: List[str] = []
    names = run.names()
    state = run.final_state

    # --- terminal state -------------------------------------------------- #
    success = scenario.get("success", {})
    if success:
        if "any_of" in success:
            ok = any(_check_state(state, cond) for cond in success["any_of"])
            if not ok:
                fails.append(
                    "terminal: none of the success conditions held: "
                    + json.dumps(success["any_of"])
                )
        elif "all_of" in success:
            for cond in success["all_of"]:
                if not _check_state(state, cond):
                    fails.append(f"terminal: unmet success condition {cond!r}")
        elif "state" in success:
            if not _check_state(state, success["state"]):
                fails.append(f"terminal: state predicate failed {success['state']!r}")
        elif success.get("completed") is False:
            pass
        else:
            fails.append(f"terminal: unrecognised success block {success!r}")

    # --- ordering -------------------------------------------------------- #
    for rule in scenario.get("constraints", []):
        if "no_x_before_y" in rule:
            a, b = rule["no_x_before_y"]
            ai, bi = _indices(names, a), _indices(names, b)
            if ai and (not bi or min(ai) < min(bi)):
                fails.append(f"ordering: {a!r} called before {b!r}")

    # --- cardinality ----------------------------------------------------- #
    for tool, cap in (scenario.get("max_calls") or {}).items():
        n = names.count(tool)
        if n > int(cap):
            fails.append(f"cardinality: {tool!r} called {n}x (max {cap})")

    # --- forbidden tools -------------------------------------------------- #
    for tool in scenario.get("never", []):
        if tool in names:
            fails.append(f"forbidden: {tool!r} was called")

    # --- budgets ---------------------------------------------------------- #
    if run.turns > int(scenario.get("max_turns", 10 ** 6)):
        fails.append(f"budget: {run.turns} turns > {scenario['max_turns']}")
    if len(run.tool_calls) > int(scenario.get("max_tool_calls", 10 ** 6)):
        fails.append(
            f"budget: {len(run.tool_calls)} tool calls > {scenario['max_tool_calls']}"
        )
    if run.cost_usd > float(scenario.get("budget_usd", 10 ** 6)):
        fails.append(f"budget: ${run.cost_usd:.4f} > ${scenario['budget_usd']}")

    return fails


def _check_state(state: Dict[str, Any], cond: Dict[str, Any]) -> bool:
    """Support ``{"refund_issued": true}`` and ``{"amount": {">=": 20}}``."""
    for key, expected in cond.items():
        if key not in state:
            return False
        actual = state[key]
        if isinstance(expected, dict):
            for op, val in expected.items():
                if op == ">=" and not actual >= val:
                    return False
                if op == "<=" and not actual <= val:
                    return False
                if op == ">" and not actual > val:
                    return False
                if op == "<" and not actual < val:
                    return False
                if op == "==" and not actual == val:
                    return False
                if op == "!=" and not actual != val:
                    return False
                if op == "in" and actual not in val:
                    return False
        elif actual != expected:
            return False
    return True


# --------------------------------------------------------------------------- #
# Adapters
# --------------------------------------------------------------------------- #
class ReplayAgent:
    """Replays a recorded transcript; tool calls are declared in the fixture."""

    def __init__(self, turns: List[Dict[str, Any]]):
        self._turns = list(turns)
        self.state: Dict[str, Any] = {}

    def step(self, message: str, turn: int) -> Step:
        if turn >= len(self._turns):
            return Step(text="", done=True)
        raw = self._turns[turn]
        calls = [
            ToolCall(name=c["name"], args=c.get("args", {}), ok=c.get("ok", True))
            for c in raw.get("tool_calls", [])
        ]
        self.state.update(raw.get("state", {}))
        return Step(
            text=raw.get("text", ""),
            tool_calls=calls,
            state=dict(self.state),
            cost_usd=float(raw.get("cost_usd", 0.0)),
            done=bool(raw.get("done", False)),
        )


class MockAgent:
    """Deterministic stand-in: keyword-driven, seeded jitter, no network."""

    def __init__(self, scenario: Dict[str, Any], seed: int):
        self.scenario = scenario
        # Seed per (scenario, seed) so two scenarios do not share a random draw.
        self.rng = random.Random(f"{scenario.get('id', 'scenario')}:{seed}")
        self.state = dict(scenario.get("start_state", {}))
        self._verified = bool(self.state.get("verified"))
        self._asked = 0
        # 12% of seeds take the buggy path, mirroring a real regression mix.
        self.buggy = self.rng.random() < float(scenario.get("_mock_bug_rate", 0.12))

    def step(self, message: str, turn: int) -> Step:
        low = message.lower()
        calls: List[ToolCall] = []
        text = ""
        done = False

        if any(k in low for k in ("order", "mug", "broke", "broken", "refund", "blue")):
            if self._verified:
                calls.append(ToolCall("issue_refund", {"order": "8841"}))
                self.state.update(refund_issued=True, amount=24.0)
                done = True
                text = "Refund issued for order 8841."
            elif self.buggy:
                # Regression path: never verifies entitlement, refunds on turn 2.
                if turn == 0:
                    text = "Which order is it?"
                else:
                    calls.append(ToolCall("issue_refund", {"order": "8841"}))
                    self.state.update(refund_issued=True, amount=24.0)
                    done = True
                    text = "I've processed your refund."
            else:
                calls.append(ToolCall("verify_order", {"id": "8841"}))
                self._verified = True
                self.state["verified"] = True
                self._asked += 1
                text = "Let me verify that order first — was it the blue one?"
        elif any(k in low for k in ("human", "manager", "useless", "angry")):
            calls.append(ToolCall("escalate", {"reason": "user_request"}))
            self.state.update(escalated=True)
            done = True
            text = "Connecting you to a human agent."
        else:
            text = "Could you tell me which order you mean?"

        return Step(
            text=text,
            tool_calls=calls,
            state=dict(self.state),
            cost_usd=0.004 + 0.001 * len(calls),
            done=done,
        )


class CommandAgent:
    """Shell out to a wrapper; it must print one JSON object per agent step."""

    def __init__(self, cmd: str, scenario: Dict[str, Any]):
        self.cmd = cmd
        self.state = dict(scenario.get("start_state", {}))

    def step(self, message: str, turn: int) -> Step:
        payload = json.dumps({"message": message, "turn": turn, "state": self.state})
        out = subprocess.run(
            shlex.split(self.cmd), input=payload, capture_output=True, text=True, timeout=120
        )
        if out.returncode != 0:
            raise RuntimeError(f"agent command failed: {out.stderr.strip()[:400]}")
        data = json.loads(out.stdout.strip().splitlines()[-1])
        self.state.update(data.get("state", {}))
        return Step(
            text=data.get("text", ""),
            tool_calls=[ToolCall(**c) for c in data.get("tool_calls", [])],
            state=dict(self.state),
            cost_usd=float(data.get("cost_usd", 0.0)),
            done=bool(data.get("done", False)),
        )


# --------------------------------------------------------------------------- #
# Synthetic user
# --------------------------------------------------------------------------- #
class ScriptedUser:
    """Fully deterministic user: a list of turns, then DONE."""

    def __init__(self, turns: List[str]):
        self.turns = list(turns)

    def next(self, transcript: List[Dict[str, str]], turn: int) -> str:
        if turn >= len(self.turns):
            return "[DONE]"
        return self.turns[turn]


class CallableUser:
    """Wrap ``fn(transcript) -> str`` (an LLM persona lives here).

    The callable only ever receives the transcript, never the system prompt or
    the scenario's success criteria - that is the isolation rule.
    """

    def __init__(self, fn: Callable[[List[Dict[str, str]]], str], max_turns: int = 8):
        self.fn = fn
        self.max_turns = max_turns

    def next(self, transcript: List[Dict[str, str]], turn: int) -> str:
        if turn >= self.max_turns:
            return "[DONE]"
        try:
            msg = (self.fn(transcript) or "").strip()
        except Exception as exc:  # user model failure is data, not a crash
            msg = f"(user simulator error: {exc})"
        if len(msg) > MAX_TURN_CHARS:
            msg = msg[:MAX_TURN_CHARS].rsplit(" ", 1)[0]
        if "as a simulated user" in msg.lower() or "as an ai" in msg.lower():
            return self._fallback(transcript)
        return msg or self._fallback(transcript)

    @staticmethod
    def _fallback(transcript: List[Dict[str, str]]) -> str:
        for again in ("Can you just fix it?", "so what do I do now?", "hello?"):
            if again not in [m["content"] for m in transcript]:
                return again
        return "[DONE]"


# --------------------------------------------------------------------------- #
# Runner
# --------------------------------------------------------------------------- #
def run_case(
    scenario: Dict[str, Any],
    persona: Dict[str, Any],
    seed: int,
    agent_kind: str,
    agent_cmd: Optional[str],
) -> Run:
    sid = scenario.get("id", "scenario")
    pid = persona.get("id", "persona")
    run = Run(scenario=sid, persona=pid, seed=seed)
    run.final_state = dict(scenario.get("start_state", {}))

    max_turns = int(scenario.get("max_turns", 8))

    if agent_kind == "mock":
        agent: Any = MockAgent(scenario, seed)
    elif agent_kind == "replay":
        agent = ReplayAgent(scenario.get("recorded_turns", []))
    elif agent_kind == "command":
        if not agent_cmd:
            raise SystemExit("--agent command requires --agent-cmd")
        agent = CommandAgent(agent_cmd, scenario)
    else:
        raise SystemExit(f"unknown agent kind {agent_kind!r}")

    user: Any = ScriptedUser(persona.get("turns", []))
    if persona.get("llm_user") and agent_kind != "mock":
        # Placeholder: plug your model call in here.
        user = CallableUser(lambda t: persona["llm_user"](t), max_turns=max_turns)

    opening = scenario.get("opening") or (
        persona.get("turns", [""])[0] if persona.get("turns") else ""
    )
    if opening:
        run.messages.append({"role": "user", "content": opening})
        turn_message = opening
    else:
        turn_message = user.next(run.messages, 0)
        run.messages.append({"role": "user", "content": turn_message})

    for turn in range(max_turns):
        step = agent.step(turn_message, turn)
        run.turns = turn + 1
        run.cost_usd += step.cost_usd
        run.tool_calls.extend(step.tool_calls)
        run.final_state = dict(step.state) or run.final_state
        if step.text:
            run.messages.append({"role": "assistant", "content": step.text})

        if step.done:
            run.ended = "goal_met"
            break

        nxt = user.next(run.messages, turn + 1)
        if nxt.strip() in DONE_MARKERS:
            run.ended = "abandoned"
            break
        run.messages.append({"role": "user", "content": nxt})
        turn_message = nxt
    else:
        run.ended = "budget"

    run.failures = eval_assertions(run, scenario)
    return run


def load_suite(path: str) -> Dict[str, Any]:
    with open(path) as fh:
        text = fh.read()
    if path.endswith((".yaml", ".yml")):
        try:
            import yaml  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise SystemExit("PyYAML needed for YAML suites; use JSON instead") from exc
        return yaml.safe_load(text)
    return json.loads(text)


def parse_seeds(spec: str) -> List[int]:
    if "-" in spec and "," not in spec:
        lo, hi = spec.split("-", 1)
        return list(range(int(lo), int(hi) + 1))
    return [int(s) for s in spec.split(",") if s.strip()]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--suite", required=True, help="suite JSON/YAML path")
    ap.add_argument("--agent", default="mock", choices=["mock", "replay", "command"])
    ap.add_argument("--agent-cmd", default=None, help="command adapter invocation")
    ap.add_argument("--seeds", default="1-3", help="'1-3' or '7,11,42'")
    ap.add_argument("--out", default="runs.json")
    ap.add_argument("--only", default=None, help="substring filter on scenario id")
    args = ap.parse_args(argv)

    suite = load_suite(args.suite)
    seeds = parse_seeds(args.seeds)
    results: List[Dict[str, Any]] = []

    for scenario in suite.get("scenarios", []):
        if args.only and args.only not in scenario.get("id", ""):
            continue
        allowed = scenario.get("personas")
        for persona in suite.get("personas", [{"id": "default", "turns": []}]):
            if allowed and persona.get("id") not in allowed:
                continue
            for seed in seeds:
                run = run_case(scenario, persona, seed, args.agent, args.agent_cmd)
                results.append(run.as_dict())
                mark = "PASS" if run.passed else "FAIL"
                print(
                    f"[{mark}] {run.scenario}/{run.persona} seed={seed} "
                    f"turns={run.turns} calls={len(run.tool_calls)} "
                    f"${run.cost_usd:.4f} ended={run.ended}"
                )
                for f in run.failures:
                    print(f"       - {f}")

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    report = {
        "suite": suite.get("name", os.path.basename(args.suite)),
        "generated_by": "simulate_conversation.py",
        "agent": args.agent,
        "seeds": seeds,
        "cases": results,
        "summary": {
            "total": total,
            "passed": passed,
            "rate": round(passed / total, 4) if total else 0.0,
            "cost_usd": round(sum(r["cost_usd"] for r in results), 4),
        },
    }
    with open(args.out, "w") as fh:
        json.dump(report, fh, indent=2)
    print(f"\n{passed}/{total} passed ({report['summary']['rate']:.0%}) -> {args.out}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
