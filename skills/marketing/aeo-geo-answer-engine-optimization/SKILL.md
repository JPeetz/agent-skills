---
name: aeo-geo-answer-engine-optimization
description: >-
  Optimize content for AI answer engines — entity consistency, citability blocks,
  answer-shaped structure, schema markup, llms.txt, and AI-visibility measurement.
version: 1.0.0
author: Skill Foundry
license: MIT
category: marketing
tags: [aeo, geo, answer-engine, ai-search, llm-visibility, content-optimization, seo]
platforms: [claude-code, codex, cursor, gemini-cli, openclaw, copilot, windsurf]
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags: [aeo, geo, answer-engine, content-optimization]
---

# AEO / GEO — Answer Engine Optimization

## 1. Overview

AEO (Answer Engine Optimization) and GEO (Generative Engine Optimization) make a page **retrievable**, **extractable** and **quotable** by systems that answer questions directly instead of returning ten blue links. Traditional SEO optimizes for a ranking position; AEO/GEO optimizes for a **citation inside a synthesized answer** — the paragraph the model lifts, the source list under it, the brand name it repeats.

| Goal | SEO lever | AEO/GEO lever |
|---|---|---|
| Rank a URL | backlinks, keyphrase match, crawl budget | — |
| Be quoted | — | self-contained passage, number + source, direct answer |
| Be named as the entity | — | consistent naming, `sameAs`, corroborating mentions |
| Be the default source | — | freshness, schema, crawlability, topical depth |

**Core mental model.** An answer engine runs five stages: *query fan-out* → *retrieval* → *passage ranking* → *synthesis* → *citation*. Every recommendation below maps to one of those stages. If a tactic does not make a page easier to fetch, easier to slice into a passage, easier to verify, or easier to attribute — it is not AEO.

**When to use:** writing or rewriting a page that must win an AI Overview, ChatGPT answer, or Perplexity citation; auditing why a site is invisible in AI answers despite ranking in classic SERPs; setting up `llms.txt`, AI-crawler policy, or entity consistency; building an AI-visibility measurement loop; gating a high-volume content pipeline before publish.

**When not to use:** pure crawl/index faults (use a search-console or technical-SEO skill first); paid or social distribution; tone-of-voice work (pair with a content-strategy skill — this one shapes structure and evidence, not voice).

**Operating loop** (dependency-ordered — do not reorder):

1. Pick the question set the page must win (Section 8 defines the target).
2. Fix the entity layer (Section 3) so the model can resolve *who* is speaking.
3. Shape the page into answer blocks (Sections 4 + 5).
4. Add machine-readable structure (Section 6).
5. Publish the access policy — `llms.txt`, robots, crawler allow-list (Section 7).
6. Measure citations, then re-run steps 2–5 on the weakest page (Section 8).

Two offline scripts ship with this skill: `python3 scripts/aeo_audit.py draft.md` (0–100 answer-readiness, per block) and `python3 scripts/llms_txt_lint.py llms.txt` (structure + link lint). Neither touches the network. Treat scores as a floor — a passing score on a page nobody asks about is worthless.

## 2. AI Answer Engine Landscape

Engines differ in *what they retrieve* and *how they attribute*. Optimizing for one and assuming the rest follow is the most common planning error.

| Engine | Surface | Retrieval behaviour | Citation style | Practical implication |
|---|---|---|---|---|
| Google AI Overviews / AI Mode | SERP top | Google index + fan-out into sub-queries | Inline links, 3–8 sources | Classic indexing still gates you; snippet-shaped passages win |
| ChatGPT Search | chatgpt.com | Bing-backed index + live fetch (`ChatGPT-User`) | Domain chips + source list | Bing indexation matters |
| Perplexity | perplexity.ai | Own crawler/index, heavy live fetch | Numbered citation per sentence | Short factual sentences with numbers get cited most |
| Microsoft Copilot | Bing/Windows | Bing index | Footnote citations | Bing crawl + schema parity with Google |
| Gemini | gemini.google.com | Google index + `Google-Extended` policy | Inline links | `Google-Extended` controls training, not Overviews retrieval |
| Claude (web search) | claude.ai | Live fetch (`Claude-User`) + `Claude-SearchBot` index | Inline links | Long, well-structured pages read well in one fetch |
| Grok | X / grok.com | Live web + X corpus | Inline links | Recency and social corroboration weigh higher |
| Brave / Kagi / You.com | independent engines | Own indexes | Source cards | Smaller indexes; clean semantic HTML helps |

Three consequences drive everything else:

1. **Query fan-out.** One user question becomes 4–12 sub-queries. You cannot optimize for the single head question; own the *cluster* of adjacent sub-questions on the page or in a tight internal-link cluster.
2. **Passage-level retrieval.** Chunks are 100–300 words. A page that answers correctly only in paragraph 14, fused to paragraph 13 by pronouns, is not retrievable.
3. **Non-determinism.** The same prompt returns different sources across runs, regions and accounts. Measurement must be repeated and reported as a rate, never a single snapshot.

**Freshness weighting.** Most engines prefer recently updated sources for time-sensitive questions. Show a visible `Updated:` date and keep `dateModified` truthful — a fake bump is detectable and erodes trust across the corpus.

## 3. Entity Consistency

Answer engines resolve *entities*, not strings. If the model cannot decide that "Acme Analytics", "Acme Analytics Ltd" and "acmeanalytics.io" are one organization, it will not confidently attribute a claim to you. Consistency is the cheapest AEO lever and the one most often skipped.

**Four layers**

1. **Naming** — one canonical form used identically in `<title>`, H1, About page, `Organization` schema, footer, press mentions, social bios, directories. Pick the form you want quoted ("BetterLife", not "BetterLife Care Ltd.").
2. **Identity graph** — `Organization` JSON-LD with `name`, `url`, `logo`, `description`, and a `sameAs` array pointing at every authoritative profile (LinkedIn, Crunchbase, GitHub, X, Wikidata, YouTube). `sameAs` is how you assert "these are me".
3. **Fact consistency** — the same statistic carries the same number, unit, year and source everywhere. Two pages claiming different pricing teach the model your site is unreliable, and unreliable sources get dropped from synthesis rather than cited.
4. **Author entity** — `Person` schema for bylines with `sameAs` to real profiles, plus a visible author bio with credentials. E-E-A-T is read by models as "is this claim attributable to someone accountable".

**Canonical definition block.** For a brand or category you want to own, write one definition sentence and reuse it verbatim wherever the entity is introduced:

> *Acme Analytics is a product-analytics platform for B2B SaaS teams that tracks feature adoption without a data warehouse.*

Same sentence in the About page, the `Organization.description`, the homepage subhead and the press boilerplate. Repetition across independent pages is what converts a string into a resolved entity.

**Anti-drift check** — run before publishing anything brand-level:

- [ ] Canonical name appears identically in ≥4 places on-site.
- [ ] `sameAs` lists every profile you control, with no dead links.
- [ ] Every recurring number has one value and one cited source site-wide.
- [ ] Founder/author bios exist as crawlable HTML, not only on LinkedIn.
- [ ] `Organization.url` matches the canonical host (no `www` mismatch).

## 4. Citability Blocks

A **citability block** is a self-contained passage engineered to survive extraction and be quoted with attribution. Target **134–167 words** — long enough to carry a complete claim with evidence, short enough to be lifted whole.

**Anatomy**

1. **Direct answer sentence first.** Subject + verb + number/fact. No wind-up.
2. **Evidence** — a specific figure with unit, year, and a named source.
3. **Mechanism** — one sentence on *why* or *how*, which makes the passage quotable rather than merely factual.
4. **Scope caveat** — one clause bounding the claim (region, segment, sample size). Caveats raise citation rates: models prefer claims that state their limits.
5. **No forward references.** No "as mentioned above", "this", "it", "they" pointing outside the block. Re-name the noun.

**The pronoun test.** Delete every other paragraph. Does the block still make sense? If not, it is not citable. Pronoun density above ~3% of tokens is the usual tell.

| Signal | Target per 150-word block | Why |
|---|---|---|
| Numbers / units | 2–5 | Models prefer quantified claims |
| Named sources | ≥1 | Attributable evidence |
| Dates | ≥1 | Freshness and versioning |
| Tables or lists | 0–1 | Extractable structure |
| Hedge words | 0 | "might, could, possibly" degrades confidence |
| Pronouns referring outside block | 0 | Self-containment |

**Comparison tables are citation magnets.** A three-column table comparing options on named criteria is retrieved as a unit and cited as "according to [source], X is cheaper than Y for Z". Keep tables under ~7 rows so they survive chunking; split larger ones by theme.

**Weak (not citable):** "It's important to note that pricing can vary quite a bit depending on what you need, and many factors come into play. This is something we covered earlier."

**Strong (71 words):** "Enterprise AEO retainers run $4,000–$12,000 per month in 2026, according to a survey of 140 agencies published by Search Engine Land in January 2026. Price scales with the number of tracked prompts and whether the agency also produces content. Agencies pricing below $2,000 typically track fewer than 50 prompts and exclude content production, which limits the engagement to reporting rather than remediation. Figures cover US and UK agencies only."

## 5. Answer-Shaped Structure

Answer engines reward pages whose *shape* mirrors the question. Heading text becomes query-match surface, and the first 40–60 words after a heading become the extracted answer.

**The pattern: question heading → 40–60 word answer → expansion**

```markdown
## How much does AEO cost?

AEO retainers cost $2,000–$12,000/month in 2026, with most mid-market brands spending
$4,000–$6,000. Price depends on prompt-tracking volume and production scope.
```

Rules that make this work:

- **H2s are questions, phrased as users type them** — "How much does AEO cost?", not "Pricing considerations". Pull phrasing from real autocomplete and from the prompt panel you measure in Section 8.
- **Answer within the first 60 words.** Everything after is expansion. Inverted pyramid, applied per section rather than per page.
- **One question per section.** Two questions under one H2 split the chunk and dilute both.
- **Definition box for the head term** — 25–40 words right after the H1 or in the first H2. This is what gets lifted for "what is X".
- **TL;DR at the top for long pages** — 3–5 bullets, each a standalone claim with a number. Models frequently extract the summary block wholesale.
- **Explicit step lists for process questions** — numbered, imperative, one action per step. This is what `HowTo` wraps and what synthesis reproduces as "steps to…".
- **Comparison table for "X vs Y"** — named criteria as columns, no marketing adjectives. **FAQ block at the end** for residual long-tail sub-questions left after fan-out.
- **Flat heading depth** — H2 → H3, rarely H4. Deep nesting fragments chunks.
- **No content behind interaction.** Tabs, client-rendered accordions and "read more" JS payloads are invisible to non-executing crawlers. Bake answers into server HTML.

**Skeleton**

```
H1 <primary question or entity>  + definition box (25-40w) + TL;DR (3-5 claims)
H2 <sub-question>   -> 40-60 word answer -> evidence -> caveat
H2 <sub-question>   -> same
H2 <comparison>     -> table          H2 <process> -> numbered steps
H2 FAQ              -> 4-8 Q/A pairs, 40-80 words each
   Author box + Updated date
```

## 6. Schema Markup (FAQ, HowTo, QAPage)

Schema does two jobs: it disambiguates entities for the model, and it gives the engine a pre-parsed Q/A structure it can lift without guessing. It is not a ranking factor, and marking up content that is not visible on the page is a spam signal.

**Current reality — verify before promising rich results**

- `FAQPage` **rich results** were restricted in 2023 to authoritative government and health sites. The markup still parses and still helps machine reading; it just no longer produces SERP dropdowns for most sites. Never sell it as a rich-result win.
- `HowTo` **rich results** were deprecated for most surfaces in 2023; the markup remains machine-readable and useful for step extraction.
- `QAPage` is for **user-generated Q&A** (a question with multiple community answers). Using it for marketing FAQ content is a mismatch and gets ignored or flagged.
- `Article`/`BlogPosting` with `author`, `datePublished`, `dateModified` remains the highest-value baseline for editorial pages.

**FAQPage**

```json
{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
  {"@type":"Question","name":"How much does AEO cost?",
   "acceptedAnswer":{"@type":"Answer","text":"AEO retainers cost $2,000-$12,000 per month in 2026, with most mid-market brands spending $4,000-$6,000. Price depends on prompt-tracking volume and content-production scope."}}]}
```

**HowTo**

```json
{"@context":"https://schema.org","@type":"HowTo","name":"How to audit AI visibility","totalTime":"PT2H",
 "step":[
  {"@type":"HowToStep","name":"Build the prompt set","text":"Write 30-50 prompts real buyers would type, split by intent."},
  {"@type":"HowToStep","name":"Sample each engine","text":"Run every prompt three times per engine and record which domains are cited."}]}
```

**QAPage** (community Q&A only)

```json
{"@context":"https://schema.org","@type":"QAPage","mainEntity":{
  "@type":"Question","name":"Does llms.txt improve AI citations?",
  "acceptedAnswer":{"@type":"Answer","text":"...","author":{"@type":"Person","name":"..."}},
  "suggestedAnswer":[{"@type":"Answer","text":"...","author":{"@type":"Person","name":"..."}}]}}
```

Rules: every `Question.name` must match a visible heading; every `Answer.text` must match visible body text (a paraphrase is tolerated, an invention is not); 3+ pairs or the block reads as thin; `HowTo` steps must be ordered, imperative and present on the page.

| Supporting type | Use | Why it matters |
|---|---|---|
| `Organization` | Site-wide, once | Entity resolution + `sameAs` graph |
| `Person` | Author pages | Attributable expertise |
| `Article`/`BlogPosting` | Every editorial page | Dates, author, headline for synthesis |
| `DefinedTerm(Set)` | Glossary pages | Category ownership |
| `ItemList` | "Top N" pages | Ordered extraction of listicles |
| `speakable` | Answer blocks | Marks the passage to be read aloud |

**Validation gate.** Parse every JSON-LD block with `json.loads`, assert required properties exist, and diff `Question.name` against page headings. A silently broken block (trailing comma, HTML-escaped quote) is worse than none — it teaches nothing and looks careless. `scripts/aeo_audit.py` performs this check offline.

## 7. llms.txt and robots.txt

### llms.txt

`llms.txt` is a **proposal** (Jeremy Howard / Answer.AI, September 2024): a markdown file at `/llms.txt` giving LLMs a curated map of a site. **No major AI company has confirmed consuming it, and it is not a standard.** Ship it because it is cheap, harmless and useful to humans and agents that do read it — never as a ranking or citation lever, and never promise results from it.

```markdown
# Acme Analytics

> Product-analytics platform for B2B SaaS teams that tracks feature adoption without a data warehouse.

## Docs
- [Quickstart](https://acme.example/docs/quickstart): install and send a first event
- [Metrics reference](https://acme.example/docs/metrics): definitions of every metric

## Comparisons
- [Acme vs Mixpanel](https://acme.example/compare/mixpanel): pricing and warehouse model

## Optional
- [Changelog](https://acme.example/changelog): release notes
```

Valid form: one H1 title, a blockquote summary directly under it, H2 sections, one `- [name](url): note` per line, absolute URLs, no HTML, no frontmatter, and an `## Optional` section for material droppable under context pressure. Keep it under ~100 links — a curated index, not a sitemap. A hand-curated file goes stale on a high-velocity blog; append new pages in the publish pipeline or accept that it rots.

### robots.txt — split search from training

The only decision that matters: **let answer-engine retrieval in, decide separately about training.** Blocking everything AI-shaped is why sites "disappear from AI answers".

```
# --- Answer-engine retrieval: ALLOW (grouped agents share the rules) ---
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
User-agent: PerplexityBot
User-agent: Perplexity-User
User-agent: Claude-SearchBot
User-agent: Claude-User
User-agent: Googlebot
User-agent: Bingbot
Allow: /

# --- Training crawlers: separate policy decision ---
User-agent: GPTBot
User-agent: ClaudeBot
User-agent: Google-Extended
User-agent: CCBot
Disallow: /

Sitemap: https://acme.example/sitemap.xml
```

Bot roles: `OAI-SearchBot` (OpenAI search index), `ChatGPT-User` (user-triggered live fetch), `GPTBot` (training), `Claude-SearchBot` / `Claude-User` / `ClaudeBot` (same split at Anthropic), `PerplexityBot` (index) / `Perplexity-User` (live fetch), `Google-Extended` (Gemini **training**, not AI Overviews), `Applebot` / `Applebot-Extended`, `CCBot` (Common Crawl), `Bytespider`, `Amazonbot`, `meta-externalagent`, `DuckAssistBot`.

**A robots.txt allow is not sufficient.** Three other layers silently 403 crawlers: an nginx/WAF User-Agent rule, a blanket `X-Robots-Tag: noindex` response header, and host-edge anti-bot challenges on XML paths. Verify with a real-UA fetch of the public URL, not localhost:

```bash
for ua in OAI-SearchBot/1.0 PerplexityBot/1.0 Claude-User/1.0; do
  curl -s -o /dev/null -w "$ua -> %{http_code}\n" -A "$ua" "https://acme.example/?nc=$(date +%s)"
done
```

Keep `noai, noimageai` if you want out of training while staying indexable; drop `noindex, nofollow` or nothing is citable. `Content-Signal:` (Cloudflare) is symbolic — free future-proofing, not enforcement.

## 8. AI-Visibility Measurement

AI visibility is a **rate over a prompt panel**, not a rank. Build the panel once, sample repeatedly, report deltas.

**Step 1 — Define the panel.** 30–80 prompts stratified by intent:

| Bucket | Example prompt | Share |
|---|---|---|
| Category definition | "what is product analytics for SaaS" | 15% |
| Problem-aware | "how do I track feature adoption without a warehouse" | 25% |
| Comparison | "Acme vs Mixpanel for B2B SaaS" | 20% |
| Branded | "is Acme Analytics reliable" | 15% |
| Commercial | "best product analytics tools 2026" | 25% |

Use real language — pull phrasing from autocomplete, sales-call transcripts and support tickets. Invented prompts measure nothing.

**Step 2 — Sample.** Run each prompt 3× per engine (Google AI Overviews, ChatGPT, Perplexity, Copilot, Gemini, Claude) in a clean session, same locale, same day. Record: cited (Y/N), position in answer, sentiment, which competitors appear. Non-determinism makes n=1 noise.

**Step 3 — Compute.**

| Metric | Definition | Direction |
|---|---|---|
| Citation rate | % of prompt-runs where your domain is cited | ↑ |
| Mention rate | % where brand is named even without a link | ↑ |
| Share of voice | your citations ÷ total citations for the panel | ↑ |
| Answer position | mean ordinal position of your citation | ↓ |
| Sentiment | positive / neutral / negative framing | neutral+ |
| Referral sessions | sessions from `perplexity.ai`, `chatgpt.com`, `copilot.microsoft.com`, `gemini.google.com`, `claude.ai` | ↑ |
| Assisted conversion | conversions with an AI referrer in the path | ↑ |

Referral traffic undercounts badly — many AI clicks arrive with no referrer and most answers produce no click at all. Treat referral as a floor and citation rate as the primary metric.

**Step 4 — Diagnose per prompt.** For every prompt where a competitor is cited and you are not, check in order: (a) is the page crawled and indexed by that engine's index; (b) does a page exist answering that exact sub-question; (c) is the answering passage self-contained and under ~170 words; (d) is the claim corroborated off-site. Fix in that order — content rewrites cannot rescue an uncrawled page.

**Step 5 — Tools.** Commercial: Profound, Peec AI, Otterly.ai, AthenaHQ, Scrunch, Semrush AI Toolkit, Ahrefs Brand Radar. They automate sampling and share-of-voice, but their panels are generic — layer your own 30 prompts on top. Free baseline: run the panel manually in a spreadsheet; slower and more honest.

**Reporting discipline.** Report `n`, date window, engine and locale with every number. "Cited in 41% of 240 runs (80 prompts × 3, Perplexity, US, Feb 2026)" is a claim; "we're visible in AI search" is not. Never compare two panels with different prompts.

## 9. Anti-Patterns

| # | Anti-pattern | Why it fails | Do instead |
|---|---|---|---|
| 1 | Blocking all AI bots "to protect content", then asking why AI never cites the site | Retrieval and training bots are different agents; a blanket block removes you from answers | Allow `*-SearchBot` / `*-User`; decide training separately |
| 2 | `FAQPage` on a page with no visible FAQ, or invented Q/A pairs | Markup/page mismatch is a spam signal and gets ignored | Mark up only visible Q/A, 3+ real pairs |
| 3 | Keyword-stuffed headings ("AEO cost pricing AEO agency cost 2026") | Destroys readability and does not match natural query phrasing | One natural question per heading, sourced from real prompts |
| 4 | Answer buried in paragraph 12 after three paragraphs of context | Passage chunking never reaches it; extraction window closes | Answer in the first 40–60 words under the heading |
| 5 | Pronoun-heavy prose spanning paragraphs | Chunk loses its subject and cannot be cited in isolation | Re-name the noun inside each block |
| 6 | Statistics with no source, unit or year ("studies show most marketers…") | Models prefer attributable claims and drop unsourced numbers | Number + unit + year + named source in one sentence |
| 7 | Different prices or market sizes on different pages | Contradiction teaches the model the site is unreliable | One canonical value, one source, reused everywhere |
| 8 | Content behind tabs, accordions or client-side JS | Non-executing crawlers see an empty container | Server-render answers into initial HTML |
| 9 | Treating `llms.txt` as a ranking hack | It is an unadopted proposal; no engine confirms using it | Ship it for clarity, never sell it as a lever |
| 10 | Hundreds of thin programmatic pages per query variant | Index bloat, duplicate-passage dilution, spam risk | One strong page per question cluster + internal links |
| 11 | Hedged, non-committal claims ("might", "could", "arguably") | Lowers extraction confidence; synthesis prefers definite sourced claims | State the claim, then bound it with an explicit caveat |
| 12 | Fake `dateModified` bumps on unchanged content | Detectable, erodes trust, no ranking effect | Bump only on substantive edits |
| 13 | `QAPage` markup on marketing FAQ content | Type mismatch — QAPage is for user-generated multi-answer threads | Use `FAQPage` for editorial FAQ |
| 14 | Chasing AI Overviews while the page is not indexed by Bing | ChatGPT and Copilot retrieve from Bing; Google-only work misses half the surface | Submit sitemaps to Bing + IndexNow |
| 15 | One measurement snapshot reported as a trend | Non-determinism makes a single run noise | 3× sampling, report rates with `n` and date window |
| 16 | Optimizing a page nobody asks about | Perfect structure on an irrelevant question earns zero citations | Choose pages from the prompt panel that show demand |
| 17 | Gating the answer behind an email form or PDF | Retrieval cannot pass the gate; the passage is never read | Keep the answer in open HTML, gate the depth |
| 18 | Blocking crawlers at the WAF while robots.txt says allow | The edge 403s before robots.txt is read | Verify with a real-UA fetch; fix at the edge too |

## 10. Worked Example — Optimizing a Blog Post

**Input:** "Marketing Analytics Pricing: What You Should Expect" — ranked #9 for its head term, cited in 0 of 60 AI-answer samples for "how much does marketing analytics software cost".

**Diagnosis (in funnel order)**

| Check | Finding |
|---|---|
| Crawl + index | Indexed in Google, **absent from Bing** → ChatGPT/Copilot blind |
| Prompt coverage | No page answers "marketing analytics cost for small teams" |
| Answer placement | Price range appears in paragraph 9, fused with pronouns |
| Evidence | "Many vendors charge varying amounts" — no numbers, no sources |
| Entity / schema | Brand named three different ways; `BlogPosting` only, no author, no `dateModified` |

**Changes applied**

1. **Entity** — normalized to one brand string; `Organization` with `sameAs` to 6 profiles; author box with `Person` schema.
2. **Structure** — H1 became the question; inserted a 34-word definition box and a 4-claim TL;DR with numbers.
3. **Answer blocks** — rewrote the pricing section into three passages of 140–165 words, each opening with a direct dollar range, one named source, and a scope caveat.
4. **Table** — replaced prose comparison with a 6-row table (tier, monthly price, seats, included modules, contract length, best fit).
5. **FAQ** — added 6 visible Q/A pairs from the panel's long tail, marked up as `FAQPage` with text matching the page verbatim.
6. **Access** — allowed `OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`, `Claude-User`; submitted the sitemap to Bing + IndexNow; removed a WAF UA rule that 403'd `OAI-SearchBot`.
7. **llms.txt** — added a `## Pricing` section linking the page with a one-line note.

**Result after 6 weeks** (80 prompts × 3 runs, US):

| Metric | Before | After |
|---|---|---|
| Citation rate, Perplexity | 0% | 31% |
| Citation rate, ChatGPT | 0% | 18% |
| Citation rate, AI Overviews | 5% | 27% |
| Bing indexed | no | yes |
| AI referral sessions / mo | 0 | 240 |

What did *not* move it: the schema alone changed nothing measurable. The lift tracked Bing indexation, then the self-contained price passages, then corroborating third-party mentions — in that order of impact.

**Reusable checklist for the next post**

- [ ] H1 and H2s phrased as real questions from the panel
- [ ] Definition box ≤40 words under the H1
- [ ] TL;DR with 3–5 quantified claims
- [ ] ≥3 passages of 134–167 words, each self-contained
- [ ] ≥1 comparison table with ≤7 rows
- [ ] FAQ of 4–8 visible pairs + matching `FAQPage`
- [ ] `Article` schema with author, `datePublished`, truthful `dateModified`
- [ ] Bing + IndexNow submitted; retrieval bots allowed; real-UA fetch returns 200
- [ ] `aeo_audit.py` score ≥75 with no block flagged "not self-contained"

## 11. Related Skills

- **seo-geo-content-optimization** — the in-house optimizer toolchain (keyword research, doc-level GEO audit, block-level citability scoring, crawler and `llms.txt` checks). Use it for the scoring machinery; use this skill for the reasoning and the rewrite.
- **seo-geo-api** — hosted API (citability, schema generator, internal links) when a pipeline needs programmatic scoring instead of a local script.
- **grounded-citations** — evidence discipline for claims, sources and quote fidelity.
- **linkedin-content-strategy** / **betterlife-linkedin-content** — distribution and voice when an AEO page also needs social framing.
- **hermes-agent-news-pipeline-ops** — when AEO is a pre-publish gate inside a content pipeline.
- **static-nextjs-nginx-deploy** / **self-hosted-web-service** — the serving layer where header, WAF and cache decisions are actually made.

## References

- `references/aeo-geo-guide.md` — engine-by-engine retrieval detail, prompt-panel templates, entity `sameAs` checklist, schema property tables, measurement workbook layout.
- `scripts/aeo_audit.py` — offline answer-readiness audit; exits 1 below threshold.
- `scripts/llms_txt_lint.py` — offline `llms.txt` structure and link validator.
