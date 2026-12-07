#!/usr/bin/env python3
"""x402 spend guard + idempotency + reconciliation helper for agentic payments.

Stdlib only, no network. Three subcommands:

  check      Evaluate a proposed x402 PaymentRequirements object against a
             spend policy and running state. Returns allow / deny / approve,
             with every failed rule listed. Reserves budget on allow.

  key        Derive a deterministic idempotency key for a logical payment
             intent, stable across retries (do NOT include nonce/timestamp).

  reconcile  Read an append-only ledger (JSONL of intent/authorization/
             settlement/fulfillment events) and report the three-way match
             with a categorized exception queue.

Amounts in x402 are ATOMIC units. USDC has 6 decimals, so "500000" = $0.50.
All policy money is USD decimal strings; conversion is explicit and exact.

Usage:
    python3 x402_spend_guard.py check --policy policy.json --request req.json \
        --state state.json [--json]
    python3 x402_spend_guard.py key --fields key_fields.json [--json]
    python3 x402_spend_guard.py reconcile --ledger ledger.jsonl [--json]
    python3 x402_spend_guard.py --self-test
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from decimal import Decimal, InvalidOperation
from pathlib import Path

USDC_DECIMALS = 6


# --------------------------------------------------------------------------- #
# money helpers
# --------------------------------------------------------------------------- #
def atomic_to_usd(amount: str, decimals: int = USDC_DECIMALS) -> Decimal:
    """Convert an atomic token amount string to a USD Decimal exactly."""
    try:
        raw = Decimal(str(amount))
    except InvalidOperation as exc:  # noqa: TRY003
        raise ValueError(f"amount is not numeric: {amount!r}") from exc
    if raw < 0:
        raise ValueError(f"amount must be non-negative: {amount!r}")
    return raw / (Decimal(10) ** decimals)


def usd(value) -> Decimal:
    return Decimal(str(value))


# --------------------------------------------------------------------------- #
# check
# --------------------------------------------------------------------------- #
def _decide_check(policy: dict, req: dict, state: dict) -> dict:
    """Return a decision dict. Pure function; no I/O."""
    failures: list[str] = []
    checks: list[dict] = []

    def record(rule: str, ok: bool, detail: str) -> None:
        checks.append({"rule": rule, "ok": ok, "detail": detail})
        if not ok:
            failures.append(f"{rule}: {detail}")

    # --- shape / asset / network / merchant ---
    scheme = req.get("scheme")
    record("scheme", scheme == "exact", f"scheme={scheme!r} (expected 'exact')")

    network = req.get("network", "")
    net_allow = policy.get("network_allowlist", [])
    record("network", network in net_allow,
           f"network={network!r} {'in' if network in net_allow else 'NOT in'} allowlist")

    asset = req.get("asset", "")
    asset_allow = [a.lower() for a in policy.get("asset_allowlist", [])]
    asset_ok = asset.lower() in asset_allow
    record("asset", asset_ok,
           f"asset={asset!r} {'in' if asset_ok else 'NOT in'} allowlist")

    pay_to = req.get("payTo", "")
    merchant_allow = [m.lower() for m in policy.get("merchant_allowlist", [])]
    merchant_ok = pay_to.lower() in merchant_allow
    record("merchant", merchant_ok,
           f"payTo={pay_to!r} {'in' if merchant_ok else 'NOT in'} merchant allowlist")

    # --- amount decode ---
    decimals = int(req.get("decimals", USDC_DECIMALS))
    try:
        amount_usd = atomic_to_usd(req.get("amount", "0"), decimals)
        record("amount_decode", True, f"{req.get('amount')} atomic = ${amount_usd}")
    except ValueError as exc:
        record("amount_decode", False, str(exc))
        amount_usd = Decimal(0)

    # --- timeout ---
    timeout = int(req.get("maxTimeoutSeconds", 0))
    ceiling = int(policy.get("max_timeout_seconds", 300))
    record("timeout", 0 < timeout <= ceiling,
           f"maxTimeoutSeconds={timeout} (0 < t <= {ceiling})")

    # --- per-transaction cap ---
    tx_cap = usd(policy.get("per_tx_cap", "0"))
    record("per_tx_cap", amount_usd <= tx_cap,
           f"${amount_usd} <= cap ${tx_cap}")

    # --- approval threshold ---
    approve_at = usd(policy.get("approval_threshold", "0"))
    needs_approval = amount_usd > approve_at
    if needs_approval:
        record("approval", False,
               f"${amount_usd} > auto-approve ${approve_at}: human approval required")
    else:
        record("approval", True, f"${amount_usd} <= auto-approve ${approve_at}")

    # --- velocity ---
    vel_cap = int(policy.get("velocity_per_hour", 0))
    seen = int(state.get("payments_last_hour", 0))
    record("velocity", seen < vel_cap, f"{seen} payments last hour < {vel_cap}")

    # --- run / window budgets WITH reservation (TOCTOU-safe) ---
    run_budget = usd(policy.get("run_budget", "0"))
    run_committed = usd(state.get("run_spent", "0")) + usd(state.get("run_reserved", "0"))
    run_ok = run_committed + amount_usd <= run_budget
    record("run_budget", run_ok,
           f"${run_committed} committed + ${amount_usd} <= ${run_budget}")

    window = policy.get("window_budget", {})
    day_budget = usd(window.get("daily", "0"))
    day_committed = usd(state.get("day_spent", "0")) + usd(state.get("day_reserved", "0"))
    day_ok = day_committed + amount_usd <= day_budget
    record("window_budget", day_ok,
           f"${day_committed} committed + ${amount_usd} <= daily ${day_budget}")

    # --- decision ---
    if failures:
        hard_fail = [f for f in failures if not f.startswith("approval:")]
        decision = "deny" if hard_fail else "approve"
        reason = "; ".join(failures)
    else:
        decision = "allow"
        reason = "all guardrails passed"

    return {
        "decision": decision,
        "reason": reason,
        "amount_usd": str(amount_usd),
        "checks": checks,
        "failed": failures,
        "reservation": (str(amount_usd) if decision == "allow" else "0"),
    }


def cmd_check(args) -> int:
    policy = json.loads(Path(args.policy).read_text())
    req = json.loads(Path(args.request).read_text())
    state = json.loads(Path(args.state).read_text()) if args.state else {}
    result = _decide_check(policy, req, state)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"decision: {result['decision'].upper()}  (${result['amount_usd']})")
        for c in result["checks"]:
            print(f"  [{'ok' if c['ok'] else 'XX'}] {c['rule']}: {c['detail']}")
    return 0 if result["decision"] in ("allow", "approve") else 1


# --------------------------------------------------------------------------- #
# idempotency key
# --------------------------------------------------------------------------- #
def derive_key(fields: dict) -> str:
    """Deterministic key over the *intent*, not the transport.

    Deliberately EXCLUDES nonce and any timestamp: including them would make
    every retry a new key and defeat idempotency.
    """
    volatile = {"nonce", "timestamp", "ts", "validAfter", "validBefore",
                "maxTimeoutSeconds", "created_at"}
    intent = {k: v for k, v in fields.items() if k not in volatile}
    ordered = {k: intent[k] for k in sorted(intent)}
    blob = json.dumps(ordered, separators=(",", ":"), sort_keys=True)
    return "idem_" + hashlib.sha256(blob.encode()).hexdigest()


def cmd_key(args) -> int:
    fields = json.loads(Path(args.fields).read_text())
    key = derive_key(fields)
    print(json.dumps({"idempotency_key": key, "fields": fields}, indent=2))
    return 0


# --------------------------------------------------------------------------- #
# reconcile
# --------------------------------------------------------------------------- #
def _load_events(path: str) -> list[dict]:
    events = []
    with open(path) as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"ledger line {lineno} is not JSON: {exc}") from exc
    return events


def reconcile(events: list[dict]) -> dict:
    """Group by intent_id and three-way match: settled ↔ fulfilled ↔ amount."""
    by_intent: dict[str, dict] = {}
    for ev in events:
        iid = ev.get("intent_id")
        if not iid:
            continue
        node = by_intent.setdefault(iid, {
            "intent": False, "authorized": False, "settlements": [],
            "fulfillments": 0, "expected_usd": None,
        })
        kind = ev.get("event")
        if kind == "intent":
            node["intent"] = True
            if ev.get("amount_usd") is not None:
                node["expected_usd"] = usd(ev["amount_usd"])
        elif kind == "authorization":
            node["authorized"] = True
        elif kind == "settlement":
            node["settlements"].append(usd(ev.get("amount_usd", "0")))
        elif kind == "fulfillment":
            node["fulfillments"] += 1

    exceptions: list[dict] = []
    ok = 0
    for iid, n in sorted(by_intent.items()):
        settled_total = sum(n["settlements"], Decimal(0))
        n_settle = len(n["settlements"])
        reasons = []
        if n_settle == 0 and n["fulfillments"] > 0:
            reasons.append("delivered_not_paid")
        if n_settle > 1:
            reasons.append("duplicate")
        if n_settle >= 1 and n["fulfillments"] == 0:
            reasons.append("paid_not_delivered")
        if n["expected_usd"] is not None and n_settle >= 1:
            if settled_total != n["expected_usd"]:
                reasons.append("amount_mismatch")
        if not n["authorized"] and n_settle >= 1:
            reasons.append("unmatched_tx")
        if reasons:
            exceptions.append({
                "intent_id": iid,
                "reasons": reasons,
                "settled_usd": str(settled_total),
                "expected_usd": (str(n["expected_usd"])
                                 if n["expected_usd"] is not None else None),
                "fulfillments": n["fulfillments"],
            })
        else:
            ok += 1

    return {
        "intents": len(by_intent),
        "matched": ok,
        "exception_count": len(exceptions),
        "exceptions": exceptions,
    }


def cmd_reconcile(args) -> int:
    events = _load_events(args.ledger)
    result = reconcile(events)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"intents={result['intents']} matched={result['matched']} "
              f"exceptions={result['exception_count']}")
        for ex in result["exceptions"]:
            print(f"  {ex['intent_id']}: {','.join(ex['reasons'])} "
                  f"(settled ${ex['settled_usd']} expected ${ex['expected_usd']})")
    return 0


# --------------------------------------------------------------------------- #
# self-test
# --------------------------------------------------------------------------- #
def _self_test() -> int:
    failures = 0

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal failures
        if cond:
            print(f"  PASS  {name}")
        else:
            failures += 1
            print(f"  FAIL  {name} {detail}")

    # 1. atomic conversion
    check("usdc atomic 500000 == 0.5", atomic_to_usd("500000") == Decimal("0.5"))
    check("usdc atomic 8000 == 0.008", atomic_to_usd("8000") == Decimal("0.008"))

    base_req = {
        "scheme": "exact", "network": "eip155:8453", "amount": "500000",
        "asset": "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913",
        "payTo": "0x3c5c0000000000000000000000000000000d5fa",
        "resource": "https://gpu.example/credits/1000",
        "maxTimeoutSeconds": 120,
    }
    policy = {
        "per_tx_cap": "0.50", "run_budget": "5.00",
        "window_budget": {"daily": "20.00"},
        "merchant_allowlist": ["0x3c5c0000000000000000000000000000000d5fa"],
        "asset_allowlist": ["0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"],
        "network_allowlist": ["eip155:8453"],
        "approval_threshold": "25.00", "max_timeout_seconds": 120,
        "velocity_per_hour": 30,
    }

    # 2. happy path at exactly the cap
    r = _decide_check(policy, base_req,
                      {"run_spent": "0", "run_reserved": "0",
                       "day_spent": "0", "payments_last_hour": 0})
    check("exact-cap payment allowed", r["decision"] == "allow", str(r["failed"]))
    check("reservation equals amount", r["reservation"] == "0.5", r["reservation"])

    # 3. over per-tx cap
    over = dict(base_req, amount="500001")
    r = _decide_check(policy, over, {})
    check("over cap denied", r["decision"] == "deny")
    check("over cap reason names per_tx_cap",
          any("per_tx_cap" in f for f in r["failed"]))

    # 4. merchant not allowlisted -> deny
    bad_merchant = dict(base_req, payTo="0xdeadbeef00000000000000000000000000000000")
    r = _decide_check(policy, bad_merchant, {})
    check("unknown merchant denied", r["decision"] == "deny")
    check("unknown merchant reason names merchant",
          any("merchant" in f for f in r["failed"]))

    # 5. budget exhaustion including reservations
    r = _decide_check(policy, base_req, {"run_spent": "4.60", "run_reserved": "0.0"})
    check("run budget exhaustion denied", r["decision"] == "deny")
    check("reservation counted against budget",
          any("run_budget" in f for f in r["failed"]))
    r = _decide_check(policy, base_req, {"run_spent": "4.00", "run_reserved": "0.60"})
    check("reserved budget blocks next payment", r["decision"] == "deny")

    # 6. approval tier
    p_high = dict(policy, per_tx_cap="100.00", approval_threshold="0.25")
    r = _decide_check(p_high, base_req, {})
    check("above auto-approve -> approve", r["decision"] == "approve")

    # 7. timeout ceiling
    r = _decide_check(policy, dict(base_req, maxTimeoutSeconds=999), {})
    check("timeout over ceiling denied",
          any("timeout" in f for f in r["failed"]))

    # 8. idempotency key stability and nonce-independence
    f1 = {"agent_id": "a1", "task_id": "t1", "resource": "r", "amount": "500000"}
    f2 = dict(f1, nonce="0xabc")  # nonce must NOT change the key
    f3 = dict(f1, nonce="0xdef")
    check("key deterministic", derive_key(f1) == derive_key(f1))
    check("nonce does not change key",
          derive_key(f1) == derive_key(f2) == derive_key(f3))
    check("different task changes key",
          derive_key(f1) != derive_key(dict(f1, task_id="t2")))
    check("key is sha256 hex prefixed",
          derive_key(f1).startswith("idem_") and len(derive_key(f1)) == 69)

    # 9. reconciliation
    ledger = [
        {"intent_id": "i1", "event": "intent", "amount_usd": "0.5"},
        {"intent_id": "i1", "event": "authorization"},
        {"intent_id": "i1", "event": "settlement", "amount_usd": "0.5"},
        {"intent_id": "i1", "event": "fulfillment"},
        {"intent_id": "i2", "event": "intent", "amount_usd": "0.5"},
        {"intent_id": "i2", "event": "authorization"},
        {"intent_id": "i2", "event": "settlement", "amount_usd": "0.5"},
        {"intent_id": "i3", "event": "intent", "amount_usd": "0.5"},
        {"intent_id": "i3", "event": "authorization"},
        {"intent_id": "i3", "event": "settlement", "amount_usd": "0.5"},
        {"intent_id": "i3", "event": "settlement", "amount_usd": "0.5"},
        {"intent_id": "i3", "event": "fulfillment"},
        {"intent_id": "i4", "event": "intent", "amount_usd": "0.5"},
        {"intent_id": "i4", "event": "authorization"},
        {"intent_id": "i4", "event": "fulfillment"},
    ]
    rec = reconcile(ledger)
    check("reconcile matched count = 1", rec["matched"] == 1, str(rec["matched"]))
    by_id = {e["intent_id"]: e for e in rec["exceptions"]}
    check("i2 paid_not_delivered", "paid_not_delivered" in by_id["i2"]["reasons"])
    check("i3 duplicate", "duplicate" in by_id["i3"]["reasons"])
    check("i4 delivered_not_paid", "delivered_not_paid" in by_id["i4"]["reasons"])

    # 10. amount mismatch
    mismatch = [
        {"intent_id": "m1", "event": "intent", "amount_usd": "0.5"},
        {"intent_id": "m1", "event": "authorization"},
        {"intent_id": "m1", "event": "settlement", "amount_usd": "0.6"},
        {"intent_id": "m1", "event": "fulfillment"},
    ]
    rec = reconcile(mismatch)
    check("amount_mismatch detected",
          "amount_mismatch" in rec["exceptions"][0]["reasons"])

    # 11. malformed ledger rejected
    bad = ""
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
            fh.write("{not json}\n")
            bad = fh.name
        try:
            _load_events(bad)
            check("malformed ledger raises", False)
        except ValueError:
            check("malformed ledger raises", True)
    finally:
        if bad:
            Path(bad).unlink(missing_ok=True)
    return failures


def cmd_self_test() -> int:
    print("self-test: x402_spend_guard")
    failures = _self_test()
    print(f"\n{'OK' if failures == 0 else 'FAILED'} — {failures} failure(s)")
    return 0 if failures == 0 else 1


# --------------------------------------------------------------------------- #
def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="x402 spend guard / idempotency / reconcile")
    sub = p.add_subparsers(dest="cmd")

    pc = sub.add_parser("check", help="evaluate a payment against policy+state")
    pc.add_argument("--policy", required=True)
    pc.add_argument("--request", required=True)
    pc.add_argument("--state")
    pc.add_argument("--json", action="store_true")
    pc.set_defaults(func=cmd_check)

    pk = sub.add_parser("key", help="derive a deterministic idempotency key")
    pk.add_argument("--fields", required=True)
    pk.add_argument("--json", action="store_true")
    pk.set_defaults(func=cmd_key)

    pr = sub.add_parser("reconcile", help="three-way match a JSONL ledger")
    pr.add_argument("--ledger", required=True)
    pr.add_argument("--json", action="store_true")
    pr.set_defaults(func=cmd_reconcile)

    p.add_argument("--self-test", action="store_true")
    args = p.parse_args(argv)

    if args.self_test:
        return cmd_self_test()
    if not getattr(args, "cmd", None):
        p.print_help()
        return 2
    try:
        return args.func(args)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
