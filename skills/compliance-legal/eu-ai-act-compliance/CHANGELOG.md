# Changelog

All notable changes to the `eu-ai-act-compliance` skill are documented in this
file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] — 2026-11-30

### Added

- **Initial release.** A regulatory-grade EU AI Act classification and
  obligation-tracking skill for providers, deployers, importers, distributors
  and authorised representatives.
- **Regulatory baseline:** Regulation (EU) 2024/1689 as amended by Regulation
  (EU) 2026/1744 (Digital Omnibus on AI, in force 27 July 2026).
- **Role taxonomy:** provider / deployer / importer / distributor / authorised
  representative, with Art. 25 reclassification analysis (own branding,
  substantial modification, intended-purpose change) and third-country
  representative duties (Art. 22).
- **Prohibited-practice screen (Art. 5):** all ten practices, including the two
  synthetic-media prohibitions added by the 2026 Omnibus (Art. 5(1)(ba) and
  (bb), applicable 2 December 2026), with screening procedure and penalty
  exposure.
- **High-risk analysis:** Art. 6(1)/Annex I (including the Section A vs
  Section B split) and Art. 6(2)/Annex III (all eight areas), the Art. 6(3)
  derogation with its four conditions and the profiling carve-out, and the
  Art. 6(4)/Art. 49(2) documentation duty.
- **Article 50 transparency:** paragraph-by-paragraph treatment of 50(1)–50(7),
  including the provider/deployer split, the deepfake disclosure rule, and the
  machine-readable marking grace period ending 2 December 2026.
- **GPAI requirements:** Arts. 51–56, the 10^25 FLOP systemic-risk presumption,
  the Art. 52 two-week notification, Annex XI/XII documentation, the
  open-source exemption limits, and Art. 55 systemic-risk duties.
- **Deadline matrix:** post-Omnibus dates — Annex III to 2 December 2027,
  Annex I to 2 August 2028 — alongside the live dates for Art. 5 (2 February
  2025), GPAI (2 August 2025), Art. 50 and GPAI enforcement (2 August 2026),
  and the 2 December 2026 marking deadline.
- **Evidence and owner mapping:** RACI by obligation family, an evidence
  register schema, and a review-trigger list.
- **Cross-reference to `privacy-compliance`:** DPIA vs FRIA, Art. 22 GDPR vs
  Art. 14 AI Act, Art. 73 vs Art. 33 clocks, and vendor-term overlaps.
- **Explicit escalation boundary:** twelve triggers requiring qualified
  counsel, a list of what the skill will not do, and a mandatory output
  disclaimer.
- **Twenty anti-patterns** covering role misclassification, Omnibus
  misreading, Art. 50 shortcuts, GPAI and FRIA gaps, and evidence failures.
- **`scripts/classify_ai_system.py`:** JSON system description → risk tier,
  effective role, applicable articles, obligations, deadlines, warnings and
  escalation triggers. Self-test covers 12 fixtures (prohibited, Annex III,
  Annex I A/B, GPAI above/below threshold, transparency, minimal risk,
  Art. 25 reclassification, both derogation outcomes), 3 negative input cases,
  and 3 invariants.
- **`scripts/obligation_tracker.py`:** deadline-sorted obligation matrix with
  owners, evidence, status, overdue/due-soon flags, markdown/CSV/JSON output,
  `--classify` integration, and a `--gate` CI mode. Self-test covers row
  expansion, sort order, boundary dates, overrides, renderer output, and four
  negative cases.
- **`evals/evals.json`:** six evaluation cases — five positive (prohibited
  social scoring, Annex III recruitment with rebranding, GPAI above threshold,
  Art. 50 chatbot and image generation, post-Omnibus deadline planning) and one
  near-miss negative (GDPR DSAR with no AI system).
- **`references/eu-ai-act-reference.md`:** 600-line extended reference covering
  scope, definitions, Annex I and III detail, Article 50, GPAI annexes,
  penalties, governance, deadline table, interplay with GDPR and sectoral law,
  standards, enforcement posture, worked classifications, and a glossary.
- **`LICENSE`:** MIT.
- **`CHANGELOG.md`:** this file.

### Changed

- N/A (initial release)

### Deprecated

- N/A (initial release)

### Removed

- N/A (initial release)

### Fixed

- N/A (initial release)

### Security

- Skill outputs must not contain personal data, customer identifiers, or
  unreleased model weights; the classifier and tracker operate on system
  descriptions only.
- Mandatory disclaimer on every deliverable; no output may be presented as a
  legal opinion or a conformity certificate.

---

## Comparison with `privacy-compliance`

| Aspect | `privacy-compliance` | `eu-ai-act-compliance` |
|---|---|---|
| Primary instrument | GDPR, CCPA/CPRA, HIPAA, LGPD | AI Act (Reg. 2024/1689 as amended) |
| AI Act coverage | One workflow, requirements overview | Full classification, Art. 5/6/50, GPAI, deadlines |
| Role analysis | Controller/processor | Provider/deployer/importer/distributor, Art. 25 |
| Risk tiers | N/A | Prohibited / high-risk / transparency / GPAI / minimal |
| Deadline engine | N/A | Article 113 matrix as amended by 2026/1744 |
| Obligation register | N/A | Deadline-sorted matrix with evidence and owners |
| Scripts | `validate_skill.py` | Classifier + obligation tracker, both self-testing |
| Evaluation cases | 10 | 6 |
| Escalation boundary | 8 rules | 12 triggers plus a "will not do" list |

The two skills are designed to be used together: `privacy-compliance` for the
data-protection workstream (DPIA, lawful basis, DSAR, transfers) and this skill
for the AI-specific workstream (classification, conformity, FRIA, GPAI,
transparency). Where both apply, run linked assessments over one evidence base.

---

## Updating this skill

Re-verify against EUR-Lex when any of the following occurs:

- a new amending regulation or delegated act changes a date or Annex;
- the Commission publishes harmonised standards or updates the Art. 6(5)
  guidelines;
- the AI Office updates the GPAI code of practice or the training-content
  summary template;
- the first prohibition, Art. 50, or GPAI enforcement decision is published;
- the 10^25 FLOP threshold is revised.

Update the constants at the top of `scripts/classify_ai_system.py`, the
`TIER_DEADLINE` map in `scripts/obligation_tracker.py`, the deadline matrix in
`SKILL.md`, and `references/eu-ai-act-reference.md` in the same change, then
re-run both self-tests.
