#!/usr/bin/env python3
"""Classify an AI system under the EU AI Act (Reg. (EU) 2024/1689, as amended
by Reg. (EU) 2026/1744).

Input: a JSON object describing the system (see --help / fixtures below).
Output: risk tier, effective role, applicable articles, deadlines, obligations,
warnings and escalation triggers.

This tool is a deterministic checklist engine. It does not exercise legal
judgement and is not legal advice.

Usage:
    python3 classify_ai_system.py system.json
    python3 classify_ai_system.py - < system.json
    python3 classify_ai_system.py --self-test
"""
from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy

VERSION = "1.0.0"

# --------------------------------------------------------------------------
# Regulatory constants
# --------------------------------------------------------------------------

D_PROHIBITED_ORIGINAL = "2025-02-02"
D_PROHIBITED_NEW = "2026-12-02"
D_GPAI = "2025-08-02"
D_GPAI_ENFORCEMENT = "2026-08-02"
D_ART50 = "2026-08-02"
D_MARKING_GRACE_END = "2026-12-02"
D_ANNEX_III = "2027-12-02"
D_ANNEX_I = "2028-08-02"
D_PUBLIC_AUTHORITY = "2030-08-02"

PROHIBITED = {
    "manipulative_techniques": ("5(1)(a)", "Subliminal, manipulative or deceptive techniques", D_PROHIBITED_ORIGINAL),
    "vulnerability_exploitation": ("5(1)(b)", "Exploiting age, disability or socio-economic vulnerability", D_PROHIBITED_ORIGINAL),
    "social_scoring": ("5(1)(c)", "Social scoring leading to detrimental or disproportionate treatment", D_PROHIBITED_ORIGINAL),
    "predictive_policing": ("5(1)(d)", "Predictive policing based solely on profiling or personality traits", D_PROHIBITED_ORIGINAL),
    "untargeted_facial_scraping": ("5(1)(e)", "Untargeted scraping of facial images to build recognition databases", D_PROHIBITED_ORIGINAL),
    "emotion_recognition_work_education": ("5(1)(f)", "Emotion recognition in the workplace or education", D_PROHIBITED_ORIGINAL),
    "biometric_categorisation_sensitive": ("5(1)(g)", "Biometric categorisation inferring sensitive attributes", D_PROHIBITED_ORIGINAL),
    "rbi_public_law_enforcement": ("5(1)(h)", "Real-time remote biometric identification in public spaces for law enforcement", D_PROHIBITED_ORIGINAL),
    "ncii_generation": ("5(1)(ba)", "AI-generated non-consensual intimate material", D_PROHIBITED_NEW),
    "csam_generation": ("5(1)(bb)", "AI-generated child sexual abuse material", D_PROHIBITED_NEW),
}

ANNEX_III = {
    "biometrics": "Biometrics (remote identification, categorisation, emotion recognition)",
    "critical_infrastructure": "Critical infrastructure safety components",
    "education": "Education and vocational training",
    "employment": "Employment, worker management and recruitment",
    "essential_services": "Access to essential private and public services",
    "law_enforcement": "Law enforcement",
    "migration": "Migration, asylum and border control",
    "justice": "Administration of justice and democratic processes",
}

ROLES = {"provider", "deployer", "importer", "distributor", "authorised_representative"}

HIGH_RISK_PROVIDER = [
    ("Art. 9", "Risk management system", "AIA-ART9", "high"),
    ("Art. 10", "Data governance and dataset quality", "AIA-ART10", "high"),
    ("Art. 11", "Technical documentation (Annex IV)", "AIA-ART11", "high"),
    ("Art. 12", "Record-keeping and automatic logging", "AIA-ART12", "high"),
    ("Art. 13", "Instructions for use", "AIA-ART13", "high"),
    ("Art. 14", "Human oversight by design", "AIA-ART14", "high"),
    ("Art. 15", "Accuracy, robustness and cybersecurity", "AIA-ART15", "high"),
    ("Art. 16", "Quality management system", "AIA-ART16", "high"),
    ("Art. 18", "Documentation retention (10 years)", "AIA-ART18", "medium"),
    ("Art. 19", "Log retention (at least 6 months)", "AIA-ART19", "medium"),
    ("Art. 20", "Corrective action and withdrawal", "AIA-ART20", "medium"),
    ("Art. 43", "Conformity assessment", "AIA-ART43", "high"),
    ("Art. 47", "EU declaration of conformity", "AIA-ART47", "high"),
    ("Art. 48", "CE marking", "AIA-ART48", "high"),
    ("Art. 49", "EU database registration", "AIA-ART49", "high"),
    ("Art. 72", "Post-market monitoring", "AIA-ART72", "medium"),
    ("Art. 73", "Serious incident reporting", "AIA-ART73", "high"),
]

HIGH_RISK_DEPLOYER = [
    ("Art. 26(1)", "Use in accordance with instructions", "AIA-ART26-1", "high"),
    ("Art. 26(2)", "Assign competent human oversight", "AIA-ART26-2", "high"),
    ("Art. 26(4)", "Monitor operation and inform provider", "AIA-ART26-4", "high"),
    ("Art. 26(6)", "Keep automatically generated logs (6 months)", "AIA-ART26-6", "medium"),
    ("Art. 26(7)", "Inform workers and their representatives", "AIA-ART26-7", "medium"),
    ("Art. 26(11)", "Inform affected persons", "AIA-ART26-11", "medium"),
    ("Art. 27", "Fundamental rights impact assessment (where applicable)", "AIA-ART27", "high"),
]

GPAI_BASE = [
    ("Art. 53(1)(a)", "Technical documentation (Annex XI)", "AIA-ART53-1A", "high"),
    ("Art. 53(1)(b)", "Downstream information (Annex XII)", "AIA-ART53-1B", "high"),
    ("Art. 53(1)(c)", "Copyright compliance policy", "AIA-ART53-1C", "high"),
    ("Art. 53(1)(d)", "Public training-content summary", "AIA-ART53-1D", "high"),
    ("Art. 54", "Union authorised representative (third-country providers)", "AIA-ART54", "medium"),
]

GPAI_SYSTEMIC = [
    ("Art. 55(1)(a)", "Model evaluation and adversarial testing", "AIA-ART55-1A", "high"),
    ("Art. 55(1)(b)", "Systemic-risk assessment and mitigation", "AIA-ART55-1B", "high"),
    ("Art. 55(1)(c)", "Serious incident tracking and reporting to the AI Office", "AIA-ART55-1C", "high"),
    ("Art. 55(1)(d)", "Adequate cybersecurity protection", "AIA-ART55-1D", "high"),
]

TIER_LABEL = {
    "prohibited": "PROHIBITED — Art. 5 practice",
    "high_risk": "HIGH-RISK — Annex I/III",
    "transparency": "LIMITED RISK — Art. 50 transparency",
    "gpai": "GPAI MODEL — Arts. 51-55",
    "minimal_risk": "MINIMAL RISK — no AI Act risk obligations beyond Art. 4",
}


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def _as_bool(value, default=False):
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(value)


def _as_list(value):
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() and value.strip().lower() not in {"none", "no", "n/a"} else []
    if isinstance(value, (list, tuple, set)):
        return [v for v in value if v]
    return [value]


def _normalise(doc: dict) -> dict:
    if not isinstance(doc, dict):
        raise ValueError("input must be a JSON object")
    d = deepcopy(doc)

    role = str(d.get("role", "provider")).strip().lower().replace("-", "_")
    aliases = {
        "vendor": "provider",
        "developer": "provider",
        "customer": "deployer",
        "user": "deployer",
        "reseller": "distributor",
        "authorized_representative": "authorised_representative",
    }
    role = aliases.get(role, role)
    if role not in ROLES:
        raise ValueError(f"unknown role '{role}'; expected one of {sorted(ROLES)}")

    annex = d.get("annex")
    if annex is not None:
        annex = str(annex).strip().upper()
        if annex in {"1", "I"}:
            annex = "I"
        elif annex in {"3", "III"}:
            annex = "III"
        elif annex in {"", "NONE", "NULL"}:
            annex = None
        else:
            raise ValueError("annex must be 'I', 'III' or null")

    area = d.get("annex_iii_area")
    if area is not None:
        area = str(area).strip().lower().replace("-", "_").replace(" ", "_")
        if area in {"", "none", "null"}:
            area = None
        elif area not in ANNEX_III:
            raise ValueError(f"unknown annex_iii_area '{area}'; expected one of {sorted(ANNEX_III)}")
    if area and annex is None:
        annex = "III"

    section = d.get("annex_i_section")
    if section is not None:
        section = str(section).strip().upper()
        if section not in {"A", "B"}:
            raise ValueError("annex_i_section must be 'A' or 'B'")
        if annex is None:
            annex = "I"

    practices = []
    for p in _as_list(d.get("prohibited_practices", d.get("prohibited"))):
        key = str(p).strip().lower().replace("-", "_").replace(" ", "_")
        if key in {"", "none", "no", "n/a"}:
            continue
        if key not in PROHIBITED:
            raise ValueError(
                f"unknown prohibited practice '{p}'; expected one of {sorted(PROHIBITED)}"
            )
        practices.append(key)

    flops = d.get("training_flops")
    if flops is not None:
        flops = float(flops)
        if flops < 0:
            raise ValueError("training_flops must be non-negative")

    return {
        "system_name": str(d.get("system_name") or d.get("name") or "unnamed system"),
        "role": role,
        "purpose": str(d.get("purpose") or d.get("intended_purpose") or ""),
        "prohibited_practices": practices,
        "annex": annex,
        "annex_iii_area": area,
        "annex_i_section": section,
        "derogation_claimed": _as_bool(d.get("derogation_claimed") or d.get("art_6_3_derogation")),
        "profiling": _as_bool(d.get("profiling")),
        "interacts": _as_bool(d.get("interacts_with_natural_persons")),
        "synthetic": _as_bool(d.get("generates_synthetic_content")),
        "deepfake": _as_bool(d.get("deepfake") or d.get("deepfake_generation")),
        "emotion": _as_bool(d.get("emotion_recognition")),
        "biometric_cat": _as_bool(d.get("biometric_categorisation")),
        "gpai_provider": _as_bool(d.get("gpai_provider") or d.get("is_gpai_model_provider")),
        "gpai_designated": _as_bool(d.get("gpai_systemic_designated")),
        "training_flops": flops,
        "own_branding": _as_bool(d.get("own_branding") or d.get("puts_name_or_trademark")),
        "substantial_modification": _as_bool(d.get("substantial_modification")),
        "purpose_change": _as_bool(d.get("intended_purpose_change") or d.get("purpose_change")),
        "public_authority": _as_bool(d.get("public_authority")),
    }


def _article(article, title, role, phase="applicable"):
    return {"article": article, "title": title, "applies_to": role, "phase": phase}


# --------------------------------------------------------------------------
# Core classification
# --------------------------------------------------------------------------

def classify(doc: dict) -> dict:
    s = _normalise(doc)
    warnings = []
    escalation = []
    articles = []
    obligations = []

    # -- Role reclassification (Art. 25) -----------------------------------
    reclass_reasons = []
    if s["own_branding"]:
        reclass_reasons.append("puts own name or trademark on the system (Art. 25(1)(a))")
    if s["substantial_modification"]:
        reclass_reasons.append("substantially modifies the system (Art. 25(1)(b))")
    if s["purpose_change"]:
        reclass_reasons.append("changes the intended purpose (Art. 25(1)(c))")

    effective_role = s["role"]
    reclassified = False
    if s["role"] in {"deployer", "importer", "distributor"} and reclass_reasons:
        effective_role = "provider"
        reclassified = True

    # -- Prohibited practices (Art. 5) -------------------------------------
    if s["prohibited_practices"]:
        for key in s["prohibited_practices"]:
            ref, label, since = PROHIBITED[key]
            articles.append(_article(f"Art. {ref}", label, "all operators", "prohibited"))
            obligations.append({
                "obligation_id": f"AIA-ART5-{ref.split('(')[1].rstrip(')').upper()}",
                "article": f"Art. {ref}",
                "owner_role": "general counsel",
                "title": f"Cease and remediate prohibited practice: {label}",
                "due": since,
                "priority": "critical",
            })
        escalation.append(
            "A prohibited practice under Art. 5 is flagged. Stop the use case and obtain "
            "counsel review before any further deployment, data collection or marketing."
        )
        return _result(
            s, effective_role, reclassified, reclass_reasons,
            tier="prohibited",
            articles=_dedupe_articles(articles),
            obligations=_dedupe_obligations(obligations),
            deadlines=[
                {"date": D_PROHIBITED_ORIGINAL, "label": "Art. 5 prohibitions applicable", "scope": "prohibited practices"},
                {"date": D_PROHIBITED_NEW, "label": "New synthetic-media prohibitions (5(1)(ba), 5(1)(bb))", "scope": "prohibited practices"},
            ],
            warnings=[
                "Prohibited practices cannot be remedied by transparency, consent, a DPIA or a "
                "conformity assessment. Art. 99(3) exposure: EUR 35m or 7% of worldwide turnover."
            ],
            escalation=escalation,
            gpai=_gpai_block(s),
            note="Classification stops at Art. 5: prohibition takes precedence over every other tier.",
        )

    # -- High-risk (Art. 6) -------------------------------------------------
    high_risk = False
    annex_route = None
    if s["annex"] == "I":
        high_risk = True
        annex_route = "Art. 6(1) + Annex I"
        section = s["annex_i_section"] or "A"
        if section == "A":
            articles.append(_article("Art. 6(1)", "High-risk: Annex I Section A product safety component", effective_role))
            deadline = D_ANNEX_I
        else:
            articles.append(_article("Art. 6(1)", "High-risk: Annex I Section B (narrow regime)", effective_role))
            articles.append(_article("Art. 60a", "Section B derogation and registration", "provider"))
            articles.extend([
                _article("Art. 102", "Amendments to Annex I Section B", "provider"),
                _article("Art. 103", "Amendments to Annex III", "provider"),
            ])
            deadline = D_ANNEX_I
            warnings.append(
                "Annex I Section B follows the narrow regime (Art. 6(1), Art. 60a, Arts. 102-112); "
                "do not assume the full Chapter III Sections 1-3 duty set applies."
            )
    elif s["annex"] == "III" or s["annex_iii_area"]:
        area = s["annex_iii_area"]
        if s["derogation_claimed"] and not s["profiling"]:
            high_risk = False
            annex_route = "Art. 6(2) + Annex III, Art. 6(3) derogation claimed"
            articles.append(_article("Art. 6(3)", "Derogation claimed: no significant risk of harm", effective_role))
            articles.append(_article("Art. 6(4)", "Documented assessment and Art. 49(2) registration", effective_role))
            obligations.append({
                "obligation_id": "AIA-ART6-4",
                "article": "Art. 6(4)",
                "owner_role": "compliance lead",
                "title": "Document the Art. 6(3) assessment and register the system under Art. 49(2)",
                "due": D_ANNEX_III,
                "priority": "high",
            })
            warnings.append(
                "Art. 6(3) derogation is claimed. It must be documented before placing on the market, "
                "registered under Art. 49(2), and reviewed if the system starts profiling."
            )
            escalation.append(
                "Art. 6(3) derogation is the basis for shipping an Annex III system; obtain counsel "
                "sign-off on the documented assessment."
            )
            deadline = D_ANNEX_III
        else:
            high_risk = True
            annex_route = "Art. 6(2) + Annex III"
            label = ANNEX_III.get(area, "Annex III listed use area")
            articles.append(_article(f"Art. 6(2) + Annex III({_area_index(area)})", f"High-risk use area: {label}", effective_role))
            if s["derogation_claimed"] and s["profiling"]:
                warnings.append(
                    "Art. 6(3) derogation does not apply: the system performs profiling of natural "
                    "persons, which is always high-risk (Art. 6(3), final sentence)."
                )
            if area in {"biometrics", "employment", "education", "essential_services"}:
                warnings.append(
                    f"Annex III area '{area}' carries a high enforcement priority and a "
                    "fundamental-rights impact profile; expect scrutiny of human oversight (Art. 14)."
                )
            deadline = D_ANNEX_III
    else:
        deadline = None

    if high_risk:
        set_ = HIGH_RISK_PROVIDER if effective_role == "provider" else HIGH_RISK_DEPLOYER
        for art, title, oid, prio in set_:
            articles.append(_article(art, title, effective_role))
            obligations.append({
                "obligation_id": oid,
                "article": art,
                "owner_role": effective_role,
                "title": title,
                "due": deadline or D_ANNEX_III,
                "priority": prio,
            })
        if effective_role == "provider":
            articles.append(_article("Art. 17", "Quality management system content", "provider"))
            articles.append(_article("Art. 22", "Union authorised representative (third-country providers)", "provider"))
        if effective_role == "importer":
            articles.append(_article("Art. 23", "Importer verification and documentation duties", "importer"))
        if effective_role == "distributor":
            articles.append(_article("Art. 24", "Distributor verification duties", "distributor"))
        if s["public_authority"]:
            warnings.append(
                "Public-authority deployment: Art. 27 FRIA is mandatory and the Art. 111 legacy "
                "window runs to 2 Aug 2030 for systems already in use."
            )

    # -- Art. 50 transparency ----------------------------------------------
    art50 = []
    if s["interacts"]:
        art50.append(("50(1)", "Inform natural persons that they are interacting with an AI system", "provider"))
    if s["synthetic"] and effective_role == "provider":
        art50.append(("50(2)", "Machine-readable marking of synthetic output", "provider"))
    if (s["emotion"] or s["biometric_cat"]) and effective_role == "deployer":
        art50.append(("50(3)", "Inform persons exposed to emotion recognition or biometric categorisation", "deployer"))
    if s["deepfake"] and effective_role == "deployer":
        art50.append(("50(4)", "Disclose deepfake and public-interest synthetic content", "deployer"))

    for ref, title, role in art50:
        articles.append(_article(f"Art. {ref}", title, role))
        obligations.append({
            "obligation_id": f"AIA-ART50-{ref.replace('(', '').replace(')', '')}",
            "article": f"Art. {ref}",
            "owner_role": role,
            "title": title,
            "due": D_ART50,
            "priority": "high",
        })

    if s["synthetic"] and effective_role != "provider":
        warnings.append(
            "Art. 50(2) marking is a provider duty. As a deployer you must obtain evidence of "
            "machine-readable marking from your upstream provider."
        )
    if s["deepfake"] and effective_role == "provider":
        warnings.append(
            "Deepfake disclosure under Art. 50(4) is a deployer duty; as provider you also owe "
            "machine-readable marking under Art. 50(2)."
        )

    # -- GPAI ---------------------------------------------------------------
    gpai = _gpai_block(s)
    if s["gpai_provider"]:
        articles.append(_article("Art. 51", "GPAI classification and systemic-risk presumption", "provider"))
        articles.append(_article("Art. 52", "Designation procedure and notification to the Commission", "provider"))
        for art, title, oid, prio in GPAI_BASE:
            articles.append(_article(art, title, "provider"))
            obligations.append({
                "obligation_id": oid, "article": art, "owner_role": "provider",
                "title": title, "due": D_GPAI, "priority": prio,
            })
        if gpai["systemic_risk"]:
            for art, title, oid, prio in GPAI_SYSTEMIC:
                articles.append(_article(art, title, "provider"))
                obligations.append({
                    "obligation_id": oid, "article": art, "owner_role": "provider",
                    "title": title, "due": D_GPAI, "priority": prio,
                })
            escalation.append(
                "Systemic-risk GPAI: Art. 55 adversarial testing and incident reporting to the AI "
                "Office require a documented protocol and named accountable owner."
            )
        if gpai["basis"] == "designated":
            warnings.append(
                "Commission designation under Art. 51(1)(b) applies regardless of training compute."
            )
        if gpai["basis"] == "threshold" and not gpai["systemic_risk"]:
            warnings.append(
                "Training compute does not exceed 10^25 FLOPs, but Annex XIII criteria can still "
                "capture the model; document the assessment."
            )
        warnings.append(
            "GPAI marking grandfathering ends 2 Dec 2026 for models placed on the market before "
            "2 Aug 2026 (Art. 50(2) read with Reg. (EU) 2026/1744)."
        )

    # -- Tier resolution ----------------------------------------------------
    if high_risk:
        tier = "high_risk"
    elif s["gpai_provider"]:
        tier = "gpai"
    elif art50:
        tier = "transparency"
    elif s["annex"] == "III" and s["derogation_claimed"] and not s["profiling"]:
        tier = "minimal_risk"
    else:
        tier = "minimal_risk"

    # Art. 4 applies to every operator, independent of risk tier.
    articles.append(_article("Art. 4", "AI literacy for staff operating or overseeing the system", "all operators"))
    obligations.append({
        "obligation_id": "AIA-ART4",
        "article": "Art. 4",
        "owner_role": "deployer",
        "title": "Role-appropriate AI literacy and training records",
        "due": D_PROHIBITED_ORIGINAL,
        "priority": "medium",
    })

    deadlines = _deadlines_for(s, tier, high_risk, gpai, bool(art50), annex_route)

    return _result(
        s, effective_role, reclassified, reclass_reasons,
        tier=tier,
        articles=_dedupe_articles(articles),
        obligations=_dedupe_obligations(obligations),
        deadlines=deadlines,
        warnings=warnings,
        escalation=escalation,
        gpai=gpai,
        annex_route=annex_route,
        note=_note_for(tier, annex_route),
    )


def _area_index(area):
    order = list(ANNEX_III)
    return order.index(area) + 1 if area in order else "?"


def _gpai_block(s):
    if not s["gpai_provider"]:
        return {"is_gpai_provider": False, "systemic_risk": False, "basis": None, "flops": s["training_flops"]}
    flops = s["training_flops"]
    if s["gpai_designated"]:
        basis = "designated"
        systemic = True
    elif flops is not None and flops > 1e25:
        basis = "threshold"
        systemic = True
    else:
        basis = "below_threshold" if flops is not None else "undetermined"
        systemic = False
    return {"is_gpai_provider": True, "systemic_risk": systemic, "basis": basis, "flops": flops}


def _deadlines_for(s, tier, high_risk, gpai, has_art50, annex_route):
    out = []
    if s["prohibited_practices"]:
        out.append({"date": D_PROHIBITED_ORIGINAL, "label": "Art. 5 prohibitions applicable", "scope": "prohibited practices"})
        out.append({"date": D_PROHIBITED_NEW, "label": "New synthetic-media prohibitions", "scope": "prohibited practices"})
        return out
    if gpai["is_gpai_provider"]:
        out.append({"date": D_GPAI, "label": "GPAI model obligations applicable (Arts. 51-55)", "scope": "GPAI provider"})
        out.append({"date": D_GPAI_ENFORCEMENT, "label": "GPAI enforcement and fines (Art. 101)", "scope": "GPAI provider"})
        out.append({"date": D_MARKING_GRACE_END, "label": "End of machine-readable marking grace period", "scope": "GPAI / synthetic media"})
    if has_art50:
        out.append({"date": D_ART50, "label": "Art. 50 transparency obligations applicable", "scope": "provider and deployer"})
    if high_risk:
        if annex_route and "Annex I" in annex_route:
            out.append({"date": D_ANNEX_I, "label": "Annex I high-risk regime applicable", "scope": "Annex I provider"})
        else:
            out.append({"date": D_ANNEX_III, "label": "Annex III high-risk regime applicable", "scope": "Annex III provider/deployer"})
    if s["public_authority"] and high_risk:
        out.append({"date": D_PUBLIC_AUTHORITY, "label": "Art. 111 legacy window ends for public authorities", "scope": "public authority"})
    if tier == "minimal_risk":
        out.append({"date": D_PROHIBITED_ORIGINAL, "label": "Art. 4 AI literacy obligation applicable", "scope": "all operators"})
    out.append({"date": D_ANNEX_III, "label": "Re-verify classification against current guidance", "scope": "all"})
    return sorted({d["date"]: d for d in out}.values(), key=lambda x: x["date"])


def _note_for(tier, annex_route):
    if tier == "high_risk":
        return f"High-risk via {annex_route}. Full Chapter III conformity regime applies on the tier deadline."
    if tier == "transparency":
        return "Art. 50 duties are live and independent of high-risk status; penalties from the general regime."
    if tier == "gpai":
        return "Model-level GPAI duties attach even where the downstream product is minimal-risk."
    if tier == "minimal_risk":
        return "No Chapter III obligations on the facts provided; Art. 4 and Art. 5 screening still apply."
    return ""


def _dedupe_articles(items):
    seen, out = set(), []
    for a in items:
        key = (a["article"], a["applies_to"])
        if key not in seen:
            seen.add(key)
            out.append(a)
    return sorted(out, key=lambda a: a["article"])


def _dedupe_obligations(items):
    seen, out = set(), []
    for o in items:
        if o["obligation_id"] not in seen:
            seen.add(o["obligation_id"])
            out.append(o)
    return sorted(out, key=lambda o: (o["due"], o["article"]))


def _result(s, role, reclassified, reasons, tier, articles, obligations, deadlines, warnings, escalation, gpai, note, annex_route=None):
    return {
        "tool": "classify_ai_system",
        "version": VERSION,
        "regulatory_baseline": "Reg. (EU) 2024/1689 as amended by Reg. (EU) 2026/1744",
        "system_name": s["system_name"],
        "input_role": s["role"],
        "effective_role": role,
        "role_reclassification": {
            "reclassified": reclassified,
            "reasons": reasons,
            "article": "Art. 25" if reclassified else None,
        },
        "risk_tier": tier,
        "risk_tier_label": TIER_LABEL[tier],
        "annex_route": annex_route,
        "gpai": gpai,
        "applicable_articles": articles,
        "obligations": obligations,
        "deadlines": deadlines,
        "warnings": warnings,
        "escalation": escalation,
        "note": note,
        "disclaimer": (
            "Procedural assessment only. Not legal advice. Classification, Art. 6(3) derogation "
            "and incident decisions require review by qualified counsel."
        ),
        "as_of": "2026-11-30",
    }


# --------------------------------------------------------------------------
# Self-test fixtures
# --------------------------------------------------------------------------

FIXTURES = [
    {
        "name": "prohibited social scoring",
        "input": {
            "system_name": "Citizen Trust Index",
            "role": "provider",
            "purpose": "Score citizens on social behaviour to allocate municipal benefits",
            "prohibited_practices": ["social_scoring"],
        },
        "expect": {"risk_tier": "prohibited", "article_contains": "Art. 5(1)(c)", "deadline": D_PROHIBITED_ORIGINAL},
    },
    {
        "name": "high-risk recruitment screening (Annex III)",
        "input": {
            "system_name": "CV Ranker",
            "role": "provider",
            "purpose": "Rank job applicants and recommend shortlists",
            "annex_iii_area": "employment",
            "profiling": True,
        },
        "expect": {"risk_tier": "high_risk", "article_contains": "Art. 6(2)", "deadline": D_ANNEX_III, "obligation": "AIA-ART9"},
    },
    {
        "name": "Annex I medical device component",
        "input": {
            "system_name": "Sepsis Alert",
            "role": "provider",
            "annex": "I",
            "annex_i_section": "A",
            "purpose": "Safety component of a CE-marked medical device",
        },
        "expect": {"risk_tier": "high_risk", "deadline": D_ANNEX_I, "article_contains": "Art. 6(1)"},
    },
    {
        "name": "GPAI systemic risk above 10^25 FLOPs",
        "input": {
            "system_name": "Frontier-1",
            "role": "provider",
            "gpai_provider": True,
            "training_flops": 3.2e25,
        },
        "expect": {"risk_tier": "gpai", "systemic": True, "obligation": "AIA-ART55-1A", "deadline": D_GPAI},
    },
    {
        "name": "GPAI below threshold",
        "input": {
            "system_name": "SmallLM",
            "role": "provider",
            "gpai_provider": True,
            "training_flops": 1e24,
        },
        "expect": {"risk_tier": "gpai", "systemic": False, "obligation": "AIA-ART53-1A", "not_obligation": "AIA-ART55-1A"},
    },
    {
        "name": "chatbot transparency only",
        "input": {
            "system_name": "Support Bot",
            "role": "provider",
            "interacts_with_natural_persons": True,
        },
        "expect": {"risk_tier": "transparency", "article_contains": "Art. 50(1)", "deadline": D_ART50},
    },
    {
        "name": "deepfake deployer",
        "input": {
            "system_name": "Campaign Video Studio",
            "role": "deployer",
            "deepfake": True,
            "generates_synthetic_content": True,
        },
        "expect": {"risk_tier": "transparency", "article_contains": "Art. 50(4)"},
    },
    {
        "name": "minimal risk spam filter",
        "input": {
            "system_name": "MailGuard",
            "role": "deployer",
            "purpose": "Classify incoming email as spam",
        },
        "expect": {"risk_tier": "minimal_risk", "obligation": "AIA-ART4"},
    },
    {
        "name": "Art. 25 reclassification by rebranding",
        "input": {
            "system_name": "White-label Scorer",
            "role": "distributor",
            "own_branding": True,
            "annex_iii_area": "essential_services",
        },
        "expect": {"risk_tier": "high_risk", "effective_role": "provider", "reclassified": True},
    },
    {
        "name": "derogation claimed without profiling",
        "input": {
            "system_name": "Document Triage",
            "role": "provider",
            "annex_iii_area": "justice",
            "derogation_claimed": True,
            "profiling": False,
        },
        "expect": {"risk_tier": "minimal_risk", "obligation": "AIA-ART6-4"},
    },
    {
        "name": "derogation invalid because profiling",
        "input": {
            "system_name": "Risk Profiler",
            "role": "provider",
            "annex_iii_area": "law_enforcement",
            "derogation_claimed": True,
            "profiling": True,
        },
        "expect": {"risk_tier": "high_risk"},
    },
    {
        "name": "Annex I Section B narrow regime",
        "input": {
            "system_name": "Press Guard",
            "role": "provider",
            "annex": "I",
            "annex_i_section": "B",
        },
        "expect": {"risk_tier": "high_risk", "article_contains": "Art. 60a"},
    },
]


def self_test(verbose=True):
    failures = []

    def check(name, cond, msg):
        if not cond:
            failures.append(f"{name}: {msg}")

    for fx in FIXTURES:
        try:
            out = classify(fx["input"])
        except Exception as exc:  # noqa: BLE001
            failures.append(f"{fx['name']}: raised {exc!r}")
            continue
        exp = fx["expect"]
        arts = [a["article"] for a in out["applicable_articles"]]
        oids = [o["obligation_id"] for o in out["obligations"]]
        dates = [d["date"] for d in out["deadlines"]]

        if "risk_tier" in exp:
            check(fx["name"], out["risk_tier"] == exp["risk_tier"], f"tier {out['risk_tier']} != {exp['risk_tier']}")
        if "effective_role" in exp:
            check(fx["name"], out["effective_role"] == exp["effective_role"], f"role {out['effective_role']}")
        if "reclassified" in exp:
            check(fx["name"], out["role_reclassification"]["reclassified"] is exp["reclassified"], "reclassification flag")
        if "article_contains" in exp:
            check(fx["name"], any(exp["article_contains"] in a for a in arts), f"missing article {exp['article_contains']} in {arts}")
        if "deadline" in exp:
            check(fx["name"], exp["deadline"] in dates, f"missing deadline {exp['deadline']} in {dates}")
        if "obligation" in exp:
            check(fx["name"], exp["obligation"] in oids, f"missing obligation {exp['obligation']}")
        if "not_obligation" in exp:
            check(fx["name"], exp["not_obligation"] not in oids, f"unexpected obligation {exp['not_obligation']}")
        if "systemic" in exp:
            check(fx["name"], out["gpai"]["systemic_risk"] is exp["systemic"], f"systemic {out['gpai']}")

        if verbose:
            status = "ok" if out["risk_tier"] == exp.get("risk_tier", out["risk_tier"]) else "?"
            print(f"  [{status}] {fx['name']:<45} tier={out['risk_tier']:<13} role={out['effective_role']:<9} articles={len(arts)} deadlines={len(dates)}")

    # Negative tests: invalid input must raise.
    for bad, label in [
        ({"role": "overlord"}, "unknown role"),
        ({"annex_iii_area": "marketing"}, "unknown annex area"),
        ({"prohibited_practices": ["vibes"]}, "unknown prohibited practice"),
    ]:
        try:
            classify(bad)
            failures.append(f"negative ({label}): did not raise")
        except ValueError:
            pass

    # Invariant: obligations are unique and deadline-sorted.
    for fx in FIXTURES:
        out = classify(fx["input"])
        oids = [o["obligation_id"] for o in out["obligations"]]
        if len(oids) != len(set(oids)):
            failures.append(f"{fx['name']}: duplicate obligation ids")
        dues = [o["due"] for o in out["obligations"]]
        if dues != sorted(dues):
            failures.append(f"{fx['name']}: obligations not deadline-sorted")
        if out["deadlines"] != sorted(out["deadlines"], key=lambda d: d["date"]):
            failures.append(f"{fx['name']}: deadlines not sorted")

    if failures:
        print("\nSELF-TEST FAILED")
        for f in failures:
            print(f"  - {f}")
        return 1
    print(f"\nSELF-TEST PASSED: {len(FIXTURES)} fixtures, 3 negative cases, 3 invariants.")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Classify an AI system under the EU AI Act (Reg. (EU) 2024/1689 as amended by Reg. (EU) 2026/1744)."
    )
    ap.add_argument("input", nargs="?", help="JSON file, or '-' for stdin")
    ap.add_argument("--self-test", action="store_true", help="run the fixture suite")
    ap.add_argument("--compact", action="store_true", help="single-line JSON output")
    ap.add_argument("--output", "-o", help="write JSON to this path")
    ap.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    ns = ap.parse_args(argv)

    if ns.self_test:
        print("Running EU AI Act classifier self-test")
        return self_test()

    if not ns.input:
        ap.print_help()
        return 2

    try:
        if ns.input == "-":
            doc = json.load(sys.stdin)
        else:
            with open(ns.input, encoding="utf-8") as fh:
                doc = json.load(fh)
    except FileNotFoundError:
        print(f"error: file not found: {ns.input}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON: {exc}", file=sys.stderr)
        return 2

    try:
        result = classify(doc)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    text = json.dumps(result, indent=None if ns.compact else 2, ensure_ascii=False)
    if ns.output:
        with open(ns.output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"wrote {ns.output}")
    else:
        print(text)

    # Non-zero exit only for prohibited practices: a deliberate fail-loud signal.
    return 3 if result["risk_tier"] == "prohibited" else 0


if __name__ == "__main__":
    sys.exit(main())
