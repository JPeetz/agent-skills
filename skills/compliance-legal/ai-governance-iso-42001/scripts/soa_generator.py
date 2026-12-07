#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""Generate and check an ISO/IEC 42001 Statement of Applicability (clause 6.1.3).

The SoA is normative output: every Annex A control must be declared included or
excluded, with justification, and included controls must point at evidence and an
owner. This tool ships a 38-control catalogue (9 objectives) and validates a
decisions file against it.

Decisions file:

    {
      "A.2.2": {"include": true, "justification": "Board-approved AI policy",
                "evidence": "GOV-POL-001 v3.2", "owner": "AI Governance Lead"},
      "A.4.6": {"include": false, "justification": "No GPU workloads in scope; cloud region report attached"},
      ...
    }

Usage:
    python3 soa_generator.py decisions.json
    python3 soa_generator.py decisions.json --format csv -o soa.csv
    python3 soa_generator.py --catalogue my_catalogue.json decisions.json
    python3 soa_generator.py --list
    python3 soa_generator.py --self-test

Numbering in the catalogue is condensed and must be verified against the licensed
text of ISO/IEC 42001:2023 you hold. This tool is not a certificate.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys

VERSION = "1.0.0"
MIN_JUSTIFICATION = 20

# (id, objective, title) — 38 controls across A.2–A.10.
CATALOGUE = [
    ("A.2.2", "A.2 Policies related to AI", "AI policy"),
    ("A.2.3", "A.2 Policies related to AI", "Alignment with other organizational policies"),
    ("A.2.4", "A.2 Policies related to AI", "Review of the AI policy"),
    ("A.3.2", "A.3 Internal organization", "AI roles and responsibilities"),
    ("A.3.3", "A.3 Internal organization", "Reporting of concerns"),
    ("A.4.2", "A.4 Resources for AI systems", "Resource documentation"),
    ("A.4.3", "A.4 Resources for AI systems", "Data resources"),
    ("A.4.4", "A.4 Resources for AI systems", "Tooling resources"),
    ("A.4.5", "A.4 Resources for AI systems", "System and computing resources"),
    ("A.4.6", "A.4 Resources for AI systems", "Environmental impact of AI systems"),
    ("A.5.2", "A.5 Assessing impacts of AI systems", "AI system impact assessment process"),
    ("A.5.3", "A.5 Assessing impacts of AI systems", "Documentation of AI system impact assessments"),
    ("A.5.4", "A.5 Assessing impacts of AI systems", "Impact on individuals or groups"),
    ("A.5.5", "A.5 Assessing impacts of AI systems", "Societal impacts of AI systems"),
    ("A.6.1.2", "A.6 AI system life cycle", "AI system development objectives"),
    ("A.6.1.3", "A.6 AI system life cycle", "AI system design"),
    ("A.6.1.4", "A.6 AI system life cycle", "AI system verification and validation"),
    ("A.6.1.5", "A.6 AI system life cycle", "AI system deployment"),
    ("A.6.1.6", "A.6 AI system life cycle", "AI system operation and monitoring"),
    ("A.6.1.7", "A.6 AI system life cycle", "AI system decommissioning"),
    ("A.6.2.2", "A.6 AI system life cycle", "Data management"),
    ("A.6.2.3", "A.6 AI system life cycle", "AI system input specification"),
    ("A.6.2.4", "A.6 AI system life cycle", "AI system technical documentation"),
    ("A.7.2", "A.7 Data for AI systems", "Data for development"),
    ("A.7.3", "A.7 Data for AI systems", "Data quality"),
    ("A.7.4", "A.7 Data for AI systems", "Data provenance"),
    ("A.7.5", "A.7 Data for AI systems", "Data preparation"),
    ("A.7.6", "A.7 Data for AI systems", "Data acquisition"),
    ("A.8.2", "A.8 Information for interested parties", "System documentation and information for users"),
    ("A.8.3", "A.8 Information for interested parties", "External reporting"),
    ("A.8.4", "A.8 Information for interested parties", "Communication of incidents"),
    ("A.8.5", "A.8 Information for interested parties", "Information for interested parties"),
    ("A.9.2", "A.9 Use of AI systems", "Processes for AI systems use"),
    ("A.9.3", "A.9 Use of AI systems", "Objectives for responsible use of AI systems"),
    ("A.9.4", "A.9 Use of AI systems", "Intended use of the AI system"),
    ("A.10.2", "A.10 Third-party and customer relationships", "Allocating responsibilities"),
    ("A.10.3", "A.10 Third-party and customer relationships", "Suppliers"),
    ("A.10.4", "A.10 Third-party and customer relationships", "Customers"),
]

EMPTY = {"", "n/a", "na", "none", "tbd", "-"}


def build(decisions: dict, catalogue=None) -> dict:
    """Merge decisions onto the catalogue and return rows plus findings."""
    catalogue = catalogue or CATALOGUE
    known = {cid for cid, _, _ in catalogue}
    rows, findings, unknown = [], [], []

    for cid, objective, title in catalogue:
        d = decisions.get(cid) or {}
        if cid not in decisions:
            findings.append(f"{cid}: not decided — every control must be included or excluded")
        include = d.get("include")
        if include is not None and not isinstance(include, bool):
            findings.append(f"{cid}: include must be true or false")
            include = None
        justification = str(d.get("justification") or "").strip()
        evidence = str(d.get("evidence") or "").strip()
        owner = str(d.get("owner") or "").strip()

        issues = []
        if include is False:
            if justification.lower() in EMPTY or len(justification) < MIN_JUSTIFICATION:
                issues.append(f"exclusion needs a justification of >= {MIN_JUSTIFICATION} chars")
        elif include is True:
            if not evidence or evidence.lower() in EMPTY:
                issues.append("included control has no evidence pointer")
            if not owner or owner.lower() in EMPTY:
                issues.append("included control has no named owner")
            if justification.lower() in EMPTY:
                issues.append("included control has no implementation note")
        rows.append({
            "id": cid, "objective": objective, "title": title,
            "include": include, "justification": justification,
            "evidence": evidence, "owner": owner, "issues": issues,
        })
        findings.extend(f"{cid}: {m}" for m in issues)

    for cid in decisions:
        if cid not in known:
            unknown.append(cid)
            findings.append(f"{cid}: not in the catalogue (typo, or a newer edition)")

    decided = [r for r in rows if r["include"] is not None]
    included = [r for r in rows if r["include"] is True]
    excluded = [r for r in rows if r["include"] is False]
    total = len(rows) or 1

    return {
        "rows": rows,
        "total": len(rows),
        "decided": len(decided),
        "included": len(included),
        "excluded": len(excluded),
        "coverage_pct": round(100 * len(decided) / total, 1),
        "unknown": unknown,
        "findings": findings,
        "ready": not findings,
    }


def to_markdown(result: dict, org: str = "") -> str:
    head = f"# Statement of Applicability{(' — ' + org) if org else ''}"
    out = [head, "", (
        f"{result['total']} controls; {result['included']} included; "
        f"{result['excluded']} excluded; {result['coverage_pct']}% decided."
    ), "", "| Control | Title | Incl. | Justification | Evidence | Owner |",
          "|---|---|---|---|---|---|"]
    for r in result["rows"]:
        inc = {True: "Yes", False: "No", None: "—"}[r["include"]]
        out.append("| {} | {} | {} | {} | {} | {} |".format(
            r["id"], r["title"], inc,
            (r["justification"] or "—").replace("|", "/"),
            r["evidence"] or "—", r["owner"] or "—"))
    out += ["", "## Findings", ""]
    out += [f"- {f}" for f in (result["findings"] or ["SoA is complete and consistent."])]
    out += ["", f"Ready for audit: **{'yes' if result['ready'] else 'no'}**"]
    return "\n".join(out) + "\n"


def to_csv(result: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "objective", "title", "include", "justification", "evidence", "owner", "issues"])
    for r in result["rows"]:
        w.writerow([r["id"], r["objective"], r["title"],
                    {True: "include", False: "exclude", None: ""}[r["include"]],
                    r["justification"], r["evidence"], r["owner"], ";".join(r["issues"])])
    return buf.getvalue()


def self_test() -> int:
    fails: list[str] = []

    def check(cond, msg):
        if not cond:
            fails.append(msg)

    check(len(CATALOGUE) == 38, f"catalogue should hold 38 controls, has {len(CATALOGUE)}")
    objectives = {o for _, o, _ in CATALOGUE}
    check(len(objectives) == 9, f"should be 9 objectives, found {len(objectives)}")
    check(len({c for c, _, _ in CATALOGUE}) == 38, "control ids must be unique")

    full = {cid: {"include": True, "justification": "Implemented and evidenced",
                  "evidence": "DOC-1", "owner": "Governance Lead"} for cid, _, _ in CATALOGUE}
    ok = build(full)
    check(ok["ready"] is True, f"complete SoA should be ready, findings: {ok['findings'][:3]}")
    check(ok["included"] == 38 and ok["coverage_pct"] == 100.0, "coverage maths")

    partial = dict(full)
    partial["A.4.6"] = {"include": False, "justification": "n/a"}
    partial["A.7.3"] = {"include": True, "justification": "Quality checks", "evidence": "", "owner": ""}
    partial.pop("A.9.3")
    partial["A.99.9"] = {"include": True, "justification": "x", "evidence": "y", "owner": "z"}

    bad = build(partial)
    joined = " ".join(bad["findings"])
    check(bad["ready"] is False, "incomplete SoA must not be ready")
    check("A.4.6: exclusion needs a justification" in joined, "short exclusion justification flagged")
    check("A.7.3: included control has no evidence pointer" in joined, "missing evidence flagged")
    check("A.7.3: included control has no named owner" in joined, "missing owner flagged")
    check("A.9.3: not decided" in joined, "undecided control flagged")
    check(bad["unknown"] == ["A.99.9"], "unknown control id reported")
    check(bad["excluded"] == 1 and bad["included"] == 36, "include/exclude counts")

    md = to_markdown(ok, "Northwind Credit")
    check(md.startswith("# Statement of Applicability — Northwind Credit"), "markdown title")
    check("| A.2.2 | AI policy | Yes |" in md, "markdown row rendering")
    check("Ready for audit: **yes**" in md, "readiness line")
    csv_out = to_csv(bad)
    check(csv_out.startswith("id,objective,title"), "csv header")
    check(",exclude," in csv_out, "csv exclusion marker")

    empty = build({})
    check(empty["coverage_pct"] == 0.0 and len(empty["findings"]) == 38, "empty decisions file")

    if fails:
        print("SELF-TEST FAILED")
        for f in fails:
            print(" -", f)
        return 1
    print(f"self-test ok ({len(CATALOGUE)} controls, 9 objectives, 15 assertions)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build an ISO/IEC 42001 Statement of Applicability.")
    ap.add_argument("decisions", nargs="?", help="JSON decisions file")
    ap.add_argument("--catalogue", help="JSON catalogue override: [{id, objective, title}]")
    ap.add_argument("--organisation", default="", help="organisation name for the heading")
    ap.add_argument("--format", choices=["markdown", "csv", "json"], default="markdown")
    ap.add_argument("-o", "--output")
    ap.add_argument("--list", action="store_true", help="print the catalogue and exit")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    catalogue = CATALOGUE
    if args.catalogue:
        try:
            with open(args.catalogue, encoding="utf-8") as fh:
                catalogue = [(c["id"], c.get("objective", ""), c.get("title", "")) for c in json.load(fh)]
        except (OSError, KeyError, json.JSONDecodeError) as exc:
            sys.stderr.write(f"error reading catalogue: {exc}\n")
            return 2

    if args.list:
        for cid, objective, title in catalogue:
            print(f"{cid:9} {objective:45} {title}")
        return 0

    if not args.decisions:
        ap.error("decisions file is required (or use --list / --self-test)")
    try:
        with open(args.decisions, encoding="utf-8") as fh:
            decisions = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2

    result = build(decisions, catalogue)
    text = {"markdown": lambda r: to_markdown(r, args.organisation), "csv": to_csv,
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
