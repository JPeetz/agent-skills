#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""Build and score an ISO/IEC 42001 AI risk register (clause 6.1.2 / 8.2).

Input is a JSON document:

    {
      "organisation": "Northwind Credit",
      "appetite": 12,
      "scale": 5,
      "risks": [
        {
          "id": "AIR-003",
          "system": "Underwriting assistant v2.1",
          "source": "model",
          "event": "Drift on SME cash-flow data under-scores a sector",
          "affected": "SME applicants",
          "controls": "None",
          "likelihood": 4, "impact": 4,
          "treatment": "mitigate",
          "actions": "Monthly PSI monitoring; quarterly retrain gate",
          "owner": "Head of Credit Risk",
          "annex_a": ["A.6.1.6", "A.7.3"],
          "residual_likelihood": 2, "residual_impact": 3,
          "status": "treated",
          "review": "2027-03-31"
        }
      ]
    }

Usage:
    python3 build_risk_register.py register.json
    python3 build_risk_register.py register.json --format csv -o register.csv
    python3 build_risk_register.py register.json --gaps
    python3 build_risk_register.py --self-test

This tool scores and audits a register. It is not legal advice, and a passing
gap report is not an audit opinion.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys

VERSION = "1.0.0"
BANDS = ((20, "critical"), (12, "high"), (6, "medium"), (0, "low"))
VALID_TREATMENT = {"avoid", "mitigate", "transfer", "accept"}
VALID_STATUS = {"open", "treated", "accepted", "closed"}
TRIVIAL_ACTIONS = {"monitor", "monitoring", "review", "ongoing", "tbd", "n/a", "-", ""}


def band_for(score: int) -> str:
    """Map a numeric score to a risk band (inclusive lower bounds)."""
    for floor, name in BANDS:
        if score >= floor:
            return name
    return "low"


def _int(value, field: str, scale: int):
    """Coerce a 0..scale integer, returning (value, error_or_None)."""
    if value is None:
        return None, f"missing {field}"
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None, f"{field} '{value}' is not an integer"
    if not 0 <= n <= scale:
        return None, f"{field} {n} outside 0..{scale}"
    return n, None


def normalise(risk: dict, scale: int = 5) -> dict:
    """Return a normalised risk row with scores, band and issue list."""
    issues: list[str] = []
    row = {
        "id": str(risk.get("id") or risk.get("risk_id") or "").strip(),
        "system": str(risk.get("system") or risk.get("ai_system") or "").strip(),
        "source": str(risk.get("source") or risk.get("risk_source") or "").strip(),
        "event": str(risk.get("event") or risk.get("risk_event") or "").strip(),
        "affected": str(risk.get("affected") or risk.get("affected_parties") or "").strip(),
        "controls": str(risk.get("controls") or risk.get("existing_controls") or "").strip(),
        "treatment": str(risk.get("treatment") or risk.get("treatment_option") or "").strip().lower(),
        "actions": str(risk.get("actions") or risk.get("treatment_actions") or "").strip(),
        "owner": str(risk.get("owner") or risk.get("risk_owner") or "").strip(),
        "annex_a": [str(x).strip() for x in (risk.get("annex_a") or risk.get("annex_a_refs") or [])],
        "status": str(risk.get("status") or "open").strip().lower(),
        "review": str(risk.get("review") or risk.get("next_review") or "").strip(),
    }

    if not row["id"]:
        issues.append("missing id")
    if not row["system"]:
        issues.append("missing system")
    if not row["event"]:
        issues.append("missing risk_event (write 'X happens, causing Y')")
    elif len(row["event"].split()) < 4:
        issues.append("risk_event is a noun phrase, not an event sentence")
    if not row["owner"]:
        issues.append("no named risk owner")
    if row["treatment"] not in VALID_TREATMENT:
        issues.append(f"treatment '{row['treatment']}' not in {sorted(VALID_TREATMENT)}")
    if row["status"] not in VALID_STATUS:
        issues.append(f"status '{row['status']}' not in {sorted(VALID_STATUS)}")
    if row["actions"].strip().lower() in TRIVIAL_ACTIONS:
        issues.append("treatment is a placeholder ('monitor'/'TBD'), not a control")
    if not row["annex_a"]:
        issues.append("no Annex A control mapped — treatment or SoA is incomplete")

    lik, err = _int(risk.get("likelihood"), "likelihood", scale)
    if err:
        issues.append(err)
    imp, err2 = _int(risk.get("impact"), "impact", scale)
    if err2:
        issues.append(err2)

    row["likelihood"], row["impact"] = lik, imp
    row["inherent"] = (lik * imp) if (lik is not None and imp is not None) else None
    row["inherent_band"] = band_for(row["inherent"]) if row["inherent"] is not None else "n/a"

    rl, e3 = _int(risk.get("residual_likelihood"), "residual_likelihood", scale)
    ri, e4 = _int(risk.get("residual_impact"), "residual_impact", scale)
    row["residual_likelihood"], row["residual_impact"] = rl, ri
    row["residual"] = (rl * ri) if (rl is not None and ri is not None) else None
    row["residual_band"] = band_for(row["residual"]) if row["residual"] is not None else "n/a"

    if row["residual"] is None:
        issues.append("no residual score — treatment cannot be shown to reduce risk")
    elif row["inherent"] is not None and row["residual"] > row["inherent"]:
        issues.append("residual exceeds inherent — controls were not scored before treatment")
    if row["residual_band"] in ("high", "critical") and row["status"] == "treated":
        issues.append("residual still high but marked treated — needs explicit acceptance")

    row["issues"] = issues
    return row


def evaluate(doc: dict) -> dict:
    """Score every risk and compute register-level findings."""
    scale = int(doc.get("scale") or 5)
    appetite = int(doc.get("appetite") or 12)
    rows = [normalise(r, scale) for r in (doc.get("risks") or [])]

    for r in rows:
        if r["inherent"] is not None and r["inherent"] >= appetite:
            r["above_appetite"] = True
            if r["status"] == "accepted" and not r["actions"]:
                r["issues"].append("accepted above appetite with no recorded justification")
        else:
            r["above_appetite"] = False

    ids = [r["id"] for r in rows if r["id"]]
    dupes = sorted({x for x in ids if ids.count(x) > 1})
    findings = []
    if not rows:
        findings.append("register is empty")
    if dupes:
        findings.append(f"duplicate risk ids: {', '.join(dupes)}")
    gaps = [r["id"] or "(unnamed)" for r in rows if r["issues"]]
    if gaps:
        findings.append(f"{len(gaps)} row(s) with issues: {', '.join(gaps)}")

    by_band: dict[str, int] = {}
    for r in rows:
        by_band[r["inherent_band"]] = by_band.get(r["inherent_band"], 0) + 1

    return {
        "organisation": doc.get("organisation", ""),
        "scale": scale,
        "appetite": appetite,
        "rows": rows,
        "counts": by_band,
        "above_appetite": sum(1 for r in rows if r["above_appetite"]),
        "findings": findings,
    }


def to_markdown(result: dict) -> str:
    out = [f"# AI Risk Register — {result['organisation'] or 'Unnamed organisation'}", ""]
    out.append(
        f"Scale 1–{result['scale']}; appetite threshold {result['appetite']}; "
        f"{len(result['rows'])} risk(s); {result['above_appetite']} above appetite."
    )
    out += ["", "| ID | System | Risk event | L×I | Inherent | Treatment | Annex A | Residual | Owner | Status |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    for r in result["rows"]:
        out.append(
            "| {id} | {system} | {event} | {l}×{i} | {inh} ({ib}) | {tr} | {aa} | {res} ({rb}) | {owner} | {st} |".format(
                id=r["id"] or "—", system=r["system"] or "—", event=r["event"] or "—",
                l=r["likelihood"] if r["likelihood"] is not None else "?",
                i=r["impact"] if r["impact"] is not None else "?",
                inh=r["inherent"] if r["inherent"] is not None else "—", ib=r["inherent_band"],
                tr=r["treatment"] or "—", aa=", ".join(r["annex_a"]) or "—",
                res=r["residual"] if r["residual"] is not None else "—", rb=r["residual_band"],
                owner=r["owner"] or "—", st=r["status"],
            )
        )
    out += ["", "## Findings", ""]
    out += [f"- {f}" for f in (result["findings"] or ["No structural findings."])]
    for r in result["rows"]:
        if r["issues"]:
            out.append(f"- **{r['id'] or '(unnamed)'}**: " + "; ".join(r["issues"]))
    return "\n".join(out) + "\n"


def to_csv(result: dict) -> str:
    buf = io.StringIO()
    cols = ["id", "system", "source", "event", "affected", "likelihood", "impact",
            "inherent", "inherent_band", "treatment", "actions", "annex_a", "owner",
            "residual_likelihood", "residual_impact", "residual", "residual_band",
            "status", "review", "above_appetite", "issues"]
    w = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in result["rows"]:
        row = dict(r)
        row["annex_a"] = ";".join(r["annex_a"])
        row["issues"] = ";".join(r["issues"])
        w.writerow(row)
    return buf.getvalue()


# ---------------------------------------------------------------- self-test --
FIXTURE = {
    "organisation": "Northwind Credit",
    "appetite": 12,
    "scale": 5,
    "risks": [
        {"id": "AIR-001", "system": "Underwriting v2", "event": "Model drift under-scores a sector",
         "likelihood": 4, "impact": 4, "treatment": "mitigate", "actions": "Monthly PSI monitoring",
         "owner": "Head of Credit Risk", "annex_a": ["A.6.1.6"], "residual_likelihood": 2,
         "residual_impact": 3, "status": "treated"},
        {"id": "AIR-002", "system": "HR screening", "event": "Bias excludes non-native speakers",
         "likelihood": 3, "impact": 5, "treatment": "monitor", "owner": "",
         "annex_a": [], "status": "open"},
        {"id": "AIR-003", "system": "Chatbot", "event": "Prompt injection leaks system prompt",
         "likelihood": 2, "impact": 2, "treatment": "accept", "actions": "Accepted, low impact",
         "owner": "CISO", "annex_a": ["A.6.1.4"], "residual_likelihood": 2,
         "residual_impact": 2, "status": "accepted"},
        {"id": "AIR-001", "system": "Dup", "event": "Duplicate identifier row",
         "likelihood": 1, "impact": 1, "treatment": "avoid", "actions": "Remove",
         "owner": "X", "annex_a": ["A.2.2"], "residual_likelihood": 1,
         "residual_impact": 1, "status": "closed"},
    ],
}


def self_test() -> int:
    """Exercise scoring, banding, gap detection and renderers."""
    failures: list[str] = []

    def check(cond, msg):
        if not cond:
            failures.append(msg)

    res = evaluate(FIXTURE)
    rows = {r["id"] + str(i): r for i, r in enumerate(res["rows"])}
    first = res["rows"][0]
    check(first["inherent"] == 16, "inherent score should be 16")
    check(first["inherent_band"] == "high", "16 should band as high")
    check(first["residual"] == 6, "residual should be 6")
    check(first["above_appetite"] is True, "16 >= 12 should be above appetite")
    check(first["issues"] == [], f"clean row should have no issues, got {first['issues']}")

    second = res["rows"][1]
    check(second["inherent"] == 15, "3x5 should be 15")
    check("no named risk owner" in second["issues"], "missing owner should be flagged")
    check(any("placeholder" in i for i in second["issues"]), "'monitor' should be flagged")
    check(any("Annex A" in i for i in second["issues"]), "missing control mapping flagged")
    check(any("residual" in i for i in second["issues"]), "missing residual flagged")

    third = res["rows"][2]
    check(third["above_appetite"] is False, "4 < 12 should not be above appetite")
    check(third["inherent_band"] == "low", "4 should band as low")

    check(any("duplicate" in f for f in res["findings"]), "duplicate ids should be reported")
    check(res["above_appetite"] == 2, "two rows above appetite")

    check(band_for(20) == "critical" and band_for(12) == "high", "band boundaries")
    check(band_for(6) == "medium" and band_for(5) == "low", "band lower boundaries")

    md = to_markdown(res)
    check("| AIR-001 |" in md and "## Findings" in md, "markdown renderer")
    csv_out = to_csv(res)
    check(csv_out.startswith("id,system,"), "csv header")
    check("A.6.1.6" in csv_out, "csv should carry annex refs")

    bad = evaluate({"risks": [{"id": "X", "likelihood": 9, "impact": "high"}]})
    check(any("outside" in i for i in bad["rows"][0]["issues"]), "out-of-range likelihood")
    check(any("not an integer" in i for i in bad["rows"][0]["issues"]), "non-integer impact")
    empty = evaluate({})
    check("register is empty" in empty["findings"], "empty register reported")

    if failures:
        print("SELF-TEST FAILED")
        for f in failures:
            print(" -", f)
        return 1
    print(f"self-test ok ({len(FIXTURE['risks'])} fixture risks, 12 assertions)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Score an ISO/IEC 42001 AI risk register.")
    ap.add_argument("register", nargs="?", help="JSON register file")
    ap.add_argument("--format", choices=["markdown", "csv", "json"], default="markdown")
    ap.add_argument("-o", "--output", help="write to file instead of stdout")
    ap.add_argument("--gaps", action="store_true", help="print only rows with issues")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.register:
        ap.error("register file is required (or use --self-test)")

    try:
        with open(args.register, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2

    result = evaluate(doc)
    if args.gaps:
        result = dict(result, rows=[r for r in result["rows"] if r["issues"]])

    text = {"markdown": to_markdown, "csv": to_csv,
            "json": lambda r: json.dumps(r, indent=2, default=str)}[args.format](result)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(text)
        print(f"wrote {args.output}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
