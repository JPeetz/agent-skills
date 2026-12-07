# Changelog

All notable changes to the `ai-governance-iso-42001` skill are documented in this
file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.0.0] — 2026-12-07

### Added

- **Initial release.** A build-and-audit skill for an AI management system
  (AIMS) against ISO/IEC 42001:2023, aimed at teams preparing for Stage 1 or
  Stage 2 certification or answering customer and insurer questionnaires.
- **Framework map:** Clauses 4–10 with the artefact and owner each produces, all
  nine Annex A control objectives (38 controls), and the informative roles of
  Annexes B, C and D.
- **Two-register risk design:** the AI risk register (6.1.2/8.2) separated from
  the AI system impact assessment register (6.1.4/8.4) — the distinction most
  organisations collapse and the most common cause of audit failure.
- **Risk methodology guidance (6.1.2):** criteria, word-anchored likelihood and
  impact scales, one scoring rule, appetite thresholds, acceptance authority, and
  a row schema including `annex_a_refs` for SoA traceability.
- **AI policy set:** nine-document hierarchy with approvers and review cadence, a
  ten-point AI policy content checklist, and the A.2.3 alignment test.
- **Impact assessment method:** four dimensions (individual rights, safety and
  wellbeing, group and societal, organisational), an eight-step structure,
  light/standard/enhanced proportionality tiering, and the DPIA/FRIA comparison.
- **Supplier controls (A.10.2–A.10.4):** three-tier supplier model, eight contract
  clauses that matter, per-supplier evidence file, and downstream information
  duties.
- **Audit evidence packs:** per-clause pack contents, SoA rules auditors test,
  Stage 1 versus Stage 2 expectations, sampling discipline, nonconformity grading
  and root-cause guidance, plus a pre-booking readiness gate.
- **17 anti-patterns** covering merged registers, relabelled 27001 registers,
  empty SoAs, DPIA-as-impact-assessment, over-broad scope, "monitor" as a
  treatment, SOC 2 as due diligence, missing model-change clauses, late evidence,
  non-independent internal audit, and certification-as-AI-Act-compliance.
- **Worked example:** a 400-person Irish lender taking an AI underwriting
  assistant through scope, methodology, register, impact assessment, policy set,
  supplier control, SoA, operation, performance evaluation and a Stage 2 major
  nonconformity with a mechanism-level corrective action.
- **`scripts/build_risk_register.py`:** JSON register → scored rows with inherent
  and residual bands, above-appetite flags, structural gap detection (missing
  owner, missing control mapping, placeholder treatment, residual exceeding
  inherent, unaccepted high residual) and markdown/CSV/JSON output. Self-test:
  4 fixture risks, 12 assertions, plus band-boundary and malformed-input cases.
- **`scripts/soa_generator.py`:** Statement of Applicability over the 38-control
  catalogue with coverage maths, exclusion-justification length checks, evidence
  and owner checks for inclusions, unknown-ID detection, `--catalogue` override,
  and markdown/CSV/JSON output. Self-test: 15 assertions including empty and
  partially decided files.
- **`scripts/evidence_pack.py`:** 31-requirement audit pack checklist across
  Clauses 4–10 and Annex A, weighted coverage per clause with numeric ordering,
  required-versus-optional gap reporting, and markdown/CSV/JSON output. Self-test:
  15 assertions.
- **`evals/evals.json`:** six cases — five positive (first AIMS build, ISO 27001
  reuse attempt, blank SoA, SOC 2-only vendor diligence, Stage 2 major
  nonconformity) and one near-miss negative (GDPR DPIA for a non-AI dashboard,
  which belongs to `data-privacy-compliance`).
- **`references/iso-42001-guide.md`:** extended reference covering the nature of
  the standard, clause-by-clause requirements with documented-information
  expectations, the Annex A catalogue, a documented-information matrix,
  impact-assessment method, certification process and sampling, cross-mappings to
  the EU AI Act / NIST AI RMF / ISO 27001 / ISO 9001 / ISO 23894, twelve common
  audit findings, and a glossary.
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

- The scripts operate on risk descriptions, control declarations and evidence
  status only; no personal data, customer identifiers or model weights are
  required as input, and no network access is used.
- Every deliverable must carry the disclaimer that this is not legal advice and
  not a certificate; certification decisions belong to an accredited body.

---

## Relationship to sibling skills

| Aspect | `eu-ai-act-compliance` | `data-privacy-compliance` | `ai-governance-iso-42001` |
|---|---|---|---|
| Primary instrument | Regulation (EU) 2024/1689 | GDPR / CCPA / LGPD | ISO/IEC 42001:2023 |
| Output | Risk classification, obligation matrix, deadlines | DPIA, lawful basis, DSAR, transfers | AIMS artefacts, SoA, evidence pack |
| Risk model | Prohibited / high-risk / transparency / GPAI | Controller/processor duties | AI risk + AI system impact |
| Certifiable | No | No | Yes |
| Scripts | Classifier, obligation tracker | — | Register, SoA, evidence pack |
| Evaluation cases | 6 | 10 | 6 |

Use 42001 for the management system, `eu-ai-act-compliance` for product-law
classification and deadlines, and `data-privacy-compliance` for the data
protection workstream — one evidence base, three mappings.
