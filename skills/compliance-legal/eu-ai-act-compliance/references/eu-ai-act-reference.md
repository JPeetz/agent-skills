# EU AI Act — Extended Reference

> **Procedural reference, not legal advice.** Article references are to
> Regulation (EU) 2024/1689 as amended by Regulation (EU) 2026/1744 (the
> Digital Omnibus on AI). Verify against EUR-Lex before relying on any
> provision in a filing, contract, or board paper.

**Consolidated as of:** 30 November 2026
**Instrument:** Regulation (EU) 2024/1689 (OJ L, 12.7.2024), in force 1 August 2024
**Amendment:** Regulation (EU) 2026/1744 (OJ 24 July 2026), in force 27 July 2026

---

## 1. Legislative status

The AI Act is a directly applicable EU regulation. It is not a directive, so
there is no national transposition to wait for; Member States designate
authorities and lay down penalties for infringements not already covered.

The 2026 amendment is the **Digital Omnibus on AI**. It made four headline
changes:

1. Deferred the Chapter III Sections 1–3 high-risk regime for Annex III
   systems to **2 December 2027** and for Annex I Section A systems to
   **2 August 2028**.
2. Moved the national regulatory-sandbox obligation to **2 August 2027**.
3. Added two prohibited practices — AI-generated non-consensual intimate
   material, Art. 5(1)(ba), and AI-generated child sexual abuse material,
   Art. 5(1)(bb) — applicable **2 December 2026**.
4. Extended the machine-readable content-marking grace period for systems
   placed on the market before 2 August 2026 to **2 December 2026**, and
   adjusted Art. 4 (AI literacy) and some administrative provisions.

What it did **not** change: Art. 5 prohibitions, Art. 50 transparency, GPAI
obligations, GPAI enforcement powers, or the general penalty regime. A plan
that treats the Omnibus as a general delay is wrong.

The amendment also narrowed the Annex I Section B regime: for Section B
products (now including machinery), only Art. 6(1), Art. 60a, and Arts. 102–112
apply, not the full Chapter III Sections 1–3 set.

---

## 2. Scope (Art. 2)

The Act applies to:

- **Providers** placing AI systems or GPAI models on the Union market,
  irrespective of establishment.
- **Deployers** established in the Union.
- **Deployers and providers in third countries** where the output produced by
  the system is used in the Union.
- **Importers and distributors** in the Union.
- **Product manufacturers** placing AI on the market together with a product.
- **Authorised representatives** of third-country providers.

Exclusions: purely personal non-professional use; military, defence and
national-security purposes; systems released under free and open-source licences
(except prohibited practices, high-risk systems, Art. 50 duties, and GPAI
transparency/copyright duties); research and development before market
placement; and public authorities in third countries using AI in international
law-enforcement cooperation under safeguards.

Practical point: "our servers are in the US" answers nothing. The test is
market placement and use of output in the Union.

---

## 3. Definitions that decide cases (Art. 3)

| Term | Operative meaning | Why it matters |
|---|---|---|
| AI system | Machine-based system designed to operate with varying levels of autonomy, inferring from input how to generate outputs such as predictions, content, recommendations or decisions that can influence physical or virtual environments | Determines whether the Act applies at all; Commission guidelines issued Feb 2025 |
| Provider | Develops or has developed an AI system/GPAI model and places it on the market or puts it into service under its own name or trademark, for payment or free | Attaches the full provider duty set |
| Deployer | Uses an AI system under its own authority other than personal non-professional activity | Attaches Art. 26, Art. 27, Art. 50(3)–(4) |
| Importer | Union-established actor placing on the market a system bearing a third-country provider's name or trademark | Art. 23 verification |
| Distributor | Supply-chain actor other than provider/importer making a system available without modifying it | Art. 24 verification |
| Placing on the market | First making available on the Union market | Starts the compliance clock |
| Putting into service | First use of a system for its intended purpose in the Union | Can trigger provider status for internal systems |
| Substantial modification | Change not foreseen in the initial conformity assessment that affects compliance or changes intended purpose | Triggers Art. 25 reclassification |
| GPAI model | Model trained on large data with significant generality, able to perform a wide range of distinct tasks and integrate into many downstream systems | Attaches Arts. 51–55 |
| Systemic risk | High-impact capabilities, presumed above 10^25 FLOPs or designated by the Commission | Attaches Art. 55 |
| Serious incident | Incident or malfunction leading to death, serious harm to health, serious and irreversible disruption of critical infrastructure, breach of fundamental-rights obligations, or serious harm to property or environment | Starts Art. 73 clocks |
| Profiling | Automated processing to evaluate personal aspects of a natural person | Removes the Art. 6(3) derogation |
| Emotion recognition | AI for the purpose of identifying or inferring emotions or intentions of natural persons on the basis of biometric data | Prohibited in work/education; Art. 50(3) elsewhere |
| Biometric categorisation | Assigning natural persons to specific categories on the basis of biometric data | Sensitive-attribute categorisation prohibited |

---

## 4. Prohibited practices (Art. 5) — full table

| Ref | Practice | Elements | Since |
|---|---|---|---|
| 5(1)(a) | Manipulative or deceptive techniques | Subliminal, purposefully manipulative or deceptive; materially distorts behaviour; impairs informed decision-making; causes or is likely to cause significant harm | 2 Feb 2025 |
| 5(1)(b) | Vulnerability exploitation | Targets age, disability, or specific social/economic situation; materially distorts behaviour; significant harm | 2 Feb 2025 |
| 5(1)(c) | Social scoring | Evaluation or classification of natural persons or groups over time based on social behaviour or known/inferred/predicted personal characteristics; social score leads to detrimental or unfavourable treatment in unrelated contexts or disproportionate to the behaviour | 2 Feb 2025 |
| 5(1)(d) | Predictive policing | Risk assessment of a natural person to assess or predict criminal offence based solely on profiling or personality traits | 2 Feb 2025 |
| 5(1)(e) | Untargeted facial scraping | Creating or expanding facial-recognition databases through untargeted scraping of internet or CCTV footage | 2 Feb 2025 |
| 5(1)(f) | Emotion recognition at work/school | Inferring emotions from biometric data in workplace or education institutions, except medical or safety reasons | 2 Feb 2025 |
| 5(1)(g) | Sensitive biometric categorisation | Categorising individuals to deduce race, political opinions, trade-union membership, religious or philosophical beliefs, sex life or sexual orientation; excludes labelling/filtering of lawfully acquired biometric datasets and law-enforcement classification of biometric data | 2 Feb 2025 |
| 5(1)(h) | Real-time public RBI for law enforcement | Real-time remote biometric identification in publicly accessible spaces for law enforcement, subject to exhaustive and narrowly construed exceptions requiring authorisation and fundamental-rights assessment | 2 Feb 2025 |
| 5(1)(ba) | NCII generation | Generating or manipulating intimate material depicting an identifiable person without consent | 2 Dec 2026 |
| 5(1)(bb) | CSAM generation | Generating or manipulating child sexual abuse material | 2 Dec 2026 |

Art. 5(2)–(7) add: the prohibitions do not affect other Union law; use of
real-time RBI requires prior authorisation by a judicial or independent
administrative authority and a fundamental-rights impact assessment; the
Commission may issue guidance; market surveillance authorities enforce.

Penalty: Art. 99(3) — up to EUR 35,000,000 or 7% of total worldwide annual
turnover, whichever is higher, with the lower of the two for SMEs and
start-ups.

---

## 5. High-risk classification

### 5.1 Route 1 — Art. 6(1) and Annex I

The system is a safety component of a product, or is itself a product, covered
by the Union harmonisation legislation in Annex I where that product must
undergo third-party conformity assessment.

Annex I Section A (indicative list): machinery; toys; recreational craft;
lifts; equipment for explosive atmospheres; radio equipment; pressure
equipment; cableway installations; personal protective equipment; appliances
burning gaseous fuels; medical devices; in-vitro diagnostic medical devices;
civil aviation; vehicles and their trailers; marine equipment; rail
interoperability; measuring instruments; fertilising products; drones.

Annex I Section B: products subject to a narrower regime — only Art. 6(1),
Art. 60a and Arts. 102–112 apply. Machinery was moved into this treatment by
the 2026 amendment. Check the consolidated annex before assuming the full
Chapter III set.

### 5.2 Route 2 — Art. 6(2) and Annex III

| Area | Detail |
|---|---|
| 1. Biometrics | Remote biometric identification (non-prohibited); biometric categorisation based on sensitive or protected attributes; emotion recognition (non-prohibited) |
| 2. Critical infrastructure | Safety components in the management and operation of critical digital infrastructure, road traffic, or supply of water, gas, heating, electricity |
| 3. Education and vocational training | Determining access/admission; evaluating learning outcomes; assessing appropriate level of education; monitoring and detecting prohibited behaviour during tests |
| 4. Employment, worker management, self-employment | Recruitment and selection, especially targeted job ads, application filtering, candidate evaluation; promotion and termination; task allocation and performance/behaviour monitoring |
| 5. Essential services | Creditworthiness and credit scoring (except fraud detection); life and health insurance risk assessment and pricing; emergency call triage and dispatch; eligibility for public assistance benefits and services |
| 6. Law enforcement | Victim risk assessment; polygraph and similar tools; reliability of evidence; profiling in criminal investigation; crime analytics and prediction (subject to Art. 5(1)(d)) |
| 7. Migration, asylum, border control | Polygraphs; risk assessment for security, irregular migration or health; document authenticity examination; asylum/visa/residence application examination |
| 8. Justice and democratic processes | Assisting judicial authorities in researching and interpreting facts and law and applying the law to concrete facts; influencing elections or referenda and voting behaviour |

### 5.3 Derogation — Art. 6(3)

An Annex III system is not high-risk where it does not pose a significant risk
of harm to health, safety or fundamental rights, including because it does not
materially influence the outcome of decision-making. The four cumulative-style
conditions:

- narrow procedural task;
- improves the result of a previously completed human activity;
- detects decision-making patterns or deviations without replacing or
  influencing the previously completed human assessment;
- performs a preparatory task to an assessment.

**Always high-risk:** any system that performs profiling of natural persons.

**Documentation duty:** the provider must assess and document the
non-high-risk conclusion and register the system under Art. 49(2). Market
surveillance authorities can demand the assessment. An undocumented conclusion
is indistinguishable from a misclassification.

### 5.4 Provider obligations, article by article

| Art. | Subject | Key content |
|---|---|---|
| 8 | Compliance with requirements | Systems must meet Chapter III Section 2 requirements, having regard to intended purpose and state of the art |
| 9 | Risk management system | Continuous iterative process across the lifecycle; identify and analyse known/foreseeable risks; estimate and evaluate; adopt targeted measures; test; residual-risk judgement |
| 10 | Data and data governance | Training, validation and test sets relevant, sufficiently representative, error-free and complete; examine possible biases; appropriate statistical properties; provenance |
| 11 | Technical documentation | Annex IV content; drawn up before placing on the market; kept up to date |
| 12 | Record-keeping | Automatic logging over the lifetime; traceability of functioning |
| 13 | Transparency and instructions for use | Identity and contact details; characteristics, capabilities and limitations; performance metrics; foreseeable misuse; human oversight measures; expected lifetime; maintenance and log requirements |
| 14 | Human oversight | Designed for effective oversight, including awareness of automation bias; ability to disregard, override or reverse; stop button or safe pause |
| 15 | Accuracy, robustness, cybersecurity | Declared accuracy levels; resilience to errors and inconsistencies; robustness to adversarial examples; cybersecurity against data poisoning, model poisoning, adversarial inputs, confidentiality attacks |
| 16–17 | Quality management system | Documented strategy for regulatory compliance, design control, testing and validation, data management, risk management, post-market monitoring, incident reporting, communication, record-keeping, resource management, supplier management |
| 18 | Retention of documentation | 10 years after placing on the market |
| 19 | Automatically generated logs | Kept at least six months unless Union or national law provides otherwise |
| 20 | Corrective actions | Non-conformity → withdrawal, recall, inform distributors, deployers, authorised representatives, importers |
| 21 | Cooperation | Provide authorities with all information and documentation required |
| 22 | Authorised representative | Mandatory for third-country providers before market placement |
| 23 | Importer obligations | Verify conformity assessment, CE marking, declaration, instructions, authorised representative; do not place non-conforming systems; retain documentation 10 years; cooperate |
| 24 | Distributor obligations | Verify CE marking, declaration, instructions, authorised representative; do not supply non-conforming systems; cooperate |
| 25 | Value-chain responsibilities | Reclassification triggers; cooperation duty between providers |
| 43 | Conformity assessment | Internal control (Annex VI) for most Annex III systems; notified body where harmonised standards are not applied or are insufficient; Annex VII for Annex I products |
| 47 | EU declaration of conformity | Drawn up per Annex V; kept at the disposal of authorities for 10 years |
| 48 | CE marking | Affixed visibly, legibly, indelibly; where not possible, on packaging or accompanying documents |
| 49 | Registration | EU database entry before placing on the market; derogation claims registered separately under Art. 49(2) |
| 72 | Post-market monitoring | Plan proportionate to the nature and risk; collect, document and analyse performance data; evaluate continuous compliance |
| 73 | Serious incident reporting | Report to market surveillance authority: 2 days for widespread infringement or death; 10 days for other serious incidents; 15 days for the general case; follow-up report where needed |

### 5.5 Deployer obligations (Art. 26) and FRIA (Art. 27)

Art. 26 duties in order:

1. Use the system in accordance with the instructions for use.
2. Assign human oversight to persons with the necessary competence, training,
   authority, and support.
3. Ensure input data is relevant and sufficiently representative, to the extent
   the deployer controls the data.
4. Monitor operation; inform the provider and authorities where the system
   presents a risk; suspend use where necessary.
5. Keep automatically generated logs for at least six months.
6. Inform workers and their representatives before putting a high-risk system
   into service at the workplace.
7. Inform natural persons subject to high-risk decisions that they are subject
   to the use of the system; where a decision is adverse, provide the reasons.
8. Cooperate with authorities.
9. Run a DPIA where required by GDPR; the FRIA is additional.

Art. 27 FRIA is mandatory for:

- public authorities and private entities providing public services;
- deployers of high-risk systems for creditworthiness assessment or
  life/health-insurance risk assessment and pricing.

FRIA content:

- description of the deployer's processes in which the system is used;
- period and frequency of use;
- categories of natural persons and groups likely to be affected;
- specific risks of harm likely to affect those categories;
- human oversight measures, including the human oversight measures indicated
  by the provider;
- measures to take if those risks materialise, including internal governance
  and complaint mechanisms.

The FRIA must be notified to the market surveillance authority. It should be
updated when the system or context changes.

---

## 6. Article 50 — consolidated reading

| Para | Actor | Duty | Notes |
|---|---|---|---|
| 50(1) | Provider | Inform natural persons that they are interacting with an AI system | Unless obvious to a reasonably well-informed, observant, circumspect person; clear and distinguishable; at latest at first interaction or exposure |
| 50(2) | Provider (incl. GPAI) | Mark synthetic audio, image, video, text in a machine-readable format and make it detectable as artificially generated or manipulated | Techniques effective, interoperable, robust, reliable as far as technically feasible; exceptions for standard editing/assistive function and for law-enforcement-authorised use |
| 50(3) | Deployer | Inform persons exposed to emotion recognition or biometric categorisation; process personal data per GDPR | Applies where the practice is not prohibited by Art. 5(1)(f)/(g) |
| 50(4) | Deployer | Disclose deepfake image/audio/video; disclose AI-generated text published to inform the public on matters of public interest | Artistic, satirical, fictional works: disclosure in an appropriate manner that does not hamper display or enjoyment; evidentiary use exception |
| 50(5) | All | Information clear, distinguishable, accessible, at latest at first interaction/exposure | Accessibility per Union and national law |
| 50(6) | All | No prejudice to other transparency duties; carve-out for authorised law-enforcement use | Sector rules continue to apply |
| 50(7) | Commission/AI Office | Encourage codes of practice on detecting and labelling synthetic content | Adherence supports but does not replace compliance |

Enforcement: national market surveillance authorities; penalty ceiling under
Art. 99(4) — up to EUR 15,000,000 or 3% of worldwide turnover, whichever is
higher.

Transitional: Art. 50(2) marking for systems placed on the market before
2 August 2026 is deferred to **2 December 2026**. The deferral covers only the
marking duty, not 50(1), 50(3) or 50(4).

---

## 7. GPAI — Arts. 51–56 and Annexes XI–XIII

### 7.1 Classification (Art. 51)

Systemic risk where:

- the model has high-impact capabilities evaluated on appropriate technical
  tools and methodologies, including indicators and benchmarks; **presumption**
  where cumulative training compute exceeds **10^25 FLOPs**; or
- the Commission designates it, ex officio or after a qualified alert from the
  scientific panel, on Annex XIII criteria.

Art. 51(2) requires the Commission to designate where the criteria are met; the
Commission may also decide not to designate despite the threshold where the
provider rebuts the presumption with substantiating evidence. Rebuttal is an
active, documented procedure, not an omission.

Annex XIII criteria: number of parameters; quality of data; compute; input
modalities; benchmarks and evaluations; number of users; degree of autonomy;
scalability; access to tools; impact on critical sectors; potential for
dissemination of harmful content; alignment/control risk.

### 7.2 Procedure (Art. 52)

- Commission may designate ex officio or on a qualified alert.
- Providers meeting the threshold must notify the Commission **without delay
  and in any event within two weeks**.
- Commission maintains a list of systemic-risk models and publishes it.
- Providers may request reassessment; Commission decides.

### 7.3 Obligations for all GPAI providers (Art. 53(1))

| Item | Detail | Annex |
|---|---|---|
| (a) Technical documentation | Training and testing process, evaluation results, architecture, training data description, compute used, energy consumption where known | Annex XI |
| (b) Downstream information | Capabilities, limitations, intended use, known risks, technical means for integration, input/output modalities, licensing terms, model version | Annex XII |
| (c) Copyright policy | Compliance with Union copyright law, including Art. 4(3) Directive (EU) 2019/790 reservation of rights; public policy statement | — |
| (d) Training-content summary | Sufficiently detailed, public, using the AI Office template | — |

Art. 53(2): free and open-source models are exempt from (a) and (b) unless they
present systemic risk. The (c) copyright and (d) summary duties always apply.

### 7.4 Authorised representative (Art. 54)

Third-country GPAI providers appoint a Union representative before market
placement. Mandate covers verification, documentation, and cooperation with the
AI Office.

### 7.5 Systemic-risk obligations (Art. 55(1))

| Item | Detail |
|---|---|
| (a) Model evaluation | State-of-the-art evaluation, including adversarial testing (red-teaming), documented; may use standardised protocols and tools |
| (b) Risk assessment and mitigation | Identify, analyse and mitigate systemic risks at Union level, including sources and likelihood |
| (c) Incident reporting | Track, document, report serious incidents to the AI Office and relevant national authorities without delay; inform affected downstream providers |
| (d) Cybersecurity | Adequate protection of the model, its parameters, and the physical infrastructure, including against unauthorised access and exfiltration |

### 7.6 Codes of practice (Art. 56)

The Commission facilitates codes of practice; adherence may be used to
demonstrate compliance until harmonised standards are published. The GPAI code
was finalised in 2025 and covers transparency, copyright, and systemic-risk
safety. A code is evidence, not a safe harbour.

### 7.7 Penalties (Art. 101)

The Commission may impose fines on GPAI providers for infringement of Arts.
53–55 of up to EUR 15,000,000 or 3% of worldwide annual turnover, whichever is
higher. Enforcement powers apply from **2 August 2026**. National authorities
retain competence for market-surveillance matters.

---

## 8. Penalty architecture (Art. 99)

| Tier | Infringement | Ceiling | SME treatment |
|---|---|---|---|
| 1 | Prohibited practices (Art. 5) | EUR 35m or 7% of worldwide annual turnover | Lower of the two amounts |
| 2 | Non-compliance with operator obligations (providers, deployers, importers, distributors, authorised representatives, notified bodies, Art. 50) | EUR 15m or 3% | Proportional ceiling; lower of amounts for SMEs/start-ups |
| 3 | Supplying incorrect, incomplete or misleading information to authorities or notified bodies | EUR 7.5m or 1% | Lower of the two amounts |

Art. 99(7) factors: nature, gravity and duration; whether the infringement was
intentional or negligent; any mitigating action; cooperation; previous
infringements; size and market share; financial benefit derived.

Penalties do not replace GDPR fines, product-safety penalties, or national
consumer-protection sanctions. The same facts can produce parallel exposure.

---

## 9. Governance and enforcement architecture

| Body | Role |
|---|---|
| European AI Office (Commission) | GPAI supervision, enforcement, codes of practice, scientific panel secretariat, market monitoring |
| European Artificial Intelligence Board | Coordination of national authorities, consistent application, advisory |
| National market surveillance authorities | High-risk systems, Art. 50, market checks, incident response, sanctions |
| Notified bodies | Third-party conformity assessment where required |
| Scientific panel of independent experts | Qualified alerts on GPAI, systemic-risk advice |
| Advisory forum | Stakeholder input |
| National regulatory sandboxes | Controlled experimentation; obligation on Member States from 2 Aug 2027 |

Enforcement tools: information requests, documentation demands, market
withdrawal orders, recall, fines, and — for GPAI — Commission decisions with
periodic penalty payments.

---

## 10. Deadline matrix (baseline, as of 30 Nov 2026)

| Date | Milestone | Practical consequence |
|---|---|---|
| 1 Aug 2024 | Entry into force | Governance structures start |
| 2 Feb 2025 | Art. 5 prohibitions; Art. 4 AI literacy; Commission guidelines on AI system definition and prohibited practices | Cease prohibited uses; training records |
| 2 Aug 2025 | GPAI obligations (Arts. 51–55); notified bodies; governance; penalties regime in force | Model documentation, copyright policy, training summary |
| 2 Aug 2026 | Art. 50 transparency; GPAI enforcement and fines (Art. 101) | Chatbot disclosures, synthetic-content marking, AI Office enforcement |
| 2 Dec 2026 | Art. 5(1)(ba)/(bb) prohibitions; end of machine-readable marking grace period | Legacy synthetic-media systems must be marked; NCII/CSAM generation prohibited |
| 2 Aug 2027 | National regulatory sandboxes | Member State obligation |
| 2 Dec 2027 | Annex III high-risk regime (Chapter III §§1–3) | Full conformity, CE, registration, post-market, incident reporting |
| 2 Aug 2028 | Annex I Section A high-risk regime | Product-embedded AI |
| 2 Aug 2030 | End of Art. 111 legacy window for public-authority high-risk systems already in use | Public authorities complete transition |

Related clocks that are not in the Act's Article 113 table:

- Art. 73: 2 / 10 / 15 days from awareness of a serious incident.
- Art. 19 and 26(6): logs retained at least six months.
- Art. 18: technical documentation retained 10 years.
- Art. 47(4): EU declaration of conformity retained 10 years.
- GDPR Art. 33: 72 hours for personal-data breaches (parallel, not substituted).

---

## 11. Interplay with other Union law

### 11.1 GDPR

| Issue | AI Act | GDPR |
|---|---|---|
| Risk assessment | Art. 9 RMS; Art. 27 FRIA | Art. 35 DPIA |
| Automated decisions | Art. 14 oversight; Art. 26 deployer duties | Art. 22 safeguards |
| Transparency | Art. 50 interaction/content | Arts. 12–14 notices |
| Incident | Art. 73 (2/10/15 days) | Arts. 33–34 (72 hours) |
| Vendor | Art. 25, Annex XII | Art. 28 processor terms |
| Records | Annex IV, Annex XI | Art. 30 ROPA |

Neither instrument displaces the other. Sequence: GDPR lawful-basis analysis →
DPIA where required → AI Act classification → FRIA where required → align
notices and incident runbooks.

### 11.2 Product safety law

For Annex I products, AI Act conformity assessment integrates with the existing
product conformity regime. The notified body may be the same; the technical
file must cover both. CE marking reflects both. Do not treat the AI Act file as
a bolt-on after the product assessment is complete.

### 11.3 Sectoral rules

- **Medical devices (MDR/IVDR):** classification under MDR governs the product;
  the AI Act adds Chapter III duties for the AI component. Clinical evaluation
  and AI Act testing should share evidence.
- **Financial services:** credit scoring is Annex III area 5; Art. 27 FRIA
  applies. Sectoral model-risk rules (EBA/ECB) continue.
- **Employment:** Annex III area 4; works-council information duties interact
  with Art. 26(7); national co-determination law may require earlier engagement.
- **Media:** Art. 50(4) deepfake disclosure interacts with the Media Freedom Act
  and national broadcast rules.
- **Consumer protection:** dark patterns and manipulative design can breach both
  the UCPD and Art. 5(1)(a).

### 11.4 International

The Act is not a treaty regime. Extraterritorial effect comes from Art. 2(1)(a)
and 2(1)(c). Adequacy decisions, the EU-US Data Privacy Framework, and mutual
recognition arrangements do not create AI Act equivalence. Third-country
providers still need a Union authorised representative.

---

## 12. Standards and guidance

- **CEN-CENELEC JTC 21** is developing harmonised standards for risk
  management, data governance, logging, transparency, human oversight,
  accuracy/robustness/cybersecurity, quality management, and conformity
  assessment. Publication status is staggered; check the current work
  programme before claiming presumption of conformity.
- **Commission guidelines** issued February 2025 on the AI system definition and
  on prohibited practices remain the primary interpretive text for Arts. 3(1)
  and 5.
- **AI Office GPAI guidance**: template for the public training-content summary,
  code of practice, and evaluation guidance for systemic-risk models.
- **Art. 6(5)** required Commission guidelines on high-risk classification;
  these are the reference point for Annex III edge cases.
- National authorities publish sector-specific guidance (e.g. financial
  supervisors on credit scoring, data protection authorities on FRIA/DPIA
  interaction). Check the relevant Member State.

---

## 13. Enforcement and case-law posture

As of 30 November 2026 there is **no published judgment of the Court of Justice
of the EU or of a national court interpreting the AI Act**. The enforceable
record is built from:

1. **GDPR enforcement** against AI providers and deployers, which establishes
   expectations on lawful basis, transparency, and automated decision-making
   that carry over into FRIA and Art. 50 practice. Notable example: the Italian
   Garante's EUR 15 million fine against OpenAI (December 2024) on transparency
   and lawful-basis grounds.
2. **Consumer-protection and unfair-commercial-practice actions** against
   manipulative interfaces and undisclosed automated processing.
3. **Product-safety enforcement** for AI embedded in regulated products, under
   the pre-existing sectoral regimes.
4. **AI Office information requests and documentation demands** to GPAI
   providers since 2 August 2026, which are administrative rather than judicial
   and rarely published in full.

Practical implications:

- Do not cite "no case law" as comfort. Regulators are building the record
  through information requests, and the first prohibition or Art. 50 case will
  set expectations quickly.
- Preserve evidence now: compute derivations, model cards, disclosure
  screenshots, FRIA drafts, incident logs. Reconstructing them after a request
  is both expensive and less credible.
- Track national market surveillance authority designations; competence and
  procedure differ by Member State, and the same product can face parallel
  inquiries.

---

## 14. Worked classifications

### 14.1 Credit scoring for SME loans

- Role: provider if the model is sold or licensed; deployer if used internally
  by a lender.
- Annex III area 5 → high-risk under Art. 6(2). No Art. 6(3) derogation where
  the score materially influences the credit decision and involves profiling.
- Provider duties: Arts. 9–17, 43, 47–49, 72–73; deadline 2 Dec 2027.
- Deployer duties: Art. 26, Art. 27 FRIA (mandatory for creditworthiness),
  Art. 50(1) if customer-facing explanation, GDPR Art. 22 safeguards.
- Evidence: data representativeness by segment, bias testing, reason codes,
  human override record, FRIA, model validation.

### 14.2 Internal CV screening tool

- Role: provider and deployer simultaneously (built and used in-house).
- Annex III area 4 → high-risk. Profiling present → no derogation.
- Key risks: Art. 10 bias in training data; Art. 14 meaningful oversight by
  recruiters; Art. 26(7) works-council information; national co-determination.
- Evidence: job-relatedness validation, adverse-impact testing, recruiter
  training, override logs, candidate notice.

### 14.3 Customer support chatbot using a third-party GPAI API

- Role: deployer of the GPAI model; provider of the chatbot system if branded
  and placed on the market.
- Art. 50(1) disclosure at first interaction; if it generates images or text
  published publicly, consider 50(2)/(4).
- No GPAI obligations unless the organisation provides the model.
- Obtain Annex XII information from the vendor; do not rely on a generic
  "GDPR compliant" statement.
- If the bot gives advice in a regulated domain (health, finance, legal), the
  downstream system may itself be high-risk or sector-regulated.

### 14.4 Open-weights model release below 10^25 FLOPs

- GPAI provider: yes. Art. 53(1)(c)/(d) apply; (a)/(b) exempt under Art. 53(2)
  if genuinely free and open-source.
- Systemic risk: not presumed; document the compute derivation and Annex XIII
  assessment.
- Art. 50(2) marking applies to generated content produced by the model's
  integrated systems; open weights do not remove the provider's marking duty
  where the provider also offers a hosted service.

---

## 15. Evidence checklist by tier

### Prohibited
- Cease-and-desist record, legal opinion, board notification, redesign memo,
  data-deletion confirmation.

### High-risk provider
- Role memo; Art. 6 assessment; Annex IV technical file; risk register; dataset
  datasheet; bias and robustness test reports; log schema; IFU; QMS manual;
  conformity assessment report; EU declaration; CE marking record; database
  registration; PMM plan; incident log.

### High-risk deployer
- Instructions-for-use acknowledgement; oversight assignment; training records;
  input-data assessment; monitoring log; six-month log retention config;
  worker/affected-person notices; FRIA and authority notification; DPIA.

### GPAI
- Compute derivation; Annex XI file; Annex XII distribution log; copyright
  policy URL; training-content summary; systemic-risk evaluation protocol;
  adversarial test results; incident reports; cybersecurity assessment;
  Art. 52 notification.

### Transparency
- Disclosure copy and screenshots per surface/locale; accessibility audit;
  provenance specification; verification test; deepfake labelling workflow;
  grandfathering remediation plan.

---

## 16. Glossary

| Term | Meaning |
|---|---|
| AI Office | Commission directorate responsible for GPAI supervision and coordination |
| Annex III | List of high-risk use areas under Art. 6(2) |
| Annex I | Product-safety legislation list under Art. 6(1) |
| CE marking | Conformity mark indicating compliance with applicable Union harmonisation legislation |
| Deployer | User of an AI system under its own authority |
| FLOP | Floating-point operation; unit of training compute |
| FRIA | Fundamental rights impact assessment (Art. 27) |
| GPAI | General-purpose AI model |
| MSA | Market surveillance authority |
| Notified body | Conformity-assessment body designated under the Act |
| Provider | Developer/market placer of an AI system or GPAI model under its own name |
| RBI | Remote biometric identification |
| Serious incident | Defined harm event triggering Art. 73 reporting |
| Systemic risk | High-impact capability tier for GPAI models (Art. 51) |

---

## 17. Source list

- Regulation (EU) 2024/1689, EUR-Lex (consolidated text).
- Regulation (EU) 2026/1744, EUR-Lex (Digital Omnibus on AI).
- Commission guidelines on the definition of an AI system (Feb 2025).
- Commission guidelines on prohibited AI practices (Feb 2025).
- European AI Office: GPAI code of practice; training-content summary template;
  evaluation guidance.
- CEN-CENELEC JTC 21 work programme.
- EDPB guidance on DPIA and automated decision-making (for the linked GDPR
  workstream).
- National market surveillance authority guidance by Member State.

> Re-verify every date and article reference before use in a filing. This
> document is a procedural aid, not legal advice.
