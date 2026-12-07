# ISO/IEC 42001 — Extended Reference

> **Procedural reference, not legal advice and not a certificate.** ISO/IEC 42001
> is a copyrighted standard; this document summarises structure and method, not
> the licensed text. Verify every clause number and control title against the
> edition you hold before an audit, and check for a newer edition or amendment.

**Standard:** ISO/IEC 42001:2023, *Information technology — Artificial
intelligence — Management system*, published December 2023.
**Structure:** ISO Harmonized Structure (Annex SL), Clauses 4–10 + normative
Annex A + informative Annexes B, C, D.
**Certifiable:** yes, by an accredited certification body.
**Compiled:** December 2026.

---

## 1. What kind of standard this is

Three things follow from "management system standard", and they explain most
confusion around 42001:

1. **It is about the organisation, not the model.** Nothing in 42001 says a
   model must reach an accuracy threshold. It says you must define what
   "acceptable" means for your context, measure against it, and act on the gap.
2. **It is auditable by evidence, not by assertion.** Every requirement resolves
   to documented information or an observed practice. Intent is not a control.
3. **It is compatible, not duplicative.** Clauses 4–10 match ISO 9001, 27001,
   27701 and 22301, so integrated management systems are the normal
   implementation. Only Annex A and the impact-assessment requirement are
   AI-specific.

42001 does **not** replace:
- product-conformity law (EU AI Act, medical device regulation, sector rules);
- data-protection law (GDPR DPIA, lawful basis, transfers);
- model-level technical standards (ISO/IEC 23053 systems framework,
  ISO/IEC 24029 robustness of neural networks);

It sits above them as the governance layer that decides, records and evidences
how those obligations are met.

---

## 2. Clause-by-clause

### Clause 4 — Context of the organization

| Sub-clause | Requirement | Documented information |
|---|---|---|
| 4.1 | Determine external and internal issues relevant to purpose and affecting the AIMS | Context analysis (PESTLE, regulatory horizon, technology posture) |
| 4.2 | Determine interested parties and their relevant requirements | Interested-party register with needs, expectations, obligations |
| 4.3 | Determine the AIMS scope: boundaries and applicability | **Scope statement** — entities, systems, sites, interfaces, exclusions |
| 4.4 | Establish, implement, maintain and continually improve the AIMS | AIMS architecture diagram or process map |

Scope discipline is the highest-leverage decision in the project. Too broad and
Stage 2 sampling becomes impossible; too narrow and customer questionnaires fall
outside it. A defensible scope names: legal entities, the AI systems included
(by name and version), locations and cloud regions, shared services relied on,
and the exclusions with reasons.

### Clause 5 — Leadership

| Sub-clause | Requirement | Evidence |
|---|---|---|
| 5.1 | Top management demonstrates leadership and commitment | Minutes, resource decisions, tone from the top, board reporting |
| 5.2 | Establish an AI policy | Signed, dated, published policy |
| 5.3 | Assign roles, responsibilities and authorities | Appointments with authority, reporting lines, delegation |

Auditors test 5.1 by asking what the last management decision about AI was. A
policy signed once and never discussed is a 5.1 gap even if 5.2 is satisfied.

### Clause 6 — Planning

| Sub-clause | Requirement | Evidence |
|---|---|---|
| 6.1.1 | Plan actions to address risks and opportunities | Reference to the risk process |
| 6.1.2 | Define and apply an **AI risk assessment** process | Methodology document; assessment results |
| 6.1.3 | Define and apply an **AI risk treatment** process, with SoA and approval | Treatment plan; **Statement of Applicability** |
| 6.1.4 | Define and apply an **AI system impact assessment** process | Impact-assessment procedure; per-system results |
| 6.2 | AI objectives, measurable, with plans, resources, owners, timing, evaluation | Objectives register with targets and status |

The risk process must be repeatable: same inputs → same outputs, with defined
criteria, scales and acceptance authority. Annex A controls are chosen *as a
result of* treatment, not the other way round.

### Clause 7 — Support

| Sub-clause | Requirement | Evidence |
|---|---|---|
| 7.1 | Resources for the AIMS | Budget, headcount, tooling decisions |
| 7.2 | Competence for persons whose work affects AI performance | Competence matrix, job requirements, training and experience records |
| 7.3 | Awareness of policy, contribution and consequences of non-compliance | Onboarding and refresher communications, acknowledgements |
| 7.4 | Internal and external communications relevant to the AIMS | Communication plan: what, when, to whom, by whom |
| 7.5 | Documented information: create, update, control | Document register, version history, approvals, retention, access |

Competence is the most frequently under-evidenced clause. "The team is
experienced" is not evidence; a named person, a role requirement, a dated record
and a refresh cadence are.

### Clause 8 — Operation

| Sub-clause | Requirement | Evidence |
|---|---|---|
| 8.1 | Plan, implement and control processes; manage planned changes; control outsourced processes | Operational procedures, change records, deployment approvals |
| 8.2 | Conduct AI risk assessments at planned intervals and on significant change | Dated assessments, trigger analysis |
| 8.3 | Implement AI risk treatment plans | Implemented controls, tickets, configuration, test results |
| 8.4 | Conduct AI system impact assessments at planned intervals and on change | Dated per-system assessments |

Clause 8 is where a documentation-only AIMS collapses. If the register has not
changed since it was written, 8.2 is not operating.

### Clause 9 — Performance evaluation

| Sub-clause | Requirement | Evidence |
|---|---|---|
| 9.1 | Determine what to monitor and measure, methods, timing, analysis, evaluation | Monitoring definitions, dashboards, review records |
| 9.2 | Internal audit at planned intervals, objective and impartial, reported to management | Audit programme, criteria, scope, reports, auditor independence |
| 9.3 | Management review: status of actions, changes, performance, risks, opportunities, improvement | Minutes with inputs, decisions, owners, dates |

### Clause 10 — Improvement

| Sub-clause | Requirement | Evidence |
|---|---|---|
| 10.1 | Continually improve suitability, adequacy and effectiveness | Improvement backlog, trend analysis |
| 10.2 | Nonconformity: react, evaluate cause, act, review effectiveness, update risks | NC log, root-cause record, corrective action, effectiveness check |

---

## 3. Annex A catalogue

38 controls across 9 control objectives. The table below is the audit map used by
`scripts/soa_generator.py`; numbering is condensed and must be verified against
the licensed text.

| Objective | Controls |
|---|---|
| A.2 Policies related to AI | A.2.2 AI policy · A.2.3 Alignment with other organizational policies · A.2.4 Review of the AI policy |
| A.3 Internal organization | A.3.2 AI roles and responsibilities · A.3.3 Reporting of concerns |
| A.4 Resources for AI systems | A.4.2 Resource documentation · A.4.3 Data resources · A.4.4 Tooling resources · A.4.5 System and computing resources · A.4.6 Environmental impact |
| A.5 Assessing impacts | A.5.2 Impact assessment process · A.5.3 Documentation of assessments · A.5.4 Impacts on individuals or groups · A.5.5 Societal impacts |
| A.6 AI system life cycle | A.6.1.2 Development objectives · A.6.1.3 Design · A.6.1.4 Verification and validation · A.6.1.5 Deployment · A.6.1.6 Operation and monitoring · A.6.1.7 Decommissioning · A.6.2.2 Data management · A.6.2.3 Input specification · A.6.2.4 Technical documentation |
| A.7 Data for AI systems | A.7.2 Data for development · A.7.3 Data quality · A.7.4 Data provenance · A.7.5 Data preparation · A.7.6 Data acquisition |
| A.8 Information for interested parties | A.8.2 System documentation and information for users · A.8.3 External reporting · A.8.4 Communication of incidents · A.8.5 Information for interested parties |
| A.9 Use of AI systems | A.9.2 Processes for AI systems use · A.9.3 Objectives for responsible use · A.9.4 Intended use |
| A.10 Third-party and customer relationships | A.10.2 Allocating responsibilities · A.10.3 Suppliers · A.10.4 Customers |

### Annex B — implementation guidance

One guidance block per Annex A control: what the control means, typical
implementation, and what evidence looks like. Use it when a control is included
but your team cannot describe how it operates. If Annex B does not help, the
control is probably not implemented.

### Annex C — objectives and risk sources

A prompt list of potential AI objectives and risk sources, organised around
impacts on individuals, impacts on groups, and organisational effects. This is
the best available seed for a risk register, but it is informative: citing it is
good practice, complying with it is not a requirement.

### Annex D — use across domains and sectors

Guidance for applying the AIMS across different sectors and organisational
contexts. Relevant when scope spans business units with different regulatory
regimes (e.g. a bank's credit models and its marketing personalisation).

---

## 4. Documented information matrix

42001 neither prescribes a document set nor forbids one. The minimum defensible
set for a mid-size organisation:

| Artefact | Clause | Owner | Review |
|---|---|---|---|
| AIMS scope statement | 4.3 | AI governance lead | Annual |
| Interested-party register | 4.2 | AI governance lead | Annual |
| AI policy | 5.2 | Board | Annual + change |
| Roles and responsibilities matrix | 5.3 | COO | Annual |
| AI risk assessment methodology | 6.1.2 | AI governance lead | Annual |
| AI risk register | 6.1.2/8.2 | Risk owners | Quarterly / trigger |
| AI risk treatment plan | 6.1.3 | AI governance lead | Quarterly |
| Statement of Applicability | 6.1.3 | AI governance lead | Annual + change |
| Impact-assessment procedure | 6.1.4 | AI governance lead | Annual |
| Impact assessments (per system) | 6.1.4/8.4 | System owner | Per change |
| AI objectives register | 6.2 | COO | Quarterly |
| Competence matrix and records | 7.2 | HR | Annual |
| Awareness records | 7.3 | HR | Annual |
| Communication plan | 7.4 | AI governance lead | Annual |
| Document-control procedure | 7.5 | Quality | Annual |
| Operational procedures and change records | 8.1 | Engineering | Continuous |
| Monitoring definitions and results | 9.1 | System owners | Monthly/quarterly |
| Internal audit programme and reports | 9.2 | Internal audit | Annual |
| Management review minutes | 9.3 | COO | Semi-annual |
| Nonconformity and corrective-action log | 10.2 | Quality | Continuous |
| Supplier due-diligence files | A.10.3 | Procurement | Annual |
| Incident records and communications | A.8.4 | CISO | Per incident |

Retention: align with your records schedule; the audit cycle logic (three years)
means evidence must survive at least one full certification cycle, and AI Act
technical-documentation duties may require longer.

---

## 5. Impact assessment method (6.1.4, 8.4, A.5)

ISO/IEC 42005 provides guidance on AI system impact assessment. Where you do not
hold it, this method is defensible:

1. **Define the system and its decisional role.** What it outputs, who acts on
   it, how much autonomy, what human review exists.
2. **Identify affected parties**, including people who never interact with the
   system but are affected by its outputs (applicants, patients, citizens,
   workers, third parties in training data).
3. **Map impacts** across individual rights, safety and wellbeing, group and
   societal effects, and organisational/contractual exposure.
4. **Rate each impact** for severity and likelihood, and state who bears it.
   Severity for a rights impact is not the same as severity for a financial one.
5. **Test human oversight in practice.** Authority, time, information and
   incentives. A "human in the loop" who approves 98% of outputs in four seconds
   is not oversight.
6. **Define mitigations**, distinguishing design changes from procedural ones and
   from disclosure-only measures.
7. **Record residual impact, approver, conditions and review trigger.**
8. **Review in operation** (8.4) — at planned intervals and on change, not only
   before launch.

Tiering (light / standard / enhanced) is legitimate and expected; an
organisation that runs the same 40-page assessment on a spam filter will stop
doing assessments. The tier decision itself must be documented.

---

## 6. Risk versus impact, and the DPIA/FRIA interface

| Question | AI risk register | Impact assessment | DPIA | FRIA |
|---|---|---|---|---|
| Addressee | Organisation | Individuals, groups, society | Data subjects | Affected persons |
| Driver | 6.1.2 | 6.1.4 | GDPR Art. 35 | AI Act Art. 27 |
| Owner | Risk owner | System owner + governance | DPO | Deployer |
| Output | Scored risk + treatment | Impact rating + mitigations | Compliance determination | Rights assessment + notification |
| Substitutes for another? | No | No | No | No |

Integration pattern: one assessment workshop, four output views, one evidence
folder. Facts must match across views; contradictions between the DPIA and the
impact assessment are a finding in both regimes.

---

## 7. Certification process

| Stage | What happens | Typical duration |
|---|---|---|
| Gap assessment (optional) | Pre-audit against Clauses 4–10 and Annex A | 2–6 weeks |
| Stage 1 | Documentation and readiness review; scope and SoA sanity check | 1–2 days |
| Stage 2 | Implementation audit: sampling, interviews, evidence | 2–5 days |
| Certification decision | Independent review of the audit report | 1–4 weeks |
| Surveillance | Annual audits covering the full AIMS over the cycle | 1–2 days/year |
| Recertification | Full reassessment before the three-year certificate expires | 2–4 days |

Certification bodies are themselves governed by ISO/IEC 42006. Ask a prospective
body: how many 42001 audits have your auditors led, are they accredited for the
scope, and what is your sampling approach for multi-site organisations?

Multi-site sampling normally requires central-function evidence plus a sample of
sites; a site with materially different AI use may be sampled every cycle.

### What auditors actually sample

- One or two AI systems end-to-end (scope → risk → treatment → impact →
  deployment → monitoring → incident → review).
- Two or three Annex A controls with the deepest evidence trail.
- Internal audit and management review records, including independence.
- Competence records for the people interviewed.

---

## 8. Cross-mappings

### EU AI Act (high-risk provider)

| 42001 | AI Act |
|---|---|
| 6.1.2 AI risk assessment | Art. 9 risk management system |
| 6.1.4 impact assessment | Art. 27 FRIA (deployer) / Art. 9 fundamental-rights input |
| 5.2 AI policy + 7.5 documented information | Art. 17 quality management system |
| A.6.1.4 verification and validation | Art. 15 accuracy, robustness, cybersecurity |
| A.6.1.6 operation and monitoring | Art. 72 post-market monitoring |
| A.8.2 information for users | Art. 13 instructions for use |
| A.8.4 communication of incidents | Art. 73 serious-incident reporting |
| A.7.3/A.7.4 data quality and provenance | Art. 10 data governance |
| A.10.3 suppliers | Art. 25 value-chain allocation, Annex XII downstream information |

Certification to 42001 does not confer AI Act conformity; it evidences the
management-system side of it. Keep a single evidence base with two mappings.

### NIST AI RMF 1.0

| 42001 | AI RMF |
|---|---|
| 4 Context | MAP 1–2 (context and categorisation) |
| 5 Leadership, 5.2 policy | GOVERN 1–2 |
| 6.1.2 risk assessment | MAP 3–5, MEASURE 1 |
| 6.1.3 treatment, Annex A | MANAGE 1–4 |
| 9.1 monitoring | MEASURE 2–4 |
| 10 Improvement | MANAGE 4, GOVERN 6 |

### ISO/IEC 27001 and ISO 9001

Same clause skeleton; reuse scope statements, document control, internal audit
procedure, management review format and corrective-action process. Do not reuse
the risk register contents (different risk universe) or the SoA (different
control set). Integrated audits are normal; ask for a combined programme with
separate Annex A assessments.

### ISO/IEC 23894 (AI risk management guidance)

Method-level guidance for identifying, analysing, evaluating and treating AI
risks, including risk sources and treatment options. Use it to build the 6.1.2
methodology rather than inventing scales from scratch.

---

## 9. Common audit findings

| Finding | Clause | Underlying cause |
|---|---|---|
| Scope too broad to audit | 4.3 | Scope written for marketing, not for boundaries |
| Risk register unchanged for 12 months | 8.2 | No review trigger; risk treated as a one-off project |
| Impact assessment is a renamed DPIA | 6.1.4 | Method copied from privacy without the societal/group dimensions |
| All 38 controls included, thin evidence | 6.1.3 | SoA written to look complete rather than to be true |
| Impact assessment signed after go-live | 8.4 | No deployment gate; assessment treated as documentation |
| Internal audit by the AIMS owner | 9.2 | Independence not designed in |
| Management review with no decisions | 9.3 | Meeting used for status reporting |
| Corrective action is training | 10.2 | Root cause attributed to people, not mechanism |
| Supplier file is a SOC 2 report | A.10.3 | Due diligence conflated with security certification |
| Competence evidenced by a team slide | 7.2 | No per-person records |
| Decommissioning excluded | A.6.8 | Scope written for the present only |
| Incident log has no external communication | A.8.4 | Customer/regulator notification owned elsewhere |

---

## 10. Glossary

- **AIMS** — AI management system: the policies, processes, roles, records and
  controls by which an organisation governs its AI.
- **AI system** — per ISO/IEC 22989, an engineered system that generates outputs
  such as predictions, content, recommendations or decisions for a given set of
  human-defined objectives.
- **AI risk** — effect of uncertainty on objectives, where the uncertainty arises
  from AI systems or their use.
- **Impact** — effect of an AI system on individuals, groups or society,
  independent of whether it harms the organisation.
- **Statement of Applicability** — the controlled list of Annex A controls,
  each included or excluded with justification, plus implementation status.
- **Interested party** — person or organisation that can affect, be affected by,
  or perceive itself affected by the AIMS or the AI systems in scope.
- **Residual risk** — risk remaining after treatment; the number that requires
  accountable acceptance.
- **Nonconformity** — non-fulfilment of a requirement; graded major or minor by
  the auditor.
- **OFI** — opportunity for improvement; no requirement breached.

---

## 11. Sources

- ISO/IEC 42001:2023 — the standard (purchase from ISO or a national body).
- ISO/IEC 42005 — AI system impact assessment guidance.
- ISO/IEC 42006 — requirements for bodies auditing and certifying an AIMS.
- ISO/IEC 22989 — AI concepts and terminology.
- ISO/IEC 23053 — framework for AI systems using machine learning.
- ISO/IEC 23894 — guidance on AI risk management.
- ISO/IEC 27001:2022 — information security management (structure reference).
- NIST AI Risk Management Framework 1.0 and its generative-AI profile.
- Regulation (EU) 2024/1689 (AI Act) as amended — see the
  `eu-ai-act-compliance` skill for the product-law side.
