---
name: eu-ai-act-compliance
description: >-
  Use when you need to classify an AI system under the EU AI Act — role
  taxonomy (provider/deployer/importer/distributor), prohibited practice
  screening, high-risk analysis (Annex I/III), Art. 50 transparency
  obligations, GPAI requirements (Arts. 51-55 including 10^25 FLOP
  systemic-risk test), deadline matrix, and evidence/obligation tracking.
version: 1.0.0
author: Skill Foundry
license: MIT
category: compliance-legal
platforms:
  - claude-code
  - codex
  - cursor
  - gemini-cli
  - openclaw
  - copilot
  - windsurf
  - opencode
tags:
  - eu-ai-act
  - compliance
  - ai-regulation
  - risk-classification
  - gdpr
  - ai-governance
geo:
  jurisdictions_covered:
    - European Union / EEA
  regulatory_bodies:
    - European AI Office
    - European Artificial Intelligence Board
    - National market surveillance authorities
  primary_workflows:
    - role_taxonomy_classification
    - prohibited_practice_screening
    - high_risk_annex_analysis
    - article_50_transparency_review
    - gpai_systemic_risk_assessment
    - deadline_matrix_generation
    - evidence_and_owner_mapping
  complexity_level: advanced
  prerequisite_knowledge:
    - eu_regulatory_frameworks
    - product_safety_conformity
    - data_protection_fundamentals
  target_audience:
    - compliance_managers
    - ai_governance_leads
    - product_counsel
    - engineering_leads
    - security_and_privacy_engineers
---

# EU AI Act Compliance

> **Not legal advice.** This skill produces a structured, article-referenced
> analysis of obligations under Regulation (EU) 2024/1689 (the AI Act) as
> amended by Regulation (EU) 2026/1744. It supports qualified counsel and
> compliance staff; it does not replace them. Classification decisions,
> derogation claims under Art. 6(3), FRIA conclusions, and any response to a
> regulator must be reviewed by a qualified lawyer admitted in the relevant
> jurisdiction. See [Escalation boundary](#escalation-boundary--not-legal-advice).

**Regulatory baseline for this skill:** AI Act as amended by the Digital
Omnibus on AI, Regulation (EU) 2026/1744 (published OJ 24 July 2026, in force
27 July 2026). Article 50 transparency has applied since **2 August 2026**;
GPAI enforcement and fining powers also start from **2 August 2026**. The
high-risk conformity regime for Annex III was deferred to **2 December 2027**
and for Annex I to **2 August 2028**. If you are reading this after a further
amendment, treat the dates below as a baseline to re-verify, not as settled.

---

## Overview

The AI Act is a product-safety-style regulation layered on top of fundamental
rights law. It does not regulate "AI" as a technology; it regulates **specific
systems, specific practices, and specific roles in the value chain**. Four
questions determine almost every obligation:

1. **Who are you?** Provider, deployer, importer, distributor, authorised
   representative, or product manufacturer (Arts. 3, 22–25).
2. **Is the practice prohibited?** Art. 5 — if yes, stop; no conformity route
   legitimises it.
3. **Is the system high-risk?** Art. 6(1) + Annex I (product safety) or
   Art. 6(2) + Annex III (eight listed areas), subject to the Art. 6(3)
   derogation.
4. **What transparency and model-level duties attach?** Art. 50 for
   interaction and synthetic content; Arts. 51–55 for general-purpose AI
   (GPAI) models, including the 10^25 FLOP systemic-risk presumption.

Everything else — technical documentation, risk management, logging, human
oversight, conformity assessment, CE marking, registration, post-market
monitoring, incident reporting — follows from the answers to those four.

### When to use

Load this skill when any of the following is true:

- A product, feature, or internal tool uses machine learning, LLMs, computer
  vision, speech, recommendation, scoring, or automated decisioning and will
  be offered in or used in the EU/EEA.
- You must answer "is this high-risk?" or "are we a provider or a deployer?"
- A vendor sends an AI Act addendum, GPAI model card, or conformity
  declaration and you must test whether it is sufficient.
- You need a deadline plan, an obligation register, or evidence mapping for
  audit, procurement, or board reporting.
- A chatbot, deepfake, synthetic media, emotion recognition, or biometric
  categorisation feature is being designed or reviewed.
- You are preparing for an AI Office or market surveillance authority request.

Do **not** use this skill as the sole basis for a legal opinion, for drafting a
regulatory submission, or for deciding whether to ship a prohibited practice.

### Regulatory architecture at a glance

| Instrument | What it does | Status |
|---|---|---|
| Regulation (EU) 2024/1689 | The AI Act | In force 1 Aug 2024 |
| Regulation (EU) 2026/1744 | Digital Omnibus on AI; amends dates, adds prohibitions, adjusts governance | In force 27 Jul 2026 |
| Art. 5 | Prohibited practices | Applicable since 2 Feb 2025; two additions from 2 Dec 2026 |
| Art. 50 | Transparency obligations | Applicable since 2 Aug 2026 |
| Arts. 51–55 | GPAI model obligations | Applicable since 2 Aug 2025; penalties enforceable from 2 Aug 2026 |
| Ch. III §1–3 (high-risk) | Annex III systems | Applies 2 Dec 2027 |
| Ch. III §1–3 (high-risk) | Annex I systems | Applies 2 Aug 2028 |

### Workflow

1. Run `scripts/classify_ai_system.py` on a structured system description.
2. Review the output's role determination and reclassification flags by hand.
3. Screen Art. 5 manually — the script only reflects what you declare.
4. Apply Annex I/III, then argue Art. 6(3) only with documented evidence.
5. Build the obligation matrix with `scripts/obligation_tracker.py`.
6. Map each obligation to an owner, an evidence artifact, and a review date.
7. Escalate anything in the escalation list to counsel before acting.

---

## Role taxonomy

Role, not technology, determines the duty set. The same model can create four
different duty profiles depending on who touches it and how.

### Art. 3 definitions (operative summary)

| Role | Definition (condensed) | Core duties |
|---|---|---|
| **Provider** | Develops an AI system or GPAI model, or has one developed, and places it on the market or puts it into service under its own name or trademark, for payment or free | Full obligation set for its risk class; Arts. 8–17, 43–49, 72–73; GPAI Arts. 53–55 |
| **Deployer** | Uses an AI system under its own authority, other than in a purely personal non-professional activity | Art. 26; Art. 27 FRIA where applicable; Art. 50(3)–(4) disclosures |
| **Importer** | Union-established entity placing on the market a system bearing the name or trademark of a non-Union entity | Art. 23 verification and documentation retention |
| **Distributor** | Any other supply-chain actor making a system available on the Union market without modifying it | Art. 24 verification before supply |
| **Authorised representative** | Union-established mandate holder for a non-Union provider | Art. 22; registration and cooperation duties |
| **Product manufacturer** | Manufacturer of a product covered by Annex I legislation who places the AI system on the market together with the product | Art. 25(2)-adjacent duties; Art. 23-style verification |

### Distinguishing provider from deployer

The test is **market placement under own identity**, not who wrote the code.

- Training or fine-tuning a model for internal use only → deployer of the base
  model; provider only if you place the resulting system on the market or put
  it into service under your name.
- White-labelling a vendor's system with your brand → you are the provider.
- Embedding a vendor API in your product while the vendor remains identifiable
  and contractually responsible for the model → usually provider of the
  *product*, deployer of the *model*; the split must be documented.
- Internal HR tool built by your own team for your own hiring → provider *and*
  deployer for the same system; both duty sets apply.

Document the determination in a one-page role memo: entity, system, version,
market action, branding, contractual allocation, date. This memo is the first
thing a market surveillance authority will ask for.

### Art. 25 reclassification

A deployer, importer, or distributor becomes a **provider** of a high-risk
system when it:

- **(a)** puts its name or trademark on a high-risk AI system already placed on
  the market;
- **(b)** substantially modifies a high-risk AI system;
- **(c)** modifies the intended purpose of an AI system — including a GPAI
  system — so that it becomes high-risk.

"Substantial modification" is not defined by line count. Treat as substantial:
retraining on new data that changes behaviour, changing the decision logic,
adding a new input modality that changes the use case, or changing the
population or context of use in a way that alters risk. A UI reskin, bug fix,
or infrastructure migration is normally not substantial — but the analysis must
be written down.

Art. 25(4) requires the original provider to cooperate with the new provider
and supply technical documentation and information. Art. 25(5) applies the
provider duties to the reclassified actor. There is no "we only integrated it"
defence once branding or purpose change is established.

### Third-country providers

A non-Union provider must appoint a Union authorised representative **before**
placing the system on the market (Art. 22). The representative's mandate must
cover verification, documentation, cooperation, and corrective action. A
distribution agreement is not a substitute.

---

## Prohibited-practice screen (Art. 5)

Art. 5 is the only place in the Act where compliance is binary. Run this screen
before any other analysis and re-run it at every material product change.
Prohibitions have applied since **2 February 2025**; two synthetic-media
prohibitions apply from **2 December 2026**.

| Ref | Prohibited practice | Test questions |
|---|---|---|
| 5(1)(a) | Subliminal, purposefully manipulative, or deceptive techniques | Does it materially distort behaviour by impairing informed decision-making? Does it cause significant harm? |
| 5(1)(b) | Exploiting vulnerabilities due to age, disability, or social/economic situation | Is a vulnerable group targeted? Is behaviour materially distorted with significant harm? |
| 5(1)(c) | Social scoring by public authorities or on their behalf | Does it evaluate/classify people over time based on social behaviour or personal traits? Does it lead to detrimental treatment unrelated to the context of data collection or disproportionate? |
| 5(1)(d) | Predictive policing based solely on profiling or personality traits | Does it predict criminal offending for individuals or groups without objective, verifiable facts directly linked to criminal activity? |
| 5(1)(e) | Untargeted scraping of facial images from internet or CCTV to build facial-recognition databases | Is the dataset built by indiscriminate scraping? |
| 5(1)(f) | Emotion recognition in the workplace and education | Is emotion inferred from biometric data at work or in education? (Safety and medical exceptions are narrow.) |
| 5(1)(g) | Biometric categorisation inferring race, political opinions, trade-union membership, religious or philosophical beliefs, sex life, or sexual orientation | Does the output infer a sensitive attribute? (Filtering and labelling of lawfully acquired biometric datasets is not categorisation.) |
| 5(1)(h) | Real-time remote biometric identification in publicly accessible spaces for law enforcement | Is it real-time, remote, public-space, and law-enforcement purpose? (Exhaustive exceptions require authorisation.) |
| 5(1)(ba) | AI-generated non-consensual intimate material (from 2 Dec 2026) | Does the system generate or manipulate intimate imagery of identifiable persons without consent? |
| 5(1)(bb) | AI-generated child sexual abuse material (from 2 Dec 2026) | Does the system generate or manipulate CSAM? |

**Screening procedure.**

1. List every inference the system makes about people, and every output it
   produces about people.
2. For each, ask whether the inference is a sensitive attribute, an emotion, a
   social score, or a criminal prediction.
3. Ask whether the context is work, education, public space, or law
   enforcement — the four context amplifiers.
4. If any answer is yes, stop feature development and escalate to counsel the
   same day.
5. Record a negative screen too: date, reviewer, system version, practices
   considered, conclusion.

**Penalty exposure.** Art. 99(3): up to **EUR 35 million or 7% of total
worldwide annual turnover**, whichever is higher. For SMEs and start-ups the
lower of the two applies. Prohibited-practice exposure cannot be cured by
transparency, consent, or a DPIA.

---

## High-risk analysis: Annex I and Annex III

### The two routes

**Art. 6(1) — Annex I (product safety).** The AI system is a safety component
of a product, or is itself a product, covered by the legislation in Annex I
Section A (medical devices, toys, lifts, radio equipment, machinery, civil
aviation, vehicles, marine equipment, pressure equipment, cableway
installations, personal protective equipment, appliances burning gaseous
fuels, measuring instruments, explosives, and related Union harmonisation
legislation). Section B products (currently machinery and others as amended)
have a narrower regime: Art. 6(1), Art. 60a, and Arts. 102–112 apply, without
the full Chapter III Sections 1–3 set.

**Art. 6(2) — Annex III (listed use areas).** The system falls into one of the
eight areas below. Annex III is about **use**, so the same model can be
high-risk in one deployment and out of scope in another.

| # | Annex III area | Typical high-risk uses |
|---|---|---|
| 1 | Biometrics | Remote biometric identification (non-prohibited), biometric categorisation by sensitive or protected attributes, emotion recognition |
| 2 | Critical infrastructure | Safety components in management/operation of critical digital infrastructure, road traffic, water, gas, heating, electricity |
| 3 | Education and vocational training | Admission, assignment, evaluation of learning outcomes, monitoring of prohibited behaviour during tests |
| 4 | Employment and worker management | Recruitment and selection, promotion, termination, task allocation, performance and behaviour monitoring |
| 5 | Access to essential services | Creditworthiness and credit scoring, life and health insurance risk assessment, emergency-call triage, eligibility for public benefits and services |
| 6 | Law enforcement | Victim/perpetrator risk assessment, polygraphs, reliability of evidence, profiling, crime prediction (within Art. 5 limits) |
| 7 | Migration, asylum, border control | Polygraphs, irregular-migration risk assessment, document authenticity, asylum application examination |
| 8 | Administration of justice and democratic processes | Judicial research and interpretation of facts and law; influencing elections or voting behaviour |

### Art. 6(3) derogation — and why it is narrower than it looks

An Annex III system is **not** high-risk if it does not pose a significant risk
of harm to health, safety, or fundamental rights, including because it does not
materially influence the outcome of decision-making. The four conditions are:

- it performs a **narrow procedural task**;
- it **improves the result of a previously completed human activity**;
- it **detects decision-making patterns or deviations** without replacing or
  influencing the previously completed human assessment;
- it performs a **preparatory task** to an assessment.

Two hard limits:

- **Profiling kills the derogation.** If the system performs profiling of
  natural persons, it is always high-risk (Art. 6(3), final sentence).
- **The burden is documentary.** The provider must assess whether the system
  is high-risk, document that assessment, and register the system under
  Art. 49(2) before placing it on the market (Art. 6(4)). A silent decision
  that "it's only a filter" is itself a compliance failure.

### Minimal documentation for a high-risk determination

- System description, version, intended purpose, reasonably foreseeable misuse.
- Annex route (I or III), area, and the specific limb relied on.
- Art. 6(3) analysis, if claimed, with the four conditions addressed
  individually and the profiling question answered explicitly.
- Affected persons and the decision the system influences.
- Human oversight design and the point at which a human can override.
- Reviewer, date, next review trigger (model change, data change, context
  change, new jurisdiction).

### High-risk provider obligations (Arts. 8–17, 43–49, 72–73)

| Article | Obligation | Evidence artifact |
|---|---|---|
| 9 | Risk management system across the lifecycle | Risk register, mitigation log, residual-risk sign-off |
| 10 | Data governance: relevant, representative, error-checked training/validation/test data | Dataset datasheet, bias testing, provenance |
| 11 | Technical documentation (Annex IV) | Technical file, version-controlled |
| 12 | Record-keeping and automatic logging | Log schema, retention config, sample exports |
| 13 | Instructions for use: identity, capabilities, limits, oversight, expected lifetime, maintenance | IFU document shipped with system |
| 14 | Human oversight by design | Oversight model, override procedure, competence requirements |
| 15 | Accuracy, robustness, cybersecurity | Test reports, red-team results, robustness metrics |
| 16 | Quality management system | QMS manual, procedures, audit records |
| 17 | Documented QMS covering compliance strategy, design control, testing, data management, incident handling | QMS evidence pack |
| 18 | Retention of documentation for 10 years | Archive policy |
| 19 | Automatically generated logs kept for at least six months (unless otherwise provided) | Log retention setting |
| 20 | Corrective actions, withdrawal, recall, information to distributors/deployers | CAPA records |
| 43 | Conformity assessment (internal control Annex VI, or notified body where required) | Assessment report |
| 47 | EU declaration of conformity | Signed declaration |
| 48 | CE marking | Marking artwork, placement record |
| 49 | Registration in the EU database | Registration ID |
| 72 | Post-market monitoring plan | PMM plan and reports |
| 73 | Serious incident reporting (2 days for widespread infringement or death; 10 days for other serious incidents; 15 days for general serious incidents) | Incident log and regulator correspondence |

### Deployer obligations (Art. 26, Art. 27)

- Use the system in accordance with the instructions for use.
- Assign competent human oversight and give that person authority and support.
- Ensure input data is relevant and sufficiently representative for the
  intended purpose, to the extent the deployer controls it.
- Monitor operation and inform the provider and, where relevant, authorities.
- Keep automatically generated logs for at least six months.
- Inform workers and their representatives before workplace deployment, and
  affected persons where the system makes or informs decisions about them.
- Cooperate with authorities; run a DPIA where GDPR requires one.
- **Art. 27 FRIA** — fundamental rights impact assessment — is mandatory for
  public bodies, private entities providing public services, and deployers of
  creditworthiness or life/health-insurance risk systems. It must describe the
  processes, the period and frequency of use, the categories of persons
  affected, the specific risks of harm, the human oversight measures, and the
  measures to mitigate those risks. Notify the market surveillance authority of
  the outcome.

### Importer and distributor duties (Arts. 23–24)

Both must verify that the system is conformant, bears CE marking, is
accompanied by the EU declaration of conformity and instructions for use, and
that the provider has appointed an authorised representative. They must not
place or supply a non-conforming system, must keep documentation for 10 years,
and must cooperate with authorities. A distributor that merely passes a system
through without inspection still has a verification duty when conformity is
visibly doubtful.

---

## Article 50 — transparency, paragraph by paragraph

Art. 50 has applied since **2 August 2026**. It is the most commonly missed
obligation because it is cheap to comply with and easy to forget. It applies
regardless of whether the system is high-risk.

| Paragraph | Who | Obligation | Practical test |
|---|---|---|---|
| **50(1)** | Provider | AI systems intended to interact directly with natural persons must be designed so those persons are informed they are interacting with an AI system, unless it is obvious to a reasonably well-informed, observant, and circumspect person in the context | Does a first-time user know within the first interaction? Is the disclosure clear, distinguishable, accessible, and given at the latest at first interaction or exposure? |
| **50(2)** | Provider (including GPAI providers) | Outputs of systems generating synthetic audio, image, video, or text must be marked in a machine-readable format and detectable as artificially generated or manipulated | Are the marking techniques effective, interoperable, robust, and reliable as far as technically feasible? Does the assistive-editing or no-substantial-alteration exception genuinely apply? |
| **50(3)** | Deployer | Deployers of emotion recognition or biometric categorisation systems must inform the natural persons exposed and process personal data in accordance with GDPR | Is there an on-the-spot notice? Is the lawful basis documented? Is the system prohibited in this context (Art. 5(1)(f)–(g))? |
| **50(4)** | Deployer | Deployers of systems generating or manipulating image, audio, or video constituting a deepfake must disclose that the content is artificially generated or manipulated; deployers publishing text to inform the public on matters of public interest must disclose AI-generated text | Is the disclosure human-visible, not only in metadata? For artistic, satirical, or fictional works, is the disclosure appropriate and non-intrusive? |
| **50(5)** | All | Information must be provided in a clear and distinguishable manner, at the latest at the time of first interaction or exposure, in an accessible format | Screen-reader tested? Localised? Not buried in a privacy policy? |
| **50(6)** | All | Art. 50 does not displace other Union or national transparency duties, and does not apply to systems authorised by law for law-enforcement purposes with appropriate safeguards | Have you checked sector rules (media, financial services, medical devices)? |
| **50(7)** | Commission / AI Office | Encourages codes of practice at Union level for detecting and labelling synthetic content | Check whether an applicable code exists and whether adherence is claimed |

### Common Art. 50 failure modes

- A line in the privacy policy is **not** a 50(1) disclosure. The disclosure
  must reach the person at the point of interaction.
- Metadata-only watermarking fails 50(4) for deepfakes: the visible disclosure
  is owed to the audience, not just to machines.
- 50(2) is a **provider** duty; a deployer cannot cure a missing machine-readable
  marking by adding a label downstream.
- The **grandfathering** for machine-readable marking of systems placed on the
  market before 2 August 2026 ends **2 December 2026**. Systems already in the
  field need a remediation plan now.
- Emotion recognition in the workplace or classroom is prohibited outright
  (Art. 5(1)(f)); a 50(3) notice does not legalise it.
- The 50(2) assistive-editing exception is narrow: it covers standard editing
  that does not substantially alter the input data or its semantics. "We only
  did light touch-ups" is a factual claim that must be testable.

### Transparency evidence pack

- Disclosure copy and placement screenshots per surface and locale.
- Watermarking/provenance specification (C2PA or equivalent), plus a sample
  verification test.
- Deepfake labelling policy and editorial workflow.
- Accessibility audit for the disclosure.
- Version log tying each release to the disclosure in force.

---

## GPAI requirements (Arts. 51–55)

GPAI obligations attach to the **model**, not the product. They have applied
since **2 August 2025**, and the Commission's fining powers under Art. 101 have
applied since **2 August 2026**. A GPAI model can sit inside a minimal-risk
product and still generate model-level duties.

### Scope

A GPAI model is an AI model trained on a large amount of data with significant
generality, able to perform a wide range of distinct tasks, and capable of
being integrated into a variety of downstream systems (Art. 3(63)). Fine-tuned
derivatives can themselves be GPAI models if they retain generality.

### Art. 51 — classification and the 10^25 FLOP test

A model is classified as **GPAI with systemic risk** where either condition is
met:

- **(a) high-impact capabilities**, with a **rebuttable presumption** where the
  cumulative compute used for training exceeds **10^25 floating point
  operations (FLOPs)**; or
- **(b) designation by the Commission**, ex officio or following a qualified
  alert from the scientific panel, on the basis of Annex XIII criteria —
  number of users, degree of autonomy, reach across the internal market,
  scalability, access to tools, modalities, and impact on critical sectors.

Operational rules:

- The threshold is **cumulative training compute**, not inference compute and
  not parameter count. Document the derivation: hardware, chip-hours, FLOPs
  per second, utilisation, and the arithmetic.
- The presumption is **rebuttable**, but only with substantiating evidence and
  a proactive notification to the Commission under Art. 52(2). Silence is not
  rebuttal.
- A model below 10^25 FLOPs is **not** automatically out of scope; Annex XIII
  designation can still capture it.
- The Commission may update the threshold by delegated act as technology
  evolves. Re-check the current figure before relying on it.

### Art. 52 — procedure

The Commission may designate a model as systemic-risk, and providers that meet
the threshold must notify the Commission **without delay and in any event
within two weeks** of the requirements being met. Keep the notification
evidence on file with the compute derivation.

### Art. 53 — obligations for all GPAI providers

1. Draw up and keep up-to-date **technical documentation** of the model,
   including its training and testing process and evaluation results
   (Annex XI).
2. Draw up, keep up-to-date, and make available to downstream providers
   **information and documentation** (Annex XII) so they can understand the
   model's capabilities, limitations, and compliance duties.
3. Put in place a **policy to comply with Union copyright law**, including
   respect for the reservation of rights under Art. 4(3) of Directive (EU)
   2019/790, and make that policy public.
4. Publish a **sufficiently detailed summary of the content used for training**,
   following the template the AI Office provides.

Free and open-source GPAI models are exempt from 53(1)(a) and (b) — but **not**
from the copyright policy or the training-content summary, and **not at all**
where the model has systemic risk (Art. 53(2)).

### Art. 54 — authorised representative

Third-country GPAI providers must appoint a Union-established authorised
representative before placing the model on the market. The mandate must cover
verification, documentation, and cooperation with the AI Office.

### Art. 55 — additional obligations for systemic-risk GPAI

1. Perform **model evaluation**, including conducting and documenting
   **adversarial testing**, to identify and mitigate systemic risks.
2. Assess and mitigate **systemic risks** at Union level, including their
   sources.
3. **Track, document, and report** serious incidents to the AI Office and
   relevant national authorities **without delay**, and inform affected
   downstream providers.
4. Ensure an **adequate level of cybersecurity protection** for the model and
   its physical infrastructure.

### Art. 56 — codes of practice

Adherence to a Commission-approved code of practice can demonstrate compliance
until a harmonised standard is published. It does not displace the underlying
legal obligation, and a code is not a safe harbour against an Art. 55(3)
incident-reporting failure.

### GPAI evidence pack

- Compute derivation memo and hardware records.
- Annex XI technical documentation.
- Annex XII downstream information, with distribution log.
- Copyright policy, public URL, and reservation-of-rights process.
- Training-content summary, published, with version history.
- For systemic risk: evaluation protocol, adversarial test results, risk
  register, incident log, cybersecurity assessment.
- Art. 52 notification receipt, if applicable.

---

## Deadline matrix

Baseline under Regulation (EU) 2024/1689 as amended by Regulation (EU)
2026/1744. The Omnibus did **not** delay the whole Act: prohibitions, Art. 50,
and GPAI enforcement are live.

| Date | What applies | Who is affected |
|---|---|---|
| **2 Feb 2025** | Art. 5 prohibitions (eight practices); Art. 4 AI literacy (as later amended) | All operators; deployers of prohibited practices must have ceased |
| **2 Aug 2025** | GPAI model obligations (Arts. 51–55, 56); governance; notified bodies; general penalty regime in force | GPAI providers, national authorities |
| **2 Aug 2026** | **Art. 50 transparency applies**; GPAI enforcement and fines (Art. 101) become enforceable | Providers and deployers of chatbots, synthetic media, emotion recognition, biometric categorisation |
| **2 Dec 2026** | Two new prohibitions (5(1)(ba), (bb)); **end of the machine-readable marking grace period** for systems placed on the market before 2 Aug 2026 | GPAI and synthetic-media providers; any legacy model still in service |
| **2 Aug 2027** | National regulatory sandbox obligations | Member States; sandbox participants |
| **2 Dec 2027** | **Annex III high-risk regime** — Chapter III Sections 1–3, conformity assessment, CE marking, registration, post-market monitoring, incident reporting | Providers and deployers of Annex III systems |
| **2 Aug 2028** | **Annex I Section A high-risk regime** | Manufacturers of AI embedded in regulated products |
| **2 Aug 2030** | High-risk systems already used by public authorities before 2 Aug 2027 (Art. 111 legacy window) | Public authorities |

Additional date discipline:

- Annex I Section B products have a narrower regime (Art. 6(1), Art. 60a,
  Arts. 102–112) — do not apply the full Chapter III set by default.
- Art. 73 incident clocks run **from awareness**, not from the end of the
  investigation: 2 days (widespread infringement or death), 10 days (other
  serious incidents), 15 days (general serious incidents).
- Art. 19 and Art. 26 log retention is **six months minimum**, which frequently
  collides with shorter default retention in observability tooling.
- Documentation retention is **10 years** from placing on the market
  (Art. 18), and it must survive vendor migration.

---

## Evidence and owner mapping

Compliance fails at the evidence layer far more often than at the
interpretation layer. Every obligation needs four attributes: **owner**,
**artifact**, **location**, and **review trigger**.

### RACI for a typical provider organisation

| Obligation family | Accountable | Responsible | Consulted | Informed |
|---|---|---|---|---|
| Role determination (Art. 3/25) | General Counsel | Compliance lead | Product, commercial | Board |
| Prohibited-practice screen (Art. 5) | General Counsel | Product counsel | ML lead, DPO | CEO |
| Risk classification (Art. 6) | Compliance lead | Product counsel | ML lead, security | General Counsel |
| Risk management (Art. 9) | CTO | ML lead | Compliance, security | Board risk committee |
| Data governance (Art. 10) | Head of Data | Data engineering | DPO, legal | Compliance |
| Technical documentation (Art. 11) | CTO | ML lead | Product | Compliance |
| Logging (Art. 12, 19) | CTO | Platform engineering | Security | Compliance |
| Instructions for use (Art. 13) | Product lead | Technical writer | Legal, support | Sales |
| Human oversight (Art. 14) | Product lead | UX + ML | Compliance, HR | Deployer customers |
| Accuracy/robustness/security (Art. 15) | CISO | Security engineering | ML lead | CTO |
| QMS (Art. 16–17) | COO | Quality manager | All functions | Board |
| Conformity assessment (Art. 43) | Compliance lead | Quality manager | Notified body | Board |
| CE marking and declaration (Arts. 47–48) | Compliance lead | Regulatory affairs | Legal | Commercial |
| Registration (Art. 49) | Compliance lead | Regulatory affairs | IT | Board |
| Post-market monitoring (Art. 72) | Product lead | Support + data | Compliance | Board |
| Incident reporting (Art. 73) | Compliance lead | 24/7 on-call | Legal, comms | CEO, regulator |
| Art. 50 disclosures | Product lead | UX + content design | Legal, accessibility | Marketing |
| GPAI documentation (Arts. 53–55) | Head of AI | Model owner | Legal, security | Board |
| FRIA (Art. 27) | DPO or compliance lead | Impact-assessment analyst | Civil-society input, legal | Senior accountable officer |

### Evidence register schema

| Field | Content |
|---|---|
| obligation_id | Stable identifier, e.g. `AIA-ART9-RMS` |
| article | Article and paragraph |
| system / model | Name and version |
| owner | Named individual, not a team alias |
| evidence | Artifact name, version, and location |
| status | not_started / in_progress / evidence_collected / reviewed / obsolete |
| due | Regulatory date or internal milestone |
| last_reviewed | Date |
| next_review | Date or trigger |
| residual_risk | Low / medium / high, with rationale |

### Review triggers

Re-run the classification and refresh evidence on any of: new model or base
model version; new fine-tuning dataset; new deployment context or country; new
affected population; new vendor or subprocessor; rebranding; change in intended
purpose; a serious incident; a regulator request; a change in harmonised
standards or codes of practice; expiry of a review date.

---

## Cross-reference: privacy-compliance

The AI Act and the GDPR overlap but do not substitute for each other. Use the
`privacy-compliance` skill for the data-protection workstream and this skill for
the AI-specific workstream.

| Question | AI Act (this skill) | GDPR (`privacy-compliance`) |
|---|---|---|
| Risk assessment | Art. 9 risk management; Art. 27 FRIA | Art. 35 DPIA |
| Legal basis for processing | Not provided by the AI Act | Art. 6, Art. 9 |
| Automated decisions | Art. 14 human oversight; Art. 26 deployer duties | Art. 22 safeguards, Art. 13(2)(f) information |
| Transparency to individuals | Art. 50 interaction and content disclosure | Arts. 12–14 privacy notice |
| Incident handling | Art. 73 serious-incident reporting (2/10/15 days) | Art. 33/34 breach notification (72 hours) |
| Vendor terms | Art. 25 allocation, Annex XII downstream information | Art. 28 processor agreement |
| Documentation | Annex IV technical file, Annex XI model file | Art. 30 records of processing |
| Cross-border transfer | Not addressed | SCCs, BCRs, EU-US DPF, TIA |

Integration rules:

- A **DPIA does not satisfy Art. 27**, and an FRIA does not satisfy Art. 35.
  Where both apply, run them as linked assessments sharing one evidence base.
- Art. 50(1) disclosure and the Art. 13 GDPR notice are different duties with
  different timing: 50(1) is owed at first interaction, not at collection.
- Art. 22 GDPR applies to solely automated decisions with legal or similarly
  significant effects; a high-risk AI system may or may not meet that test.
  Analyse separately.
- Art. 73 and Art. 33 clocks run in parallel. A single incident can require a
  72-hour GDPR notification and a 2-day AI Act notification.
- GPAI training-data summaries (Art. 53(1)(d)) are not a GDPR-compliant privacy
  notice and may themselves raise personal-data issues.

---

## Escalation boundary — not legal advice

This skill is procedural. It is not a law firm, and its output is not a legal
opinion, a conformity assessment, or a regulatory filing.

### Escalate to qualified counsel before acting when any of these is true

1. A prohibited practice under Art. 5 is suspected or alleged.
2. The Art. 6(3) derogation is the basis for shipping an Annex III system.
3. The system performs profiling of natural persons.
4. An FRIA (Art. 27) is required, or a public authority is the deployer.
5. GPAI systemic risk is asserted, rebutted, or designated.
6. A regulator, notified body, or customer auditor has made a formal request.
7. A serious incident has occurred or is suspected (Art. 73).
8. The system is a safety component under Annex I product legislation.
9. The organisation may have become a provider by rebranding or modification
   (Art. 25) and disagrees with that conclusion.
10. The analysis would support a decision to enter a market, exit a market, or
    change a product's intended purpose.
11. There is a conflict between an AI Act duty and a sectoral duty (medical
    devices, financial services, media, employment law).
12. The matter involves a non-EU entity, an authorised representative dispute,
    or a cross-border enforcement question.

### What this skill will not do

- It will not draft a legal submission, a declaration of conformity, or a
  regulator response for signature.
- It will not certify that a system is compliant.
- It will not resolve conflicts between Member State implementations.
- It will not opine on liability, damages, or the outcome of enforcement.
- It will not treat a vendor's assurance as sufficient evidence.

### Mandatory output disclaimer

Every deliverable produced with this skill must carry:

> This analysis is a procedural compliance assessment based on Regulation (EU)
> 2024/1689 as amended by Regulation (EU) 2026/1744 and publicly available
> guidance as of the date of preparation. It is not legal advice. Classification,
> derogation, and incident decisions require review by qualified counsel.
> Regulatory guidance and enforcement practice evolve; re-verify before relying
> on this analysis.

---

## Anti-patterns (pitfalls)

1. **Assuming "we don't sell AI" means out of scope.** Putting a system into
   service under your own name makes you a provider, even internally.
2. **Assuming US hosting avoids the Act.** Art. 2 catches providers and
   deployers where the output is used in the Union, and catches third-country
   providers placing on the Union market.
3. **Labeling everything minimal-risk to skip documentation.** Art. 6(4)
   requires a documented assessment and Art. 49(2) registration for Annex III
   systems claimed to be out of scope.
4. **Conflating GPAI model duties with system duties.** Model-level Arts. 51–55
   apply even when the downstream product is minimal-risk.
5. **Treating 10^25 FLOPs as a safe harbour.** Below-threshold models can be
   designated under Annex XIII; above-threshold models must notify the
   Commission.
6. **Reading the Omnibus as a general delay.** Art. 5, Art. 50, and GPAI
   enforcement are live; only the high-risk conformity regime moved.
7. **Satisfying Art. 50(1) with a privacy-policy clause.** The disclosure is
   owed at first interaction, in the interface.
8. **Marking deepfakes only in metadata.** Art. 50(4) requires a disclosure the
   audience can perceive.
9. **Assuming a vendor's CE mark covers the deployer.** Art. 26 duties and the
   Art. 27 FRIA remain with the deployer.
10. **Substituting a DPIA for an FRIA.** Different scope, different addressee,
    different output.
11. **Applying Art. 6(3) to a profiling system.** Profiling removes the
    derogation regardless of how procedural the task looks.
12. **Ignoring Art. 25 when fine-tuning or rebranding.** A new name or a changed
    purpose can transfer the entire provider duty set to you.
13. **Treating incident reporting as GDPR-only.** Art. 73 has 2/10/15-day clocks
    that are shorter than the 72-hour GDPR clock in the most serious cases.
14. **Writing technical documentation once.** Art. 11 and Art. 72 require it to
    stay current through post-market monitoring.
15. **Skipping AI literacy (Art. 4).** Staff who operate or oversee the system
    need role-appropriate literacy, and the evidence is training records.
16. **Using the GPAI training-data summary as Art. 10 data-governance evidence.**
    They answer different questions; Art. 10 is about the system's data.
17. **Missing 2 December 2026.** Legacy systems need machine-readable marking by
    then; the grace period is not indefinite.
18. **Letting a model owner self-certify the compute derivation.** The FLOP
    arithmetic must be reproducible by a second party.
19. **Treating a code of practice as a legal safe harbour.** It evidences
    compliance; it does not displace the obligation.
20. **Shipping a classification the business wants rather than the one the facts
    support.** Document the dissent; do not launder it.

---

## Verification

Before declaring an EU AI Act assessment complete, verify each item against
evidence, not memory.

### Classification verification

- [ ] Role memo exists, names the legal entity, and states the market action.
- [ ] Art. 25 reclassification analysed explicitly (branding, modification,
      purpose change).
- [ ] Art. 5 screen recorded, including the negative findings.
- [ ] Annex route identified (I or III) with the specific limb cited.
- [ ] Art. 6(3) claim, if any, addresses all four conditions and the profiling
      question.
- [ ] Art. 6(4) assessment documented and Art. 49(2) registration completed for
      derogation claims.
- [ ] GPAI status determined; compute derivation reproducible; Art. 52
      notification made where required.

### Obligation verification

- [ ] Every applicable article maps to a named owner and a dated artifact.
- [ ] Deadlines use the post-Omnibus dates (Annex III 2 Dec 2027, Annex I
      2 Aug 2028), not the original ones.
- [ ] Art. 50 disclosures verified on each surface and locale, with screenshots.
- [ ] Log retention configured for at least six months (Arts. 12, 19, 26).
- [ ] Incident runbook covers the 2/10/15-day Art. 73 clocks alongside the
      72-hour GDPR clock.
- [ ] FRIA completed where Art. 27 applies, and notified to the market
      surveillance authority.

### Quality gates

- [ ] Run `python3 scripts/classify_ai_system.py --self-test` — all fixtures
      pass.
- [ ] Run `python3 scripts/obligation_tracker.py --self-test` — sorting,
      overdue detection, and evidence-gap detection pass.
- [ ] Re-run the classifier on the actual system description and diff against
      the previous run; explain every change.
- [ ] Confirm the mandatory disclaimer appears in the deliverable.
- [ ] Confirm no conclusion exceeds the escalation boundary without counsel
      sign-off.

### Red flags that require stopping

- A prohibited practice is plausible and the team wants to "test it first".
- The only evidence for a high-risk determination is a vendor statement.
- The compute derivation cannot be reproduced.
- The FRIA is being written after launch.
- Someone proposes deleting logs to shorten retention.
- The deadline plan uses pre-Omnibus dates.

---

## Files in this skill

| Path | Purpose |
|---|---|
| `SKILL.md` | This document: procedures, article maps, pitfalls, verification |
| `scripts/classify_ai_system.py` | JSON system description → risk tier, applicable articles, deadlines; `--self-test` |
| `scripts/obligation_tracker.py` | Deadline-sorted obligation matrix with owners, evidence, status; `--self-test` |
| `evals/evals.json` | Six evaluation cases with trigger and assertion sets |
| `references/eu-ai-act-reference.md` | Extended reference: article map, annexes, deadlines, enforcement, case-law posture |
| `LICENSE` | MIT |
| `CHANGELOG.md` | Version history |

## External references

- Regulation (EU) 2024/1689 (AI Act), EUR-Lex.
- Regulation (EU) 2026/1744 (Digital Omnibus on AI), EUR-Lex.
- European AI Office guidance and GPAI code of practice.
- Annex XI (GPAI technical documentation), Annex XII (downstream information),
  Annex XIII (systemic-risk criteria).
- CEN-CENELEC JTC 21 harmonised standards work programme.
- `privacy-compliance` skill for the GDPR workstream.
