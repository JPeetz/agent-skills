#!/usr/bin/env python3
"""Build a deadline-sorted EU AI Act obligation matrix from a system register.

Input: a JSON register (organisation + systems). Each system declares its risk
tier and role; the tracker expands it into the applicable obligation set, adds
owner/evidence/status fields, computes overdue and due-soon flags, and emits a
markdown, CSV or JSON matrix.

Usage:
    python3 obligation_tracker.py register.json
    python3 obligation_tracker.py register.json --format csv -o matrix.csv
    python3 obligation_tracker.py --classify system.json
    python3 obligation_tracker.py --self-test

This tool is a register engine, not legal advice.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from classify_ai_system import (
        GPAI_BASE,
        GPAI_SYSTEMIC,
        HIGH_RISK_DEPLOYER,
        HIGH_RISK_PROVIDER,
        classify,
    )
except ImportError as exc:  # pragma: no cover
    sys.stderr.write(
        "error: obligation_tracker requires classify_ai_system.py in the same directory\n"
        f"({exc})\n"
    )
    raise SystemExit(2)

VERSION = "1.0.0"
DUE_SOON_DAYS = 90

# Deadlines by tier. These mirror Reg. (EU) 2026/1744.
TIER_DEADLINE = {
    "prohibited": "2025-02-02",
    "high_risk_iii": "2027-12-02",
    "high_risk_i": "2028-08-02",
    "transparency": "2026-08-02",
    "gpai": "2025-08-02",
    "gpai_systemic": "2025-08-02",
    "minimal_risk": "2025-02-02",
}

VALID_TIERS = set(TIER_DEADLINE)
VALID_STATUS = {"not_started", "in_progress", "evidence_collected", "reviewed", "blocked", "obsolete"}
PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}

# Transparency and minimal-risk rows (not covered by the classifier catalogues).
ART50_ROWS = [
    ("Art. 50(1)", "Inform users of interaction with an AI system", "AIA-ART50-1", "high"),
    ("Art. 50(2)", "Machine-readable marking of synthetic output", "AIA-ART50-2", "high"),
    ("Art. 50(3)", "Inform persons exposed to emotion recognition / biometric categorisation", "AIA-ART50-3", "high"),
    ("Art. 50(4)", "Disclose deepfake and public-interest synthetic content", "AIA-ART50-4", "high"),
]
ART4_ROW = ("Art. 4", "Role-appropriate AI literacy and training records", "AIA-ART4", "medium")


def _parse_date(value, field="date"):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ValueError(f"invalid {field} '{value}'; expected YYYY-MM-DD") from exc


def catalogue_for(entry: dict) -> list[tuple[str, str, str, str]]:
    """Return [(article, title, obligation_id, priority)] for a system entry."""
    tier = entry["_tier"]
    role = entry.get("role", "provider")
    rows: list[tuple[str, str, str, str]] = []

    if tier == "prohibited":
        return [("Art. 5", "Prohibited practice: cease use and remediate", "AIA-ART5", "critical")]
    if tier == "high_risk_iii" or tier == "high_risk_i":
        rows.extend(HIGH_RISK_PROVIDER if role == "provider" else HIGH_RISK_DEPLOYER)
    if tier in {"gpai", "gpai_systemic"}:
        rows.extend(GPAI_BASE)
        if tier == "gpai_systemic":
            rows.extend(GPAI_SYSTEMIC)
    if tier == "transparency":
        rows.extend(ART50_ROWS)
    rows.append(ART4_ROW)
    return rows


def _normalise_entry(raw: dict, idx: int) -> dict:
    if not isinstance(raw, dict):
        raise ValueError(f"systems[{idx}] must be an object")
    tier = str(raw.get("risk_tier") or raw.get("tier") or "").strip().lower()
    annex = str(raw.get("annex") or "").strip().upper()
    if tier == "high_risk":
        tier = "high_risk_i" if annex in {"I", "1"} else "high_risk_iii"
    if tier == "gpai" and str(raw.get("systemic") or raw.get("systemic_risk", "")).lower() in {"true", "1", "yes"}:
        tier = "gpai_systemic"
    if tier not in VALID_TIERS:
        raise ValueError(
            f"systems[{idx}] has unknown risk_tier '{raw.get('risk_tier')}'; expected one of {sorted(VALID_TIERS)}"
        )
    status = str(raw.get("status") or "not_started").strip().lower()
    if status not in VALID_STATUS:
        raise ValueError(f"systems[{idx}] has unknown status '{status}'; expected one of {sorted(VALID_STATUS)}")
    role = str(raw.get("role") or "provider").strip().lower()
    due = raw.get("due")
    if tier in {"high_risk_iii", "high_risk_i"} and due:
        deadline = _parse_date(due, "due")
    else:
        deadline = _parse_date(due or TIER_DEADLINE[tier], "due")
    return {
        "name": str(raw.get("name") or raw.get("system_name") or f"system-{idx + 1}"),
        "role": role,
        "status": status,
        "owner": str(raw.get("owner") or "").strip(),
        "evidence": [str(e) for e in (raw.get("evidence") or [])],
        "completed": set(raw.get("completed") or []),
        "overrides": raw.get("due_overrides") or {},
        "extra_obligations": raw.get("extra_obligations") or [],
        "deadline": deadline,
        "_tier": tier,
    }


def build_rows(register: dict) -> list[dict]:
    as_of = _parse_date(register.get("as_of") or date.today().isoformat(), "as_of")
    systems = register.get("systems")
    if not isinstance(systems, list) or not systems:
        raise ValueError("register must contain a non-empty 'systems' array")

    rows = []
    for idx, raw in enumerate(systems):
        e = _normalise_entry(raw, idx)
        items = list(catalogue_for(e))
        for extra in e["extra_obligations"]:
            if not isinstance(extra, dict) or "article" not in extra or "title" not in extra:
                raise ValueError(f"systems[{idx}].extra_obligations entries need 'article' and 'title'")
            items.append((
                extra["article"],
                extra["title"],
                extra.get("id") or f"EXTRA-{e['name']}-{len(items) + 1}",
                extra.get("priority", "medium"),
            ))

        for article, title, oid, priority in items:
            if oid in {r["obligation_id"] for r in rows if r["system"] == e["name"]}:
                continue
            override = e["overrides"].get(oid)
            due = _parse_date(override) if override else e["deadline"]
            days = (due - as_of).days
            complete = e["status"] == "reviewed" or oid in e["completed"]
            if complete:
                flag = "complete"
            elif e["status"] == "blocked":
                flag = "blocked"
            elif days < 0:
                flag = "overdue"
            elif days <= DUE_SOON_DAYS:
                flag = "due_soon"
            else:
                flag = "on_track"

            rows.append({
                "system": e["name"],
                "tier": e["_tier"],
                "obligation_id": oid,
                "article": article,
                "title": title,
                "owner_role": e["role"],
                "owner": e["owner"] or "UNASSIGNED",
                "due": due.isoformat(),
                "days_remaining": days,
                "status": e["status"],
                "priority": priority,
                "evidence": e["evidence"],
                "evidence_missing": (not complete and not e["evidence"]),
                "flag": flag,
            })

    rows.sort(key=lambda r: (r["due"], PRIORITY_ORDER.get(r["priority"], 9), r["system"], r["article"]))
    return rows


def summarise(rows: list[dict], as_of: date) -> dict:
    counts = {}
    for r in rows:
        counts[r["flag"]] = counts.get(r["flag"], 0) + 1
    return {
        "as_of": as_of.isoformat(),
        "total_obligations": len(rows),
        "systems": len({r["system"] for r in rows}),
        "overdue": counts.get("overdue", 0),
        "due_soon": counts.get("due_soon", 0),
        "on_track": counts.get("on_track", 0),
        "blocked": counts.get("blocked", 0),
        "complete": counts.get("complete", 0),
        "missing_evidence": sum(1 for r in rows if r["evidence_missing"]),
        "unassigned": sum(1 for r in rows if r["owner"] == "UNASSIGNED"),
        "critical_open": sum(1 for r in rows if r["priority"] == "critical" and r["flag"] != "complete"),
        "by_tier": {t: sum(1 for r in rows if r["tier"] == t) for t in sorted({r["tier"] for r in rows})},
    }


def render_markdown(rows: list[dict], summary: dict, organisation: str) -> str:
    out = io.StringIO()
    out.write(f"# EU AI Act Obligation Matrix — {organisation}\n\n")
    out.write(f"**As of:** {summary['as_of']}  \n")
    out.write(f"**Systems:** {summary['systems']}  \n")
    out.write(f"**Obligations:** {summary['total_obligations']}  \n")
    out.write(
        f"**Status:** {summary['overdue']} overdue · {summary['due_soon']} due within 90 days · "
        f"{summary['on_track']} on track · {summary['complete']} complete · {summary['blocked']} blocked\n\n"
    )
    if summary["missing_evidence"] or summary["unassigned"]:
        out.write(
            f"> **Gaps:** {summary['missing_evidence']} obligations without evidence, "
            f"{summary['unassigned']} without a named owner.\n\n"
        )
    out.write("| Due | Days | System | Article | Obligation | Owner | Status | Evidence | Priority |\n")
    out.write("|---|---:|---|---|---|---|---|---|---|\n")
    for r in rows:
        ev = "; ".join(r["evidence"]) if r["evidence"] else "—"
        marker = {"overdue": "**OVERDUE**", "due_soon": "due soon", "blocked": "BLOCKED"}.get(r["flag"], r["flag"])
        out.write(
            f"| {r['due']} | {r['days_remaining']} | {_esc(r['system'])} | {_esc(r['article'])} | "
            f"{_esc(r['title'])} | {_esc(r['owner'])} | {marker} | {_esc(ev)} | {r['priority']} |\n"
        )
    out.write("\n> Procedural register generated from a declared classification. Not legal advice.\n")
    return out.getvalue()


def _esc(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    fields = [
        "due", "days_remaining", "system", "tier", "article", "obligation_id", "title",
        "owner", "owner_role", "status", "flag", "priority", "evidence", "evidence_missing",
    ]
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({
            **{k: r[k] for k in fields if k != "evidence"},
            "evidence": "; ".join(r["evidence"]),
        })
    return buf.getvalue()


def build(register: dict) -> dict:
    rows = build_rows(register)
    as_of = _parse_date(register.get("as_of") or date.today().isoformat(), "as_of")
    return {
        "tool": "obligation_tracker",
        "version": VERSION,
        "organisation": register.get("organisation") or register.get("organization") or "unnamed organisation",
        "summary": summarise(rows, as_of),
        "rows": rows,
        "disclaimer": "Procedural register. Not legal advice. Classification and incident decisions require counsel review.",
    }


def register_from_classification(result: dict, owner: str = "") -> dict:
    tier = result.get("risk_tier", "minimal_risk")
    if tier == "high_risk":
        route = result.get("annex_route") or ""
        tier = "high_risk_i" if route.startswith("Art. 6(1)") else "high_risk_iii"
    if tier == "gpai" and result.get("gpai", {}).get("systemic_risk"):
        tier = "gpai_systemic"

    extras = [
        {
            "id": o["obligation_id"],
            "article": o["article"],
            "title": o["title"],
            "priority": o.get("priority", "medium"),
        }
        for o in result.get("obligations", [])
        if o.get("obligation_id", "").startswith(("AIA-ART50", "AIA-ART6-4"))
    ]
    return {
        "organisation": "derived from classification",
        "as_of": result.get("as_of") or date.today().isoformat(),
        "systems": [{
            "name": result.get("system_name", "unnamed system"),
            "risk_tier": tier,
            "role": result.get("effective_role", "provider"),
            "owner": owner,
            "extra_obligations": extras,
        }],
    }


# --------------------------------------------------------------------------
# Self-test
# --------------------------------------------------------------------------

def _fixture():
    return {
        "organisation": "Acme AI",
        "as_of": "2026-11-30",
        "systems": [
            {
                "name": "CV Ranker",
                "risk_tier": "high_risk",
                "annex": "III",
                "role": "provider",
                "owner": "ml-lead",
                "status": "in_progress",
                "evidence": ["risk-register-v1"],
                "completed": ["AIA-ART9"],
            },
            {
                "name": "Support Bot",
                "risk_tier": "transparency",
                "role": "provider",
                "owner": "",
                "status": "not_started",
            },
            {
                "name": "Frontier-1",
                "risk_tier": "gpai",
                "systemic": True,
                "role": "provider",
                "owner": "model-owner",
                "status": "evidence_collected",
                "evidence": ["annex-xi-v2", "compute-derivation"],
            },
            {
                "name": "Old Classifier",
                "risk_tier": "minimal_risk",
                "role": "deployer",
                "status": "reviewed",
            },
        ],
    }


def self_test(verbose=True):
    failures = []

    def check(label, cond, msg):
        if not cond:
            failures.append(f"{label}: {msg}")

    reg = _fixture()
    out = build(reg)
    rows = out["rows"]
    s = out["summary"]

    # Row expansion: 17 provider high-risk + 4 Art50 + (5 base + 4 systemic) + Art. 4 per system
    check("row-count", len(rows) == 17 + 4 + 9 + 4, f"got {len(rows)}")
    check("systems", s["systems"] == 4, f"got {s['systems']}")
    check("sorted", [r["due"] for r in rows] == sorted(r["due"] for r in rows), "rows not deadline-sorted")
    check("priority-order", all(
        (rows[i]["due"], PRIORITY_ORDER[rows[i]["priority"]]) <= (rows[i + 1]["due"], PRIORITY_ORDER[rows[i + 1]["priority"]])
        for i in range(len(rows) - 1)
    ), "tie-break by priority broken")

    # Overdue: GPAI due 2025-08-02 and Art4 2025-02-02 are past 2026-11-30.
    check("overdue", s["overdue"] >= 1, f"overdue={s['overdue']}")
    gpai_rows = [r for r in rows if r["system"] == "Frontier-1"]
    check("gpai-overdue", all(r["flag"] == "overdue" for r in gpai_rows), "GPAI rows should be overdue at as_of")

    # Reviewed system is complete, never overdue.
    art4 = [r for r in rows if r["obligation_id"] == "AIA-ART4"][0]
    check("complete-flag", art4["flag"] == "complete", f"got {art4['flag']}")
    check("complete-not-overdue", art4["days_remaining"] < 0, "fixture should have a past due date")

    # Evidence gaps and unassigned owners.
    check("missing-evidence", s["missing_evidence"] >= 4, f"got {s['missing_evidence']}")
    check("unassigned", s["unassigned"] >= 4, f"got {s['unassigned']}")
    bot = [r for r in rows if r["system"] == "Support Bot"]
    check("bot-unassigned", all(r["owner"] == "UNASSIGNED" for r in bot), "empty owner must surface as UNASSIGNED")
    check("bot-evidence", all(r["evidence_missing"] for r in bot), "no evidence means missing")

    # Due-soon boundary: due exactly as_of is due_soon (0 days), not overdue.
    boundary = build({
        "organisation": "Boundary",
        "as_of": "2026-11-30",
        "systems": [{"name": "Edge", "risk_tier": "transparency", "role": "provider",
                     "due": "2026-11-30", "owner": "x", "evidence": ["e"], "status": "in_progress"}],
    })
    check("boundary", all(r["flag"] == "due_soon" for r in boundary["rows"]), "due today must be due_soon")

    # Overrides.
    over = build({
        "organisation": "Override",
        "as_of": "2026-11-30",
        "systems": [{"name": "O", "risk_tier": "high_risk", "annex": "I", "role": "provider",
                     "owner": "x", "status": "in_progress", "evidence": ["e"],
                     "due_overrides": {"AIA-ART9": "2026-12-15"}}],
    })
    art9 = [r for r in over["rows"] if r["obligation_id"] == "AIA-ART9"][0]
    check("override", art9["due"] == "2026-12-15", f"got {art9['due']}")
    check("annex-i-deadline", any(r["due"] == "2028-08-02" for r in over["rows"]), "Annex I default deadline")

    # Renderers.
    md = render_markdown(rows, s, "Acme AI")
    check("md-header", md.startswith("# EU AI Act Obligation Matrix — Acme AI"), "markdown header")
    check("md-table", "| Due | Days | System |" in md, "markdown table header")
    check("md-overdue", "**OVERDUE**" in md, "overdue marker")
    csv_text = render_csv(rows)
    check("csv-header", csv_text.splitlines()[0].startswith("due,days_remaining,system"), "csv header")
    check("csv-lines", len(csv_text.strip().splitlines()) == len(rows) + 1, "csv row count")

    # Classifier integration.
    cls = classify({"system_name": "Ranker", "role": "provider", "annex_iii_area": "employment", "profiling": True})
    derived = build(register_from_classification(cls, owner="hr-lead"))
    check("integration", derived["summary"]["systems"] == 1, "derived register must have one system")
    check("integration-tier", derived["rows"][0]["tier"] == "high_risk_iii", "derived tier")

    # Negative cases.
    for bad, label in [
        ({"systems": [{"name": "X", "risk_tier": "extreme"}]}, "bad tier"),
        ({"systems": [{"name": "X", "risk_tier": "minimal_risk", "status": "done"}]}, "bad status"),
        ({"systems": []}, "empty systems"),
        ({"systems": [{"name": "X", "risk_tier": "minimal_risk", "due": "30-11-2026"}]}, "bad date"),
    ]:
        try:
            build(bad)
            failures.append(f"negative ({label}): did not raise")
        except ValueError:
            pass

    if verbose:
        print(f"  summary: {json.dumps(s)}")
        print(f"  first row: {rows[0]['due']} {rows[0]['obligation_id']} {rows[0]['flag']}")

    if failures:
        print("\nSELF-TEST FAILED")
        for f in failures:
            print(f"  - {f}")
        return 1
    print(f"\nSELF-TEST PASSED: {len(rows)} obligations across {s['systems']} systems, 4 negative cases.")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description="Deadline-sorted EU AI Act obligation matrix.")
    ap.add_argument("register", nargs="?", help="register JSON file, or '-' for stdin")
    ap.add_argument("--classify", metavar="SYSTEM_JSON", help="derive the register from a classifier input file")
    ap.add_argument("--format", choices=["markdown", "json", "csv"], default="markdown")
    ap.add_argument("--output", "-o", help="write output to this path")
    ap.add_argument("--as-of", help="override the register as_of date (YYYY-MM-DD)")
    ap.add_argument("--gate", action="store_true", help="exit 1 when any critical or high obligation is overdue")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    ns = ap.parse_args(argv)

    if ns.self_test:
        print("Running EU AI Act obligation tracker self-test")
        return self_test()

    try:
        if ns.classify:
            with open(ns.classify, encoding="utf-8") as fh:
                register = register_from_classification(classify(json.load(fh)))
        elif ns.register:
            if ns.register == "-":
                register = json.load(sys.stdin)
            else:
                with open(ns.register, encoding="utf-8") as fh:
                    register = json.load(fh)
        else:
            ap.print_help()
            return 2
        if ns.as_of:
            register["as_of"] = ns.as_of
        result = build(register)
    except FileNotFoundError as exc:
        print(f"error: file not found: {exc.filename}", file=sys.stderr)
        return 2
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if ns.format == "json":
        text = json.dumps(result, indent=2, ensure_ascii=False)
    elif ns.format == "csv":
        text = render_csv(result["rows"])
    else:
        text = render_markdown(result["rows"], result["summary"], result["organisation"])

    if ns.output:
        with open(ns.output, "w", encoding="utf-8") as fh:
            fh.write(text if text.endswith("\n") else text + "\n")
        print(f"wrote {ns.output} ({len(result['rows'])} obligations)")
    else:
        print(text)

    if ns.gate:
        open_high = [r for r in result["rows"] if r["flag"] == "overdue" and r["priority"] in {"critical", "high"}]
        if open_high:
            print(f"gate: {len(open_high)} critical/high obligations overdue", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
