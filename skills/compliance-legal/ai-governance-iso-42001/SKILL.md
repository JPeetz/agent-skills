---
name: ai-governance-iso-42001
description: "Stand up an AI management system against ISO/IEC 42001 — risk register, AI policy set, impact assessments, supplier controls, and audit evidence packs."
version: 1.0.0
author: Skill Foundry
license: MIT
category: compliance-legal
tags: [iso-42001, ai-governance, compliance, risk-management, audit, ai-management]
platforms: [claude-code, codex, cursor, gemini-cli, openclaw, copilot, windsurf]
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags: [iso-42001, ai-governance, compliance, audit]
---

# AI Governance — ISO/IEC 42001

> **Not legal advice, and not a certificate.** This skill builds the artefacts an
> auditor will ask for. It does not certify an organisation, does not reproduce
> the licensed text of ISO/IEC 42001:2023, and does not replace an accredited
> certification body or qualified counsel.

**Standard:** ISO/IEC 42001:2023, *Information technology — Artificial intelligence —
Management system* (December 2023). Certifiable; Annex A is normative, Annexes B–D
informative. **Companions:** ISO/IEC 22989 (terminology), 23053 (ML framework),
23894 (AI risk management), 42005 (impact assessment), 42006 (certification bodies).

---

## 1. Overview

ISO/IEC 42001 is an **AI management system (AIMS)** standard. It does not say what your AI may do;
it says how to run an organisation that can prove it governs AI deliberately. Clauses 4–10 use the
ISO Harmonized Structure, so an organisation certified to ISO 9001 or 27001 reuses its document
control, internal audit, management review and corrective-action machinery unchanged.

What makes 42001 distinct is the **impact assessment** (6.1.4, 8.4, A.5). ISO 27001 asks "what can
hurt us?"; 42001 asks that *and* "what can our AI do to people and society?". Those are two
registers with two owners, and merging them is the most common reason a 42001 audit fails.

Four artefacts decide the outcome:

1. **Scope statement** (4.3) naming entities, systems, sites and boundaries — not "all AI".
2. **AI risk register** (6.1.2/8.2) with a written methodology, scoring and treatments traced to Annex A.
3. **Statement of Applicability** (6.1.3) covering all 38 Annex A controls with include/exclude justification.
4. **Evidence** that each claimed control operates — dated, owned, reproducible, not written the week before.

### When to use

- Preparing for 42001 certification (Stage 1 or 2) or answering a customer/insurer questionnaire that cites it.
- Building an AI governance function and needing the artefact set, not a maturity model.
- Mapping an existing ISO 27001 or 9001 system onto AI.
- Responding to a finding ("AI policy but no risk assessment"), onboarding a model provider or AI SaaS vendor under A.10, or reconciling 42001 with the EU AI Act, NIST AI RMF or a sector regulator.

Do **not** use it to draft a legal instrument, to certify anything, or as a substitute for reading
the licensed standard. This skill gives structure, methods and evidence design, not clause wording.

---

## 2. ISO 42001 Framework

| Clause | Title | Artefact | Owner |
|---|---|---|---|
| 4 | Context of the organization | Scope statement, interested-party register, context analysis | AI governance lead |
| 5 | Leadership | Signed AI policy, role assignment | CEO / board |
| 6 | Planning | Risk assessment, treatment plan + SoA, impact assessments, AI objectives | AI governance lead |
| 7 | Support | Competence matrix, awareness and communication plans, document control | HR + governance |
| 8 | Operation | Executed assessments, implemented treatments, controlled change | Product + ML leads |
| 9 | Performance evaluation | Monitoring results, internal audit reports, management review minutes | Internal audit |
| 10 | Improvement | Nonconformity log, corrective actions, improvement backlog | Quality / governance |

### Annex A — 38 controls in 9 objectives

| Objective | Theme | What the auditor looks for |
|---|---|---|
| A.2 | Policies related to AI (3) | Approved, published policy, aligned with other policies, reviewed on a stated cycle |
| A.3 | Internal organization (2) | Named AI roles with authority; a protected channel for reporting concerns |
| A.4 | Resources for AI systems (5) | Documented data, tooling, compute and environmental-impact decisions |
| A.5 | Assessing impacts (4) | Repeatable impact-assessment process per system, individuals and society |
| A.6 | AI system life cycle (9) | Design, V&V, deployment, operation/monitoring, decommissioning, documentation, event records |
| A.7 | Data for AI systems (5) | Quality, provenance, preparation and acquisition records per dataset |
| A.8 | Information for interested parties (4) | User-facing documentation, external reporting, incident communication |
| A.9 | Use of AI systems (3) | Use processes, responsible-use objectives, intended-use constraints honoured |
| A.10 | Third-party and customer relationships (3) | Responsibility allocation, supplier due diligence, customer obligations |

Control numbering varies in the licensed text; treat this as the audit map and verify numbers
against the standard you hold. `scripts/soa_generator.py` ships the same catalogue and accepts
`--catalogue` to override it.

**Annex B** gives implementation guidance per control — use it when a control is included but you cannot describe how it operates. **Annex C** lists potential objectives and AI risk sources, the best prompt list for a risk register, but informative, so cite it as a source rather than a requirement. **Annex D** covers use across domains and sectors.

42001 is a management system; the EU AI Act is product law. Certification confers **no** AI Act conformity, CE marking or presumption of compliance, though it produces most of the governance evidence a high-risk provider needs.

---

## 3. Risk Register Design

Two registers, never one.

| Register | Question | Addressee | Clause |
|---|---|---|---|
| **AI risk register** | What could stop us achieving AI objectives? | Board, risk committee | 6.1.2, 8.2 |
| **Impact register** | What does this system do to individuals, groups, society? | Affected people, ethics review, regulator | 6.1.4, 8.4 |

An organisational risk ("we cannot retrain staff fast enough") belongs in the first. "The screening
model excludes non-native speakers" belongs in the second, and may generate its own organisational
risk rows.

### Methodology content (6.1.2) — write before scoring

The auditor reads the methodology first. It must state: **risk criteria** and the
objectives they serve; **likelihood and impact scales**, each level defined in
words not just 1–5; one **scoring rule** (multiplication, matrix, or max) applied
consistently; **appetite thresholds** above which treatment is mandatory;
**assessment frequency** plus event triggers; and **who assesses, who approves,
who accepts residual risk**.

### Minimum row fields

`risk_id` · `ai_system` (name + version) · `risk_source` (Annex C category) · `risk_event` ("X happens, causing Y") · `affected_parties` · `existing_controls` with evidence reference · `likelihood` and `impact` (1–5) · `inherent_score` (computed) · `treatment_option` (avoid/mitigate/transfer/accept) · `treatment_actions` with owner and due date · `annex_a_refs` (e.g. `A.7.3, A.6.1.4`) · residual likelihood, impact and score · `risk_owner` · `status` · `last_reviewed`, `next_review`.

### Scoring discipline

- Anchor each level to consequences: "4 = regulatory enforcement action or loss of a material customer" is usable; "4 = high" is not.
- Score inherent **before** controls and residual **after**; a register with only residual scores cannot show that treatment changed anything.
- Reject "monitor" as a treatment: if monitoring is the control, name the signal, threshold and responder. Every row above appetite cites at least one Annex A control; a row without one means the treatment is missing or the SoA is incomplete — both are findings.

**Review triggers:** new system or major version; new or materially changed
training data; new deployment context, country or population; new vendor or
subprocessor; provider change including silent version drift; regulatory change;
serious incident; audit finding; expiry of review date.

---

## 4. AI Policy Set

One policy is not a policy set. 5.2 requires the **AI policy**; A.2.3 requires alignment with other
organisational policies; A.2.4 requires review.

| Document | Purpose | Approver | Review |
|---|---|---|---|
| **AI policy** (5.2) | Objectives, principles, appetite, scope, accountability, consequences | Board / CEO | Annual + material change |
| **Responsible AI statement** | Values and prohibited uses | Board | Annual |
| **Acceptable use of AI** | Approved tools, prohibited data, disclosure, shadow-AI ban | CISO + HR | Semi-annual |
| **AI data governance** | Provenance, quality, licensing, personal data, retention, synthetic data | Head of Data | Annual |
| **AI system life cycle** | Gates from intake to decommissioning, V&V thresholds, documentation duties | CTO | Annual |
| **Human oversight** | Where a human must decide, competence, override, escalation | Product + compliance | Annual |
| **Third-party AI** | Due diligence, contract clauses, model cards, exit | Procurement + legal | Annual |
| **AI incident response** | Severity, clocks, internal and external notification paths | CISO | Semi-annual |
| **Competence and awareness** | Role-based training, records, refresh | HR | Annual |

### Policy content checklist

1. **Scope** — entities, systems, geographies covered.
2. **Objectives** — measurable, linked to 6.2 ("100% of in-scope systems have an impact assessment before go-live").
3. **Principles** — fairness, transparency, accountability, safety, privacy, oversight, environment; say what each means here.
4. **Prohibited uses** — an explicit list. Highest-value paragraph, most often missing.
5. **Roles and appetite** — accountable, assessor, deployment approver; reference the §3 threshold, don't restate it.
6. **Compliance commitments** — AI Act, GDPR, sector rules, contractual duties.
7. **Breach consequences** — what happens when someone bypasses the process.
8. **Review and version** — owner, cadence, trigger list, approval signature, effective date, change history (not an undated wiki page).

**Alignment test (A.2.3).** Take three claims from the AI policy and find the
sibling policy that agrees. Conflicting retention periods between the AI data
policy and the records schedule is a classic minor nonconformity.

---

## 5. Impact Assessments

6.1.4 requires an **AI system impact assessment** — effects on **individuals,
groups and society** — distinct from risk to the organisation. 8.4 requires it in
operation, not only at design. A.5 requires the process, its documentation, and
coverage of both individual and societal impacts. ISO/IEC 42005:2025 is the
companion guidance; use its structure if you hold it, otherwise this one.

| Dimension | Questions | Typical harms |
|---|---|---|
| **Individual rights** | Privacy, non-discrimination, autonomy, dignity, remedy, expression | Biased scoring, unexplained denial, surveillance, no appeal |
| **Safety and wellbeing** | Physical harm, denial of a safety-critical service? | Triage error, unsafe automation, accessibility exclusion |
| **Group and societal** | Labour, democratic process, power concentration, culture, environment | Automated management, synthetic media at scale, energy use |
| **Organisational** | Customer duties, sector rules, warranties, reputation | Breaching a customer's own AI Act obligations |

**Structure:** system and purpose including autonomy; affected parties, including non-users affected by decisions; foreseeable use and misuse; impacts per dimension with severity, likelihood and who bears them; human oversight — whether a person can intervene *in practice*; mitigations; residual impact with a named approver and conditions; review triggers.

### Proportionality

Do not run 40 pages on a spam filter.

| Tier | Trigger | Depth |
|---|---|---|
| **Light** | Internal tool, no decisions about people, no personal data | 2-page screening with a documented "no material impact" conclusion |
| **Standard** | Customer-facing, personal data, recommendations shaping decisions | Full assessment + governance review |
| **Enhanced** | Decisions on work, credit, health, education, liberty; vulnerable groups; biometric or emotion inference | Full assessment + independent reviewer + board visibility + monitoring plan |

A **negative** assessment is still recorded: date, reviewer, system version, dimensions considered, conclusion. "We decided it didn't need one" with no document is indistinguishable from "we never thought about it".

### Against DPIA and FRIA

| Instrument | Focus | Substitutes for 42001? |
|---|---|---|
| DPIA (GDPR Art. 35) | Personal-data risk to data subjects | No — 60–70% overlaps; extend, don't duplicate |
| FRIA (AI Act Art. 27) | Fundamental rights, specific deployers | No — narrower addressee and statutory content |
| AI system impact assessment | Individuals, groups, society, all impacts | The broader umbrella |

Run one assessment with three output views over one evidence base. Three parallel documents with
contradictory facts is a finding in all three regimes.

---

## 6. Supplier Controls

A.10 splits into responsibility allocation (A.10.2), suppliers (A.10.3) and customers (A.10.4). Most
organisations fail A.10.3 because procurement collects a SOC 2 report and calls it due diligence —
SOC 2 says nothing about model behaviour, training data or bias testing.

| Tier | What it is | Due diligence depth |
|---|---|---|
| **1 — Model provider** | Foundation model, API, or model you depend on | Model card, evaluation results, provenance statement, change-notification terms, deprecation policy, incident SLA |
| **2 — AI-enabled SaaS** | Vendor product with AI inside, model invisible | All of the above plus their AIMS or equivalent, subprocessor list, audit rights, output-data handling |
| **3 — Component or tooling** | Vector DB, annotation platform, eval harness, GPU host | Security review, data location, exit terms |

### Contract clauses that matter

1. **Scope of use** — what the supplier may do with inputs and outputs; explicit ban on training on your data absent written agreement.
2. **Model change notification** — advance notice of version changes, deprecations and capability changes that alter behaviour.
3. **Performance evidence** — accuracy, robustness and bias results for the relevant use, at a stated cadence.
4. **Incident notification** — supplier-to-you clock (typically 24–72 hours), content, root-cause duty.
5. **Provenance, licensing and audit rights** — warranty of lawful training data and usable outputs, plus a right to audit or receive an independent assessment, not just a questionnaire.
6. **Flow-down, exit and liability** — same obligations to their model providers; model, weights, embeddings, logs and evaluation data returned or destroyed with transition assistance; regulator-facing responsibility and indemnities aligned to real exposure.

**Evidence file per Tier 1–2 supplier:** signed agreement with the clauses above;
scored questionnaire; model card or technical documentation; latest independent
assessment; subprocessor register; change-notification log; annual review record
with a named owner.

**Customer side (A.10.4).** If you supply AI into someone else's product, they
need intended use, known limitations, evaluation results, oversight requirements
and the data-handling position. Write it once — it is the same body of information
the EU AI Act calls Annex XII downstream information.

---

## 7. Audit Evidence Packs

An audit is a sampling exercise against claims. Make every claim resolvable in under five minutes.

| Pack | Minimum contents |
|---|---|
| 4 Context | Scope statement, interested-party register, context analysis, org chart |
| 5 Leadership | Signed AI policy, minutes showing top-management review, role appointments with authority |
| 6 Planning | Methodology, risk register, treatment plan, SoA, impact assessments, objectives with targets |
| 7 Support | Competence matrix, training records, awareness communications, document-control procedure with version history |
| 8 Operation | Executed assessments per system, change records, deployment approvals, monitoring samples |
| 9–10 | Monitoring results, audit programme and reports, management review minutes with actions, nonconformity log, corrective actions with verification |
| Annex A | One dated evidence pointer per included control |

### Statement of Applicability (6.1.3)

The SoA is the spine of the audit. `scripts/soa_generator.py` emits all 38 rows; you supply
include/exclude, justification, evidence and owner. Rules auditors test:

- **Every exclusion needs a reason.** "Not applicable" holds only where the control
  genuinely cannot apply — and A.6.8 decommissioning almost always can, so
  excluding it is a false claim about the future.
- **Every inclusion needs an evidence pointer and an owner.** A control marked
  included with no artefact is a major nonconformity waiting to be written.
- The SoA is version-controlled, approved, and agrees with the register's
  `annex_a_refs` column — check both directions.

### Stage 1 versus Stage 2

| | Stage 1 (documentation) | Stage 2 (implementation) |
|---|---|---|
| Question | Is the AIMS designed coherently? | Does it operate? |
| Evidence | Policies, scope, SoA, methodology, registers | Dated records, samples, interviews, observed practice |
| Typical finding | Scope too broad; SoA incomplete; no methodology | Registers not updated; a live system with no impact assessment; management review with no decisions |

**Sampling.** Expect the auditor to pick one or two systems and walk scope → risk assessment → treatment → impact assessment → deployment approval → monitoring → incident history → review. Nominate your sample first, and make the weakest one genuinely complete. Do not offer a system whose impact assessment was written last month for a system live two years — the dates show.

### Nonconformity grading

| Grade | Meaning | Response |
|---|---|---|
| Major | Requirement not implemented, or system failure | Root cause, correction, corrective action, verification of effectiveness, before certification |
| Minor | Implemented with a lapse or gap | Correction plus dated action plan; may be verified at next surveillance |
| OFI | No requirement breached | Consider and document the decision either way |

Write root cause as a mechanism ("no gate in the deployment checklist requires an impact-assessment
reference"), never a person. "Retraining" is not a corrective action unless the mechanism changed.

### Readiness gate before booking Stage 1

- [ ] Scope names entities, systems, sites, boundaries and exclusions.
- [ ] All in-scope systems appear in the risk register and have an impact assessment.
- [ ] SoA complete: 38 rows, justified, evidenced, approved.
- [ ] Every risk above appetite has a treatment with an owner and a date.
- [ ] Internal audit completed independently; management review minuted with decisions and resources.
- [ ] Competence records exist for every named AI role; document control shows version history.

---

## 8. Anti-Patterns

| # | Anti-pattern | Why it fails | Do instead |
|---|---|---|---|
| 1 | **One register for risks and impacts** | 6.1.2 and 6.1.4 are separate requirements with different addressees; a merged sheet answers neither | Two registers, cross-referenced by `ai_system` |
| 2 | **ISO 27001 risk register relabelled** | Security risks miss bias, provenance, autonomy, societal harm | Fresh methodology seeded from Annex C |
| 3 | **SoA with all 38 "included", no evidence** | Invites 38 evidence requests; every gap becomes a finding | Real artefact pointer, or exclusion with justification |
| 4 | **Impact assessment that is a DPIA in disguise** | Covers personal-data risk only; misses labour, safety, societal, non-user impacts | Extend to the four dimensions in §5 |
| 5 | **AI policy as a values statement** | No scope, prohibitions, roles or appetite — unenforceable | Policy checklist in §4 |
| 6 | **Scope = "all AI across the group"** | Unbounded scope makes Stage 2 impossible | Name entities, systems, sites, exclusions |
| 7 | **One impact assessment per organisation** | 6.1.4 is per system; systems differ in purpose, population, autonomy | Per-system, tiered by proportionality |
| 8 | **Treatment = "monitor"** | Not a control; no signal, threshold or responder | Name metric, threshold, responder, evidence |
| 9 | **Due diligence = SOC 2 PDF** | Certifies security controls, not model behaviour or training data | Model card + evaluations + change-notification clause |
| 10 | **No model-change notification clause** | Upstream drift invalidates your validation with no record | Contract clause plus a tracked change log |
| 11 | **Residual risk accepted by the risk team alone** | 6.1.3 requires approval at the right level | Acceptance authority defined by score band |
| 12 | **Evidence generated the week before the audit** | Dated records contradict ongoing operation; creation dates are checked | Operate the system; export the trail |
| 13 | **Internal audit by the AI governance lead** | Not independent; 9.2 requires objectivity | Cross-audit or external auditor |
| 14 | **Management review with no decisions** | 9.3 expects resource and priority decisions | Minuted decisions, owners, dates, follow-up |
| 15 | **Corrective action = "retrain the team"** | Leaves the enabling mechanism intact | Change the gate, checklist or system control; verify effectiveness |
| 16 | **Certification treated as AI Act compliance** | Management system ≠ product conformity; no CE mark | Separate conformity workstream, shared evidence |
| 17 | **Document control by wiki page** | No version history, approval record or retention | Documented-information procedure with versions and approvers |

---

## 9. Worked Example

**Northwind Credit** — 400-person lender in Ireland. An AI underwriting assistant
scores SME loan applications and recommends approve/refer/decline; a credit officer
decides. Scope: Northwind Credit Ltd, Dublin; the underwriting assistant and the
internal HR screening tool; excludes the US entity.

1. **Scope (4.3).** Two systems, two locations (Dublin, AWS eu-west-1), one exclusion. Interested parties: applicants, credit officers, the Central Bank, the model vendor, the works council, the board.
2. **Methodology (6.1.2).** 5×5 with consequence-anchored levels ("4 = regulatory enforcement or systemic mispricing"); appetite at inherent 12; annual cycle plus the triggers in §3.
3. **Risk register extract:**

| ID | Risk event | Inherent | Treatment | Annex A | Residual |
|---|---|---|---|---|---|
| AIR-003 | Model drift on SME cash-flow data systematically under-scores a sector | 4×4=16 | Monthly PSI/KS monitoring, quarterly retrain gate, sector override review | A.6.1.6, A.7.3 | 2×3=6 |
| AIR-007 | Training data over-represents urban SMEs; rural applicants declined at a higher rate | 4×5=20 | Proxy-based bias testing, reweighting, fairness dashboard, escalation route | A.7.3, A.7.4, A.5.4 | 3×3=9 |
| AIR-011 | Vendor silently upgrades the model, invalidating validation | 3×4=12 | Change-notification clause, version pinning, re-validation on change | A.10.3, A.6.1.4 | 1×3=3 |

4. **Impact assessment (enhanced tier).** Affected: applicants including those declined, guarantors, credit officers. Individual: denial without a comprehensible reason — adverse-action notice and human appeal. Group: sectoral and geographic exclusion — fairness dashboard, quarterly review. Societal: credit-access concentration — monitored, accepted, board-noted. Residual medium, signed by the Chief Risk Officer on condition that the appeal route is tested quarterly.
5. **Policy set and supplier control.** Board-approved AI policy (no fully automated decline, no inference of protected characteristics), plus acceptable use, data governance, life-cycle gates, oversight, third-party AI and incident response. The Tier 1 vendor file holds: model card, evaluation results on SME credit data, provenance warranty, 30-day change notification, 72-hour incident SLA, audit rights, exit clause covering embeddings and eval sets.
6. **SoA.** 38 rows, 35 included. A.4.6 environmental impact was initially excluded; review found the vendor's GPU footprint material, so it was included with a supplier-reported estimate — a SoA that changes under review is a working SoA, not a broken one.
7. **Operation and performance.** Deployment approval requires risk row, impact assessment, validation report and oversight sign-off. One Q2 incident (drift in a tourism-heavy region): logged, assessed, re-weighted, effectiveness verified. Internal audit in month 9 by operational risk found two minors (HR tool assessment unsigned; a broken SoA evidence pointer after a folder migration), both closed with mechanism changes. Management review decided on monitoring budget and second-line cadence.
8. **Stage 1, then Stage 2.** Stage 1 clean. Stage 2 sampled the HR tool — the weaker system — and found a live pilot with no impact assessment. Major nonconformity. Corrective action: assessment completed plus a gate change requiring an impact-assessment reference before any pilot launch. Re-audit passed.

---

## 10. Related Skills

| Skill | Relationship |
|---|---|
| **`eu-ai-act-compliance`** | Product-law counterpart. 42001 supplies management-system evidence; the AI Act supplies classification, conformity route and deadlines. Map one evidence base to both: 42001 6.1.2 ↔ AI Act Art. 9; 5 ↔ Art. 17 QMS; A.5 ↔ Art. 27 FRIA; A.6.1.6 ↔ Art. 72. |
| **`data-privacy-compliance`** | DPIA workstream. Share the assessment base; keep the legal-basis analysis distinct. |
| **`fsi-compliance-checker`** | Sector overlay: model risk management (SR 11-7, EBA), outsourcing and operational resilience on top of A.10. |
| **`open-source-license-compliance`** | Feeds A.7.4 provenance and A.10.3 licensing warranties where models or datasets carry open-source terms. |

---

## Files in this skill

| Path | Purpose |
|---|---|
| `SKILL.md` | This document |
| `scripts/build_risk_register.py` | Scored register with tiers, treatment tracking, gap report; `--self-test` |
| `scripts/soa_generator.py` | SoA over the 38 Annex A controls with completeness checks; `--self-test` |
| `scripts/evidence_pack.py` | Evidence pack builder and readiness gap report; `--self-test` |
| `evals/evals.json` | Six evaluation cases with trigger and assertion sets |
| `references/iso-42001-guide.md` | Extended reference: clauses, Annex A catalogue, documented-information matrix, certification |
| `LICENSE` | MIT |
| `CHANGELOG.md` | Version history |
