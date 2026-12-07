#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""Build an ISO/IEC 42001 audit evidence pack and readiness gap report.

Takes a status file keyed by requirement id and reports, per clause, what an
auditor will ask for and what is missing:

    {
      "C4-SCOPE": {"status": "done", "location": "AIMS/04-scope-v2.pdf", "owner": "AI Governance Lead"},
      "C9-MGMTREVIEW": {"status": "partial", "location": "Minutes 2026-10-14", "owner": "COO"},
      "C10-CAPA": {"status": "missing"}
    }

Status values: done | partial | missing (anything else is rejected).

Usage:
    python3 evidence_pack.py status.json
    python3 evidence_pack.py status.json --format csv -o pack.csv
    python3 evidence_pack.py --requirements
    python3 evidence_pack.py --self-test

A complete pack is necessary, not sufficient: the auditor samples operation, not
document titles. This tool is not an audit opinion.
"""
from __future__ import annotations

import argparse
import csv
import re
import io
import json
import sys

VERSION = "1.0.0"
VALID_STATUS = {"done", "partial", "missing"}
WEIGHT = {"done": 1.0, "partial": 0.5, "missing": 0.0}

# (id, clause, evidence item, required)
REQUIREMENTS = [
    ("C4-SCOPE", "4.3", "AIMS scope statement naming entities, systems, sites and exclusions", True),
    ("C4-PARTIES", "4.2", "Interested-party register with needs and expectations", True),
    ("C4-CONTEXT", "4.1", "Context analysis (internal/external issues affecting the AIMS)", True),
    ("C5-POLICY", "5.2", "AI policy, approved and signed by top management, version-controlled", True),
    ("C5-COMMIT", "5.1", "Minutes showing top-management review of the AIMS", True),
    ("C5-ROLES", "5.3", "Role appointments with authority and reporting lines", True),
    ("C6-METHOD", "6.1.2", "Documented AI risk assessment methodology (criteria, scales, appetite)", True),
    ("C6-REGISTER", "6.1.2", "AI risk register, current, with owners and residual scores", True),
    ("C6-TREATMENT", "6.1.3", "AI risk treatment plan with actions, owners and dates", True),
    ("C6-SOA", "6.1.3", "Statement of Applicability, all 38 controls, approved", True),
    ("C6-IMPACT", "6.1.4", "AI system impact assessments per in-scope system", True),
    ("C6-OBJECTIVES", "6.2", "AI objectives with measurable targets and plans", True),
    ("C7-COMPETENCE", "7.2", "Competence matrix and training records for named AI roles", True),
    ("C7-AWARENESS", "7.3", "Awareness communications to staff in scope", False),
    ("C7-DOCCTRL", "7.5", "Documented-information procedure with version history and approvals", True),
    ("C8-RISKEXEC", "8.2", "Executed risk assessments with dates, per system or per cycle", True),
    ("C8-TREATEXEC", "8.3", "Evidence treatments were implemented (tickets, configs, test results)", True),
    ("C8-IMPACTEXEC", "8.4", "Impact assessments conducted in operation, not only at design", True),
    ("C8-DEPLOY", "8.1", "Deployment approvals showing the gate was applied", True),
    ("C8-CHANGE", "8.1", "Change records for model, data or context changes", True),
    ("C9-MONITOR", "9.1", "Monitoring definitions and results (metrics, thresholds, review)", True),
    ("C9-AUDPROG", "9.2", "Internal audit programme covering the full AIMS over the cycle", True),
    ("C9-AUDREPORT", "9.2", "Internal audit reports with findings and independence evidence", True),
    ("C9-MGMTREVIEW", "9.3", "Management review minutes with decisions, owners and resources", True),
    ("C10-NC", "10.2", "Nonconformity log with correction and root cause", True),
    ("C10-CAPA", "10.2", "Corrective actions with verification of effectiveness", True),
    ("C10-IMPROVE", "10.1", "Continual-improvement backlog with status", False),
    ("A-SOA", "A.2–A.10", "SoA evidence pointer per included control, dated within the cycle", True),
    ("A-INCIDENT", "A.8.4", "Incident records and external communication log", True),
    ("A-SUPPLIER", "A.10.3", "Supplier due diligence files for Tier 1–2 AI suppliers", True),
    ("A-IMPACTREV", "A.5.3", "Impact assessments reviewed and signed off", True),
]


def evaluate(status: dict, requirements=None) -> dict:
    """Score evidence coverage per clause and list gaps."""
    requirements = requirements or REQUIREMENTS
    known = {r[0] for r in requirements}
    rows, findings = [], []

    for rid, clause, item, required in requirements:
        entry = status.get(rid) or {}
        state = str(entry.get("status") or "missing").strip().lower()
        if state not in VALID_STATUS:
            findings.append(f"{rid}: invalid status '{state}' (use done/partial/missing)")
            state = "missing"
        row = {
            "id": rid, "clause": clause, "item": item, "required": required,
            "status": state, "location": str(entry.get("location") or "").strip(),
            "owner": str(entry.get("owner") or "").strip(),
        }
        if state == "done" and not row["location"]:
            findings.append(f"{rid}: marked done with no evidence location")
        if state in ("done", "partial") and not row["owner"]:
            findings.append(f"{rid}: {state} with no named owner")
        rows.append(row)

    for rid in status:
        if rid not in known:
            findings.append(f"{rid}: unknown requirement id")

    clauses: dict[str, dict] = {}
    for r in rows:
        bucket = clauses.setdefault(r["clause"], {"total": 0, "score": 0.0, "items": 0})
        bucket["total"] += 1
        bucket["score"] += WEIGHT[r["status"]]
        bucket["items"] += 1
    for c in clauses.values():
        c["pct"] = round(100 * c["score"] / c["total"], 1) if c["total"] else 0.0

    required_rows = [r for r in rows if r["required"]]
    required_done = sum(1 for r in required_rows if r["status"] == "done")
    gaps = [r for r in required_rows if r["status"] != "done"]
    total_score = sum(WEIGHT[r["status"]] for r in rows)
    overall = round(100 * total_score / len(rows), 1) if rows else 0.0

    return {
        "rows": rows,
        "clauses": clauses,
        "overall_pct": overall,
        "required_total": len(required_rows),
        "required_done": required_done,
        "gaps": gaps,
        "findings": findings,
        "ready": not gaps and not findings,
    }


def _clause_key(clause: str):
    """Sort clauses numerically (4.1 < 9.3 < 10.2), Annex controls last."""
    nums = [int(x) for x in re.findall(r"\d+", clause)]
    if clause.startswith("A"):
        return (1, 0, nums)
    return (0, nums[0] if nums else 999, nums)


def to_markdown(result: dict) -> str:
    out = ["# ISO/IEC 42001 Audit Evidence Pack — Readiness", "",
           f"Overall coverage: **{result['overall_pct']}%** · "
           f"Required items complete: **{result['required_done']}/{result['required_total']}** · "
           f"Ready: **{'yes' if result['ready'] else 'no'}**", "",
           "## Coverage by clause", "", "| Clause | Items | Coverage |", "|---|---|---|"]
    for clause in sorted(result["clauses"], key=_clause_key):
        c = result["clauses"][clause]
        out.append(f"| {clause} | {c['items']} | {c['pct']}% |")
    out += ["", "## Gaps (required items not done)", ""]
    out += [f"- **{r['id']}** ({r['clause']}, {r['status']}): {r['item']}" for r in result["gaps"]] or ["- None."]
    out += ["", "## Evidence index", "",
            "| ID | Clause | Item | Status | Location | Owner |", "|---|---|---|---|---|---|"]
    for r in result["rows"]:
        out.append("| {} | {} | {} | {} | {} | {} |".format(
            r["id"], r["clause"], r["item"].replace("|", "/"), r["status"],
            r["location"] or "—", r["owner"] or "—"))
    out += ["", "## Structural findings", ""]
    out += [f"- {f}" for f in (result["findings"] or ["None."])]
    return "\n".join(out) + "\n"


def to_csv(result: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "clause", "item", "required", "status", "location", "owner"])
    for r in result["rows"]:
        w.writerow([r["id"], r["clause"], r["item"], r["required"], r["status"],
                    r["location"], r["owner"]])
    return buf.getvalue()


def self_test() -> int:
    fails: list[str] = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)

    complete = {rid: {"status": "done", "location": f"pack/{rid.lower()}.pdf", "owner": "Owner"}
                for rid, _, _, _ in REQUIREMENTS}
    ok = evaluate(complete)
    check(ok["ready"] is True, f"complete pack should be ready: {ok['findings'][:3]}")
    check(ok["overall_pct"] == 100.0, "full coverage is 100%")
    check(ok["required_done"] == ok["required_total"], "all required done")

    partial = dict(complete)
    partial["C6-SOA"] = {"status": "partial", "location": "draft"}
    partial["C9-AUDREPORT"] = {"status": "missing"}
    del partial["C7-AWARENESS"]
    partial["ZZ-1"] = {"status": "done"}

    bad = evaluate(partial)
    check(bad["ready"] is False, "gaps must block readiness")
    check(any(g["id"] == "C6-SOA" for g in bad["gaps"]), "partial required item is a gap")
    check(any(g["id"] == "C9-AUDREPORT" for g in bad["gaps"]), "missing required item is a gap")
    check(not any(g["id"] == "C7-AWARENESS" for g in bad["gaps"]), "optional item is not a hard gap")
    check(any("unknown requirement" in f for f in bad["findings"]), "unknown id reported")
    check(any("C6-SOA: partial with no named owner" in f for f in bad["findings"]),
          "partial item without owner flagged")

    no_loc = evaluate({**complete, "C5-POLICY": {"status": "done", "owner": "CEO"}})
    check(any("C5-POLICY: marked done with no evidence location" in f for f in no_loc["findings"]),
          "done without location flagged")

    invalid = evaluate({**complete, "C4-SCOPE": {"status": "finished"}})
    check(any("invalid status" in f for f in invalid["findings"]), "invalid status flagged")

    check(bad["clauses"]["9.2"]["pct"] == 50.0, "clause coverage maths")
    md = to_markdown(bad)
    check("Ready: **no**" in md and "## Evidence index" in md, "markdown rendering")
    check(to_csv(ok).startswith("id,clause,item"), "csv header")
    check(len(REQUIREMENTS) >= 25, "requirement catalogue should be substantive")

    if fails:
        print("SELF-TEST FAILED")
        for f in fails:
            print(" -", f)
        return 1
    print(f"self-test ok ({len(REQUIREMENTS)} requirements, 15 assertions)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build an ISO/IEC 42001 audit evidence pack report.")
    ap.add_argument("status", nargs="?", help="JSON status file")
    ap.add_argument("--format", choices=["markdown", "csv", "json"], default="markdown")
    ap.add_argument("-o", "--output")
    ap.add_argument("--requirements", action="store_true", help="print the requirement catalogue")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if args.requirements:
        for rid, clause, item, required in REQUIREMENTS:
            print(f"{rid:14} {clause:9} {'req ' if required else 'opt '} {item}")
        return 0
    if not args.status:
        ap.error("status file is required (or use --requirements / --self-test)")

    try:
        with open(args.status, encoding="utf-8") as fh:
            status = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2

    result = evaluate(status)
    text = {"markdown": to_markdown, "csv": to_csv,
            "json": lambda r: json.dumps(r, indent=2)}[args.format](result)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {args.output}")
    else:
        sys.stdout.write(text)
    return 0 if result["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
