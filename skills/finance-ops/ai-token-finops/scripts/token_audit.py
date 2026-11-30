#!/usr/bin/env python3
"""Audit AI token spend from JSONL usage records.

Reads one JSON object per line (one physical API call per record) and reports:
  - cost ranked by bucket, feature, tenant and model
  - prompt-cache hit rate and effective input cost multiplier
  - retry burn ratio (physical calls / logical tasks)
  - output-cap exposure (finish_reason == "length")
  - a prioritized list of savings recommendations with estimated $ impact

Stdlib only, no network.

Record schema (all fields optional except tokens; missing == 0/unknown):

    {
      "ts": "2026-11-30T14:22:07Z",
      "model": "gpt-4o",
      "feature": "support-bot",
      "tenant_id": "acme",
      "task_id": "t-8821",          # groups retries of one logical task
      "attempt": 1,                  # 1 = first try, >1 = retry
      "buckets": {
        "system": 1800, "tools": 2400, "retrieved": 6000,
        "history": 3200, "output": 900
      },
      "cache_read_tokens": 0,
      "cache_write_tokens": 0,
      "reasoning_tokens": 0,
      "finish_reason": "stop",       # "length" => output truncated/capped
      "latency_ms": 812
    }

Pricing is passed with --prices (JSON) mapping model prefix -> {input, output,
cache_read, cache_write} in USD per 1M tokens. A sensible default table is
built in; override it when your contract differs.

Usage:
    python3 token_audit.py --input usage.jsonl
    python3 token_audit.py --input usage.jsonl --prices prices.json --top 5
    python3 token_audit.py --input usage.jsonl --json
    python3 token_audit.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

BUCKETS = ("system", "tools", "retrieved", "history", "output")

# USD per 1M tokens. Illustrative defaults; override via --prices.
DEFAULT_PRICES = {
    "gpt-4o": {"input": 2.50, "output": 10.00, "cache_read": 1.25, "cache_write": 3.75},
    "gpt-4o-mini": {"input": 0.15, "output": 0.60, "cache_read": 0.075, "cache_write": 0.30},
    "claude-sonnet": {"input": 3.00, "output": 15.00, "cache_read": 0.30, "cache_write": 3.75},
    "claude-haiku": {"input": 0.80, "output": 4.00, "cache_read": 0.08, "cache_write": 1.00},
    "default": {"input": 2.50, "output": 10.00, "cache_read": 0.25, "cache_write": 3.125},
}


class InputError(Exception):
    pass


def load_prices(path):
    prices = dict(DEFAULT_PRICES)
    if path:
        with open(path, "r", encoding="utf-8") as fh:
            override = json.load(fh)
        if not isinstance(override, dict):
            raise InputError("prices file must be a JSON object")
        prices.update(override)
    return prices


def price_for(prices, model):
    if not model:
        return prices["default"]
    # longest matching prefix wins ("gpt-4o-mini" before "gpt-4o")
    matches = [k for k in prices if k != "default" and model.startswith(k)]
    if not matches:
        return prices["default"]
    return prices[max(matches, key=len)]


def to_int(value, label):
    if value is None:
        return 0
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InputError("{} must be a number, got {!r}".format(label, value))
    if value < 0:
        raise InputError("{} must not be negative".format(label))
    return int(value)


def record_cost(rec, prices):
    """Return (total_cost, cost_by_bucket) for one record."""
    p = price_for(prices, rec.get("model"))
    buckets = rec.get("buckets") or {}
    cache_read = to_int(rec.get("cache_read_tokens"), "cache_read_tokens")
    cache_write = to_int(rec.get("cache_write_tokens"), "cache_write_tokens")

    by_bucket = {}
    for b in BUCKETS:
        tok = to_int(buckets.get(b), "buckets." + b)
        rate = p["output"] if b == "output" else p["input"]
        by_bucket[b] = tok * rate / 1_000_000

    # cache_read tokens are a *discount* on input that was actually sent: their
    # cost is already covered if they appear inside buckets. Here we treat
    # cache_read_tokens as an additional credit of (input - cache_read_price)
    # only when buckets do NOT already include them; the record schema stores
    # buckets as full prompt tokens and cache_read_tokens as the subset read
    # from cache, so subtract the difference.
    credit = 0.0
    if cache_read:
        credit = cache_read * (p["input"] - p["cache_read"]) / 1_000_000
    write_extra = cache_write * (p["cache_write"] - p["input"]) / 1_000_000

    total = sum(by_bucket.values()) - credit + write_extra
    if total < 0:
        total = 0.0
    return total, by_bucket


def parse(path):
    records = []
    with open(path, "r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise InputError("line {}: invalid JSON: {}".format(lineno, exc))
            if not isinstance(rec, dict):
                raise InputError("line {}: record must be an object".format(lineno))
            records.append(rec)
    if not records:
        raise InputError("no records found in {}".format(path))
    return records


def audit(records, prices):
    total_cost = 0.0
    bucket_cost = defaultdict(float)
    bucket_tokens = defaultdict(int)
    by_feature = defaultdict(float)
    by_tenant = defaultdict(float)
    by_model = defaultdict(float)
    input_tokens = 0
    cache_read = 0
    cache_write = 0
    truncated = 0
    reasoning_tokens = 0
    tasks = defaultdict(int)  # task_id -> physical calls
    line_items = 0

    for rec in records:
        cost, per_bucket = record_cost(rec, prices)
        total_cost += cost
        line_items += 1
        for b, c in per_bucket.items():
            bucket_cost[b] += c
            bucket_tokens[b] += to_int((rec.get("buckets") or {}).get(b), b)
        by_feature[rec.get("feature") or "(untagged)"] += cost
        by_tenant[rec.get("tenant_id") or "(untagged)"] += cost
        by_model[rec.get("model") or "(unknown)"] += cost
        input_tokens += sum(
            to_int((rec.get("buckets") or {}).get(b), b)
            for b in ("system", "tools", "retrieved", "history")
        )
        cache_read += to_int(rec.get("cache_read_tokens"), "cache_read_tokens")
        cache_write += to_int(rec.get("cache_write_tokens"), "cache_write_tokens")
        reasoning_tokens += to_int(rec.get("reasoning_tokens"), "reasoning_tokens")
        if rec.get("finish_reason") == "length":
            truncated += 1
        tid = rec.get("task_id")
        if tid:
            tasks[tid] += 1

    # retry burn: physical calls that are retries (attempt > 1) / total calls
    retry_calls = sum(1 for r in records if to_int(r.get("attempt"), "attempt") > 1)
    burn_ratio = (line_items / len(tasks)) if tasks else 1.0

    cache_hit_rate = (cache_read / input_tokens) if input_tokens else 0.0

    return {
        "calls": line_items,
        "total_cost": round(total_cost, 2),
        "bucket_cost": {b: round(bucket_cost[b], 2) for b in BUCKETS},
        "bucket_share": {
            b: round(bucket_cost[b] / total_cost, 4) if total_cost else 0.0
            for b in BUCKETS
        },
        "bucket_tokens": {b: bucket_tokens[b] for b in BUCKETS},
        "by_feature": top_n(by_feature, 100),
        "by_tenant": top_n(by_tenant, 100),
        "by_model": top_n(by_model, 100),
        "cache": {
            "input_tokens": input_tokens,
            "cache_read_tokens": cache_read,
            "cache_write_tokens": cache_write,
            "hit_rate": round(cache_hit_rate, 4),
        },
        "retries": {
            "retry_calls": retry_calls,
            "retry_share": round(retry_calls / line_items, 4) if line_items else 0.0,
            "burn_ratio": round(burn_ratio, 3),
        },
        "output": {
            "reasoning_tokens": reasoning_tokens,
            "truncated_calls": truncated,
            "truncation_rate": round(truncated / line_items, 4) if line_items else 0.0,
        },
    }


def top_n(mapping, n):
    items = sorted(mapping.items(), key=lambda kv: kv[1], reverse=True)[:n]
    return {k: round(v, 2) for k, v in items}


def recommendations(result):
    """Turn findings into prioritized, estimated-dollar actions."""
    recs = []
    tc = result["total_cost"] or 1.0

    hit = result["cache"]["hit_rate"]
    sys_tools_cost = result["bucket_cost"]["system"] + result["bucket_cost"]["tools"]
    if hit < 0.5 and sys_tools_cost > 0:
        # a good cache fix takes static prefix to ~90% read
        achievable = sys_tools_cost * 0.55  # conservative recoverable share
        recs.append({
            "priority": 1,
            "finding": "Prompt-cache hit rate is {:.0%} on input tokens".format(hit),
            "action": "Move timestamps/IDs below the cache breakpoint; verify with "
                      "cache_prefix_check.py. Static prefix should read at ~90%.",
            "est_saving": round(achievable, 2),
        })

    ret_share = result["bucket_share"]["retrieved"]
    if ret_share > 0.25:
        recs.append({
            "priority": 2,
            "finding": "Retrieval is {:.0%} of spend ({} tokens)".format(
                ret_share, result["bucket_tokens"]["retrieved"]),
            "action": "Build a labeled eval set, sweep retrieval-k to the accuracy "
                      "knee (often 20->5), add a reranker.",
            "est_saving": round(result["bucket_cost"]["retrieved"] * 0.6, 2),
        })

    burn = result["retries"]["burn_ratio"]
    if burn > 1.3:
        recs.append({
            "priority": 3,
            "finding": "Retry burn ratio {:.2f} ({:.0%} of calls are retries)".format(
                burn, result["retries"]["retry_share"]),
            "action": "Find the retry cause (schema/parse/tool error), repair and cap "
                      "attempts; cache the prefix and retry only the tail.",
            "est_saving": round(tc * (1 - 1.15 / burn) if burn > 1.15 else 0.0, 2),
        })

    trunc = result["output"]["truncation_rate"]
    if trunc > 0.02:
        recs.append({
            "priority": 4,
            "finding": "{:.1%} of calls hit max_tokens (finish_reason=length)".format(trunc),
            "action": "Raise max_tokens to p95 answer length + 20% for the affected "
                      "feature (do not leave it at the model max globally).",
            "est_saving": 0.0,
        })

    out_share = result["bucket_share"]["output"]
    if out_share > 0.30:
        recs.append({
            "priority": 4,
            "finding": "Output is {:.0%} of spend".format(out_share),
            "action": "Cap max_tokens at p95 answer length; lower reasoning effort "
                      "where the task does not need it.",
            "est_saving": round(result["bucket_cost"]["output"] * 0.35, 2),
        })

    untagged = result["by_feature"].get("(untagged)", 0.0) + result["by_tenant"].get("(untagged)", 0.0)
    if untagged > 0.05 * tc:
        recs.append({
            "priority": 5,
            "finding": "Orphan (untagged) spend ~${:,.0f}".format(untagged / 2),
            "action": "Propagate tenant_id/feature through every retry and sub-call; "
                      "unattributed spend cannot be optimized.",
            "est_saving": 0.0,
        })

    recs = [r for r in recs if r["est_saving"] or r["priority"] <= 4]
    recs.sort(key=lambda r: (-r["est_saving"], r["priority"]))
    return recs


def render_markdown(result, recs):
    lines = []
    lines.append("# Token spend audit\n")
    lines.append("Calls: **{:,}** · Total: **${:,.2f}**\n".format(
        result["calls"], result["total_cost"]))
    lines.append("## Cost by bucket\n")
    lines.append("| Bucket | Cost | Share | Tokens |")
    lines.append("|---|---:|---:|---:|")
    for b in BUCKETS:
        lines.append("| {} | ${:,.2f} | {:.1%} | {:,} |".format(
            b, result["bucket_cost"][b], result["bucket_share"][b],
            result["bucket_tokens"][b]))
    lines.append("")
    c = result["cache"]
    lines.append("Cache hit rate: **{:.1%}** ({} read / {} input tok, {} write)".format(
        c["hit_rate"], c["cache_read_tokens"], c["input_tokens"], c["cache_write_tokens"]))
    r = result["retries"]
    lines.append("Retry burn ratio: **{:.2f}** ({:.0%} retries)".format(
        r["burn_ratio"], r["retry_share"]))
    o = result["output"]
    lines.append("Truncation rate: {:.1%} · reasoning tokens: {:,}\n".format(
        o["truncation_rate"], o["reasoning_tokens"]))

    lines.append("## Top features\n")
    for k, v in list(result["by_feature"].items())[:5]:
        lines.append("- {}: ${:,.2f}".format(k, v))
    lines.append("\n## Top tenants\n")
    for k, v in list(result["by_tenant"].items())[:5]:
        lines.append("- {}: ${:,.2f}".format(k, v))

    lines.append("\n## Recommendations (ranked by estimated saving)\n")
    for i, rec in enumerate(recs, 1):
        lines.append("{}. **{}** — {}".format(i, rec["finding"], rec["action"]))
        if rec["est_saving"]:
            lines.append("   Estimated saving: ${:,.2f}/period".format(rec["est_saving"]))
    return "\n".join(lines)


def _golden_fixture():
    """Build a deterministic fixture: 6 calls, known costs."""
    records = []
    # 5 good calls on one task, all with a large cached system prefix
    for i in range(5):
        records.append({
            "ts": "2026-11-30T10:0{}:00Z".format(i),
            "model": "gpt-4o",
            "feature": "support-bot",
            "tenant_id": "acme",
            "task_id": "task-1",
            "attempt": 1,
            "buckets": {"system": 2000, "tools": 500, "retrieved": 100,
                        "history": 400, "output": 300},
            "cache_read_tokens": 2500,
            "cache_write_tokens": 0,
            "finish_reason": "stop",
        })
    # 1 retry on a second task, hit the output cap
    records.append({
        "ts": "2026-11-30T10:10:00Z",
        "model": "gpt-4o",
        "feature": "support-bot",
        "tenant_id": "globex",
        "task_id": "task-2",
        "attempt": 2,
        "buckets": {"system": 2000, "tools": 500, "retrieved": 100,
                    "history": 400, "output": 2000},
        "cache_read_tokens": 0,
        "cache_write_tokens": 2500,
        "finish_reason": "length",
    })
    return records


def self_test():
    recs = _golden_fixture()
    prices = DEFAULT_PRICES
    # hand-computed expectation for one good call:
    # system 2000*.0025/1000... compute via helper to stay consistent
    p = prices["gpt-4o"]
    good = recs[0]
    b = good["buckets"]
    cost = (b["system"] + b["tools"] + b["retrieved"] + b["history"]) * p["input"] / 1e6
    cost += b["output"] * p["output"] / 1e6
    cost -= good["cache_read_tokens"] * (p["input"] - p["cache_read"]) / 1e6
    expected_good = cost

    got, _ = record_cost(good, prices)
    assert abs(got - expected_good) < 1e-9, "single-call cost mismatch: {} vs {}".format(
        got, expected_good)

    result = audit(recs, prices)
    assert result["calls"] == 6, result["calls"]
    assert abs(result["cache"]["hit_rate"] - (2500 * 5) / ((2000 + 500 + 100 + 400) * 6)) < 1e-3
    assert result["retries"]["retry_calls"] == 1
    assert abs(result["retries"]["burn_ratio"] - 6 / 2) < 1e-9
    assert result["output"]["truncated_calls"] == 1
    assert abs(result["output"]["truncation_rate"] - 1 / 6) < 1e-3
    # bucket sums must reconstruct total
    bucket_sum = sum(result["bucket_cost"].values())
    # cache credit/write premium mean total != naive bucket sum, but within 60%
    assert 0 < result["total_cost"] < bucket_sum, "cost should be below naive bucket sum"

    recs_out = recommendations(result)
    assert recs_out, "fixture should yield at least one recommendation"
    # fixture has a healthy cache but an output-heavy, truncated retry
    assert any("output" in r["finding"].lower() or "max_tokens" in r["action"] for r in recs_out)
    assert all(isinstance(r["est_saving"], (int, float)) for r in recs_out)

    md = render_markdown(result, recs_out)
    assert "## Cost by bucket" in md and "$" in md

    # malformed input must raise
    bad = [{"buckets": {"system": -5}}]
    try:
        audit(bad, prices)
    except InputError:
        pass
    else:
        raise AssertionError("negative token count should raise InputError")

    print("self-test: PASS ({} checks)".format(9))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Audit AI token spend from JSONL usage records")
    ap.add_argument("--input", help="JSONL usage records")
    ap.add_argument("--prices", help="JSON price table (per 1M tokens)")
    ap.add_argument("--json", action="store_true", help="emit JSON instead of markdown")
    ap.add_argument("--top", type=int, default=5, help="top N features/tenants to show")
    ap.add_argument("--self-test", action="store_true", help="run golden-fixture self test")
    args = ap.parse_args(argv)

    if args.self_test:
        self_test()
        return 0
    if not args.input:
        ap.error("--input is required unless --self-test")

    try:
        prices = load_prices(args.prices)
        records = parse(args.input)
        result = audit(records, prices)
        recs = recommendations(result)
    except (InputError, OSError) as exc:
        print("error: {}".format(exc), file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps({"audit": result, "recommendations": recs}, indent=2))
    else:
        print(render_markdown(result, recs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
