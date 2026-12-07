# AEO / GEO Extended Guide

Reference companion to `SKILL.md`. Use this when a page needs a diagnosis deeper
than the checklist, or when setting up a measurement program from scratch.

---

## 1. How retrieval actually works, per stage

**Query fan-out.** The engine rewrites the user question into a set of sub-queries
(e.g. "how much does AEO cost" → "AEO retainer pricing", "AEO agency cost per month",
"is AEO worth the money"). Each sub-query retrieves independently, then the synthesizer
merges results. A page wins by owning answers to *several* sub-queries in one place, not
by repeating the head term.

**Retrieval.** Two modes coexist: an inverted-index lookup (Google, Bing, Perplexity's
index) and a live fetch (ChatGPT-User, Claude-User, Perplexity-User). Index-based
retrieval depends on crawl, canonicalization and freshness. Live fetch depends only on
the URL being fast, server-rendered, and readable without JS. Pages that fail one mode
often pass the other — which is why "it works in ChatGPT but not in AI Overviews" is a
common and confusing report.

**Passage ranking.** Retrieved pages are chunked (typically 100–300 words, often on
heading boundaries) and each chunk is scored for relevance to the sub-query. Chunks are
scored *in isolation*: no page context travels with them. This is the mechanical reason
for the self-containment rule.

**Synthesis.** The model writes an answer from the top chunks. It prefers claims it can
state with a number, a date and an attributable source, and it avoids claims that
contradict other retrieved sources.

**Citation.** Attribution is a separate decision from use. A model may use a fact without
linking it. Citation is more likely when the source is (a) the apparent origin of the
statistic, (b) named in the passage itself, (c) on a domain the engine has cited before.

---

## 2. Engine-by-engine notes

### Google AI Overviews / AI Mode

- Retrieval from the standard Google index. `Google-Extended` does **not** control
  inclusion here — it controls Gemini training/grounding for other products.
- Passage selection favours content that already ranks, but the mapping is not 1:1:
  pages at position 8–20 can be pulled if they answer a sub-query cleanly.
- Structured data is read but is not a prerequisite.
- Practical: technical SEO health is a hard gate. No indexing, no Overviews.

### ChatGPT Search

- Retrieval from a Bing-derived index plus live fetch on user request.
- `OAI-SearchBot` = index crawler. `ChatGPT-User` = live fetch triggered by a user.
  `GPTBot` = model training. Blocking `GPTBot` does not affect search visibility.
- Practical: submit to Bing Webmaster Tools and IndexNow. A Google-only site is
  systematically absent from ChatGPT and Copilot.

### Perplexity

- Own crawler and index, with aggressive live fetching at query time.
- Cites per sentence, with numbered markers. Sentences that carry a number and a named
  source are cited at a much higher rate than narrative sentences.
- Practical: `PerplexityBot` (index) and `Perplexity-User` (live). Allow both.
  Short, dense, factual paragraphs outperform long discursive ones.

### Microsoft Copilot

- Bing index, footnote-style citations.
- Practical: same lever as ChatGPT — Bing crawl plus schema parity.

### Claude (web search)

- Live fetch driven by `Claude-User`; `Claude-SearchBot` for indexed retrieval;
  `ClaudeBot` for training.
- Practical: pages that render fully in one fetch and fit a large context window do
  best. Excessive pagination and lazy-loading hurt.

### Grok

- Live web plus the X corpus. Recency and social corroboration carry more weight than
  in the other engines.
- Practical: publish dates, and get the claim repeated by a credible third party.

---

## 3. Prompt panel template

Store as CSV/Sheets with one row per prompt. Minimum columns:

| Column | Example | Notes |
|---|---|---|
| `prompt_id` | P023 | stable id, never reused |
| `bucket` | comparison | definition / problem / comparison / branded / commercial |
| `prompt` | acme vs mixpanel for b2b saas | verbatim user language |
| `source` | sales-call 2026-01-11 | where the phrasing came from |
| `priority` | high | ties to revenue |
| `engine` | perplexity | one row per prompt×engine, or a separate runs sheet |
| `run_date` | 2026-02-02 | |
| `cited` | Y | your domain present |
| `position` | 2 | ordinal in the answer |
| `sentiment` | neutral | positive / neutral / negative |
| `competitors_cited` | gartner.com; mixpanel.com | semicolon list |
| `notes` | cites Gartner for pricing | what the answer actually said |

**Sampling rules**

- 3 runs per prompt per engine, same day, clean session, fixed locale.
- Never sample while logged into a brand account (personalization).
- Record the raw answer text for any run you intend to quote internally.
- Keep the panel frozen for at least a quarter; changing prompts invalidates the trend.

**Minimum viable panel:** 30 prompts × 3 engines × 3 runs = 270 observations per cycle.
Weekly cadence is enough; daily is noise amplification.

---

## 4. Entity checklist (`sameAs` and beyond)

Ship `Organization` JSON-LD site-wide:

| Property | Required | Notes |
|---|---|---|
| `@type` | yes | `Organization` (or a subtype like `Corporation`) |
| `name` | yes | canonical string, identical everywhere |
| `url` | yes | canonical host, one `www` policy |
| `logo` | yes | absolute URL, ≥112×112 |
| `description` | yes | one sentence, reused as the definition block |
| `sameAs` | yes | array of authoritative profile URLs |
| `founder` | recommended | `Person` with its own `sameAs` |
| `foundingDate` | optional | corroborates the entity timeline |
| `contactPoint` | optional | supports support-intent queries |

`sameAs` targets worth claiming (only if you actually control them):

- LinkedIn company page
- Crunchbase profile
- GitHub organization
- X / Mastodon / Bluesky
- YouTube channel
- Wikidata item (create one if the entity is notable enough; do not spam)
- Industry directories relevant to the category (G2, Capterra, Clutch)

**Corroboration outside your domain** is what actually resolves an entity. Three
independent, credible mentions that use the canonical name and a consistent description
do more than any amount of on-site markup. Prioritise: one industry directory, one
podcast or conference bio, one press or partner page.

---

## 5. Schema property reference

### FAQPage

| Property | Type | Rule |
|---|---|---|
| `mainEntity` | `Question[]` | 3+ entries; each must be visible on the page |
| `Question.name` | string | the question, matching the visible heading |
| `Question.acceptedAnswer` | `Answer` | exactly one accepted answer |
| `Answer.text` | string | visible answer text; 40–80 words works best |

Do not use `FAQPage` on a page where the FAQ is not visible, and do not duplicate the
same question twice to inflate the count.

### HowTo

| Property | Type | Rule |
|---|---|---|
| `name` | string | the task, e.g. "How to audit AI visibility" |
| `totalTime` | ISO 8601 duration | optional but useful |
| `step` | `HowToStep[]` | ordered, imperative, each `text` visible on the page |
| `tool` / `supply` | array | optional, only if the page lists them |

### Article / BlogPosting

| Property | Type | Rule |
|---|---|---|
| `headline` | string | ≤110 chars, matches H1 |
| `author` | `Person` | with `name` and ideally `url`/`sameAs` |
| `datePublished` | ISO date | truthful |
| `dateModified` | ISO date | truthful; bumps only on substantive edits |
| `image` | URL | absolute, ≥1200px wide |
| `publisher` | `Organization` | with `logo` |

### QAPage

Only for pages where a question has multiple community answers. Requires
`mainEntity.acceptedAnswer` and/or `mainEntity.suggestedAnswer[]` with `author` on each.
Marketing FAQ content marked as `QAPage` is a type mismatch.

---

## 6. Measurement workbook layout

Three sheets:

1. **`prompts`** — the frozen panel (Section 3 template).
2. **`runs`** — one row per observation; append-only; never edit history.
3. **`summary`** — pivot of `runs`: citation rate, share of voice, mean position, per
   engine and per bucket, with the date window in a header cell.

Formulas that matter:

```
citation_rate   = COUNTIFS(runs.cited,"Y", runs.engine,$E2, runs.date,">="&$B$1) / COUNTIFS(...)
share_of_voice  = your_citations / (your_citations + competitor_citations)
mean_position   = AVERAGEIFS(runs.position, runs.cited,"Y", ...)
```

Report deltas only when both windows used the same panel version. Store the panel
version in a cell and stamp it on every report.

**Presentation rule:** one chart per engine, citation rate on the y-axis, weeks on the
x-axis, with `n` annotated. Never present a single-week bar as a trend.

---

## 7. Diagnostic decision tree

```
Not cited for a prompt
├── Is the URL indexed by that engine's index?
│   ├── No  → fix crawl: robots, WAF/UA wall, X-Robots-Tag, sitemap, IndexNow/Bing
│   └── Yes ↓
├── Does a page exist that answers this exact sub-question?
│   ├── No  → create it (one page per question cluster), or extend an existing page
│   └── Yes ↓
├── Does the answering passage survive extraction alone?
│   ├── No  → rewrite to 134-167 words, name the noun, add number + source + caveat
│   └── Yes ↓
├── Is the claim corroborated by an independent source?
│   ├── No  → earn a citation/mention off-site (directory, press, partner, data study)
│   └── Yes ↓
└── Is the brand entity resolved?
    ├── No  → canonical naming, sameAs graph, author bios, consistent stats
    └── Yes → the engine simply prefers a competitor; differentiate the claim
```

Work top to bottom. Teams habitually start at step 3 (rewriting prose) when the real
blocker is step 1 (never crawled).

---

## 8. Common failure signatures

| Symptom | Most likely cause | First check |
|---|---|---|
| Visible in ChatGPT, absent in AI Overviews | Bing indexed, Google not — or vice versa | `site:` query per engine |
| Cited for branded prompts only | No page answers unbranded sub-questions | prompt panel coverage |
| Cited but never linked | Claim appears in passage without a named source | source markers in block |
| Competitor cited for your own comparison | Comparison lives on a third-party page only | publish your own X-vs-Y page |
| Citation rate falls after a redesign | Answers moved behind tabs/JS or below the fold | raw HTML fetch |
| Sudden drop across all engines | `noindex` header, WAF rule, or robots change | real-UA fetch + headers |
| Numbers cited incorrectly | Contradictory figures across the site | grep every instance of the stat |

---

## 9. Sources and standards to cite in client work

- Google Search Central — structured data docs for `FAQPage`, `HowTo`, `Article`
  (rich-result eligibility changes are documented there first).
- `llmstxt.org` — the llms.txt proposal text (treat as a proposal, not a standard).
- OpenAI, Anthropic, Perplexity and Apple crawler documentation — the authoritative
  list of bot user-agents and their stated purposes.
- Cloudflare's Content Signals policy — the `Content-Signal:` directive proposal.
- Bing Webmaster Guidelines + IndexNow — required for ChatGPT/Copilot visibility.

Verify the current state of each before repeating a claim to a client: rich-result
eligibility and bot behaviour both change without announcement.
