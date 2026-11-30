#!/usr/bin/env python3
"""Detect volatile content placed before a prompt-cache breakpoint.

A prompt cache only pays off if the bytes before the breakpoint are identical
on every call. A timestamp, request id, user name or counter above the
breakpoint invalidates the whole prefix and can make the bill *higher* than
running with no cache at all (every call pays the ~25% cache-write premium).

This script scans prompt templates (plain text or a prompt-building module) and
flags volatile spans that occur before the cache breakpoint.

Breakpoint syntax recognised in templates:
    {{cache_breakpoint}}      preferred marker
    <!-- cache_breakpoint --> comment form
    [[CACHE_BREAKPOINT]]      bracket form
    # cache_breakpoint        hash form (whole-line)
Lines after the first breakpoint are treated as volatile-safe.

Usage:
    python3 cache_prefix_check.py path/to/prompt.txt
    python3 cache_prefix_check.py prompts/ --recursive
    python3 cache_prefix_check.py prompt.txt --json
    python3 cache_prefix_check.py --self-test

Exit code 0 = clean, 1 = volatile content before breakpoint, 2 = input error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BREAKPOINT_PATTERNS = [
    re.compile(r"\{\{\s*cache_breakpoint\s*\}\}", re.I),
    re.compile(r"<!--\s*cache_breakpoint\s*-->", re.I),
    re.compile(r"\[\[\s*CACHE_BREAKPOINT\s*\]\]", re.I),
    re.compile(r"^\s*#\s*cache_breakpoint\s*$", re.I | re.M),
]

# (name, pattern, severity, advice)
VOLATILE_RULES = [
    ("iso_timestamp", re.compile(r"\b\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?\b"),
     "high", "ISO timestamp above breakpoint invalidates the prefix every second; move below."),
    ("date_only", re.compile(r"\b\d{4}-\d{2}-\d{2}\b"), "medium",
     "A date literal above the breakpoint breaks the cache at midnight (and on re-render)."),
    ("human_datetime", re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?(?:\s?[APap][Mm])?\b"), "medium",
     "Clock time above the breakpoint churns the cache; move to the volatile section."),
    ("unix_epoch", re.compile(r"\b(1[6-9]\d{8}|2\d{9})\b"), "medium",
     "Looks like an epoch timestamp; if it is one, it must sit below the breakpoint."),
    ("uuid", re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
                        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "high",
     "A UUID (request/session id) above the breakpoint makes every call unique."),
    ("hex_nonce", re.compile(r"\b[0-9a-f]{16,}\b"), "medium",
     "Long hex string (nonce/hash?) above the breakpoint; verify it is static."),
    ("email", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "high",
     "Per-user email above breakpoint; one template per user means zero cache hits."),
    ("username_var", re.compile(r"\{\{\s*(?:user|username|name|email|tenant|customer)\w*\s*\}\}", re.I),
     "high", "Per-request variable interpolated above the breakpoint."),
    ("request_var", re.compile(r"\{\{\s*(?:request_id|session_id|trace_id|now|timestamp|time|uuid|nonce)\w*\s*\}\}",
                               re.I), "high", "Volatile variable above the breakpoint."),
    ("random_tag", re.compile(r"\{\{\s*(?:random|rand|shuffle_seed)\w*\s*\}\}", re.I), "high",
     "Randomised content above the breakpoint guarantees a miss."),
]

# variables that are generally fine to interpolate even above the breakpoint
SAFE_VARS = re.compile(r"\{\{\s*(?:brand|product|persona|locale|language|version|model)\w*\s*\}\}", re.I)


class InputError(Exception):
    pass


def find_breakpoint(text):
    """Return index of first breakpoint marker, or None."""
    hits = []
    for pat in BREAKPOINT_PATTERNS:
        m = pat.search(text)
        if m:
            hits.append(m.start())
    return min(hits) if hits else None


def scan_text(text):
    """Return list of findings: dicts with rule, line, col, context, severity, advice."""
    bp = find_breakpoint(text)
    if bp is None:
        # No breakpoint: the whole prompt is the prefix. Treat everything as risky.
        horizon = len(text)
        has_bp = False
    else:
        horizon = bp
        has_bp = True

    findings = []
    for name, pat, severity, advice in VOLATILE_RULES:
        for m in pat.finditer(text[:horizon]):
            start = m.start()
            line = text.count("\n", 0, start) + 1
            line_start = text.rfind("\n", 0, start) + 1
            col = start - line_start + 1
            ctx_line = text[line_start:text.find("\n", start) if text.find("\n", start) != -1 else len(text)]
            findings.append({
                "rule": name,
                "severity": severity,
                "line": line,
                "col": col,
                "match": m.group(0),
                "context": ctx_line.strip()[:120],
                "advice": advice,
            })
    # de-dup identical (rule,line) hits
    seen = set()
    out = []
    for f in findings:
        key = (f["rule"], f["line"], f["match"])
        if key in seen:
            continue
        seen.add(key)
        out.append(f)
    out.sort(key=lambda f: (f["line"], f["col"]))
    return {"text_had_breakpoint": has_bp, "findings": out,
            "prefix_chars": horizon, "total_chars": len(text)}


def estimate_hit_rate_loss(findings):
    """Heuristic: a high-severity hit above breakpoint implies ~0% cache hits."""
    highs = sum(1 for f in findings if f["severity"] == "high")
    if highs:
        return 0.0
    if findings:
        return 0.5
    return 1.0


def analyse_text(text, label="<prompt>"):
    scan = scan_text(text)
    findings = scan["findings"]
    result = {
        "source": label,
        "has_breakpoint": scan["text_had_breakpoint"],
        "prefix_chars": scan["prefix_chars"],
        "total_chars": scan["total_chars"],
        "findings": findings,
        "high_severity": sum(1 for f in findings if f["severity"] == "high"),
        "medium_severity": sum(1 for f in findings if f["severity"] == "medium"),
        "estimated_cache_hit_rate": estimate_hit_rate_loss(findings),
        "clean": not findings and scan["text_had_breakpoint"],
    }
    return result


def render(result):
    lines = []
    lines.append("=== {} ===".format(result["source"]))
    if not result["has_breakpoint"]:
        lines.append("  [warn] no cache breakpoint marker found — entire prompt is the prefix")
    lines.append("  prefix: {} chars of {} total".format(
        result["prefix_chars"], result["total_chars"]))
    lines.append("  estimated max cache hit rate: {:.0%}".format(
        result["estimated_cache_hit_rate"]))
    if not result["findings"]:
        lines.append("  [ok] no volatile content before the breakpoint")
        return "\n".join(lines)
    lines.append("  [!] {} high, {} medium finding(s) above the breakpoint:".format(
        result["high_severity"], result["medium_severity"]))
    for f in result["findings"]:
        lines.append("    line {line}:{col} [{sev}] {rule}: {match!r}".format(
            line=f["line"], col=f["col"], sev=f["severity"],
            rule=f["rule"], match=f["match"]))
        lines.append("        {}  |  {}".format(f["context"], f["advice"]))
    return "\n".join(lines)


def _collect_files(target, recursive):
    p = Path(target)
    if p.is_file():
        return [p]
    if not p.is_dir():
        raise InputError("no such file or directory: {}".format(target))
    if recursive:
        return sorted([f for f in p.rglob("*") if f.is_file()
                       and f.suffix.lower() in (".txt", ".md", ".j2", ".jinja", ".prompt", ".py", ".json")])
    return sorted([f for f in p.glob("*") if f.is_file()
                   and f.suffix.lower() in (".txt", ".md", ".j2", ".jinja", ".prompt", ".py", ".json")])


def run(target, recursive, as_json):
    files = _collect_files(target, recursive)
    if not files:
        raise InputError("no prompt files found under {}".format(target))
    results = []
    for f in files:
        try:
            text = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise InputError("cannot read {}: {}".format(f, exc))
        results.append(analyse_text(text, str(f)))

    exit_code = 0
    if as_json:
        print(json.dumps(results, indent=2))
        if any(not r["clean"] for r in results):
            exit_code = 1
    else:
        blocks = [render(r) for r in results]
        print("\n".join(blocks))
        bad = [r for r in results if r["findings"] or not r["has_breakpoint"]]
        print("\n{} file(s) checked, {} with issues.".format(len(results), len(bad)))
        if bad:
            exit_code = 1
    return exit_code


def self_test():
    # 1. the canonical bug: timestamp above breakpoint
    bad = """You are a support assistant. Current time: 2026-11-30T14:22:07Z
Rules: be concise, cite sources, never invent policy.

{{cache_breakpoint}}

Question: How do I reset my password?
"""
    r = analyse_text(bad, "bad.txt")
    assert r["has_breakpoint"], "breakpoint not detected"
    assert r["high_severity"] >= 1, "timestamp should be flagged high"
    assert not r["clean"]
    assert r["estimated_cache_hit_rate"] == 0.0
    assert any(f["rule"] == "iso_timestamp" for f in r["findings"])

    # 2. the fixed version: timestamp below breakpoint -> clean
    good = """You are a support assistant.
Rules: be concise, cite sources, never invent policy.

{{cache_breakpoint}}

Current time: 2026-11-30T14:22:07Z
Question: How do I reset my password?
"""
    r2 = analyse_text(good, "good.txt")
    assert r2["clean"], "fixed prompt should be clean, got {}".format(r2["findings"])
    assert r2["estimated_cache_hit_rate"] == 1.0

    # 3. per-user interpolation above breakpoint
    peruser = "Hello {{username}}, you are on the {{tenant}} plan.\n{{CACHE_BREAKPOINT}}\nGo.\n"
    r3 = analyse_text(peruser, "peruser.txt")
    assert r3["high_severity"] >= 1
    assert any(f["rule"] in ("username_var", "request_var") for f in r3["findings"])

    # 4. no breakpoint at all -> warn, whole prompt is prefix
    nobp = "System prompt with a uuid 123e4567-e89b-12d3-a456-426614174000 inline."
    r4 = analyse_text(nobp, "nobp.txt")
    assert not r4["has_breakpoint"]
    assert any(f["rule"] == "uuid" for f in r4["findings"])

    # 5. safe static prefix + only volatile content after breakpoint
    safe = ("Static rules with version v3.2 and locale en-US.\n"
            "<!-- cache_breakpoint -->\n"
            "User john@example.com at 2026-11-30T09:00:00Z asks...\n")
    r5 = analyse_text(safe, "safe.txt")
    assert r5["clean"], r5["findings"]

    print("self-test: PASS (5 cases)")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Detect volatile content before a prompt-cache breakpoint")
    ap.add_argument("target", nargs="?", help="prompt file or directory")
    ap.add_argument("--recursive", action="store_true", help="recurse into directories")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)

    if args.self_test:
        self_test()
        return 0
    if not args.target:
        ap.error("target is required unless --self-test")
    try:
        return run(args.target, args.recursive, args.json)
    except InputError as exc:
        print("error: {}".format(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
