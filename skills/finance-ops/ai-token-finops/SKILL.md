---
name: ai-token-finops
description: >-
  Use when you need to track, attribute, forecast, and optimize AI token spend
  across agents — token accounting by bucket, prompt cache discipline,
  retrieval-k tuning, batch vs sync economics, retry-loop burn analysis,
  per-tenant attribution, unit economics, and budget vs forecast tracking.
version: 1.0.0
author: Skill Foundry
license: MIT
category: finance-ops
compatibility: >-
  Cross-platform: Claude Code, OpenAI Codex, GitHub Copilot, Cursor, Windsurf,
  Gemini CLI, OpenClaw, Hermes Agent, and any SKILL.md-compatible agent.
tags:
  - finops
  - tokens
  - cost-optimization
  - prompt-cache
  - unit-economics
  - token-budget
  - llm-cost
platforms:
  - claude-code
  - codex
  - cursor
  - gemini-cli
  - openclaw
  - copilot
  - windsurf
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags:
    - finops
    - token-accounting
    - prompt-cache
    - unit-economics
    - cost-attribution
    - budgeting
  related_skills:
    - saas-metrics-coach
    - financial-modeling
    - context-engineering
---

# AI Token FinOps

AI spend is not one number — it is a decomposition problem. A single "monthly
token bill" hides a half-dozen independent cost drivers, each with its own
leverage. This skill turns raw usage records into an attribution you can act on:
which bucket is burning the money, which loop is retrying itself to death, which
tenant is unprofitable, and what the next month will cost if nothing changes.

The discipline mirrors cloud FinOps, with one twist: model prices move, cache
pricing changes the shape of every calculation, and the dominant cost driver is
usually *input context you chose to send*, not output you chose to generate.
Optimize the lever you control.

## Overview

Every token spent falls into one of five buckets, and every dollar can be
reconstructed from `(bucket_tokens × price_per_token × cache_multiplier)` plus
any reasoning or multimodal surcharges. If you cannot reconstruct a bill from
your logs to within a few percent, you cannot optimize it — you are guessing.

The working loop:

1. **Instrument** — emit one JSONL record per LLM call with bucket-level token
   counts, model, cache hit/miss, latency, retry index, tenant, and feature.
2. **Attribute** — rank cost drivers by bucket, by feature, by tenant, by model.
3. **Diagnose** — find the structural waste: cache-miss churn, over-large
   retrieval-k, uncapped output, retry storms, synchronous work that should be
   batched.
4. **Fix** — apply the cheapest structural fix first, measure quality held flat,
   re-run attribution.
5. **Forecast** — project next month from current run-rate plus known changes,
   compare to budget, and set an alert threshold before you breach it.

Rule of thumb from real deployments: **60–80% of a naive agent bill is input
tokens, and 40–70% of *those* are re-sent static context that a warm prompt
cache should have discounted by 90%.** Output is usually the smaller line.
Fixing cache discipline and retrieval-k routinely cuts a bill by 60–80% with no
perceptible quality change; model downgrades and output caps are the second tier.

## Token accounting by bucket

Instrument every call with five token buckets. If your provider only reports a
lump "input_tokens", you can still approximate buckets if you control prompt
construction — count each segment yourself before sending.

| Bucket | What it contains | Typical share (naive agent) | Primary lever |
|---|---|---|---|
| `system` | System prompt, tool schemas, format rules, persona | 25–45% | Prompt cache; schema trimming |
| `tools` | Tool/function JSON schemas sent each turn | 10–30% | Load tools per-turn, not all |
| `retrieved` | RAG chunks, search results, file contents | 15–35% | Lower retrieval-k; rerank |
| `history` | Conversation turns, prior tool outputs | 15–35% | Summarize; summarize-then-truncate |
| `output` | Generated tokens incl. reasoning/thinking | 10–20% of *cost* | Output caps; max_tokens |

A worked single call, GPT-4o-class pricing (illustrative, $2.50/M input,
$10/M output):

```
system   1,800 tok × $2.50/M  = $0.00450
tools    2,400 tok × $2.50/M  = $0.00600
retrieved 6,000 tok × $2.50/M = $0.01500
history  3,200 tok × $2.50/M  = $0.00800
output     900 tok × $10/M    = $0.00900
                            ───────────
                    per call  = $0.04250
                × 40,000 calls/mo = $1,700
```

That is the entire bill model. Note the retrieved bucket is the single largest
line — 35% of cost — before you have even looked at cache behavior. If the
static system+tools prefix (4,200 tokens, ~44% of input) is cached at a 90%
discount, per-call input drops from $0.0335 to $0.0225 — a 34% total cut for
free.

**Accounting rules:**

- Count buckets *before* sending when the provider gives you only a total.
- Store `cache_read_tokens` and `cache_write_tokens` separately; they are priced
  differently (often 10% and 125% of base input respectively).
- Record `reasoning_tokens` inside output where the provider exposes them —
  they bill at output rate and can silently double output cost.
- Never store only the dollar amount. Store tokens and the price version; when
  a price changes you must be able to re-price history.
- One record per physical API call, not per logical task. Retries are calls and
  must be visible.

`scripts/token_audit.py` consumes exactly this record shape and ranks the
drivers for you.

## Prompt cache prefix discipline

Providers cache a **prefix** of your prompt: everything up to a marked
breakpoint (or, for automatic caching, the longest stable leading run). A cache
hit is priced at roughly 10% of base input; a cache *write* at ~125%. The two
rules that decide whether you get 90% savings or none:

1. **The cached prefix must be byte-identical across calls.** Any change inside
   it — even one character — invalidates the whole prefix from that point.
2. **Volatile content must sit *after* the last breakpoint.** Timestamps,
   request IDs, user names, nonces, and per-request data go at the end.

### The timestamp-above-breakpoint bug

The single most common cache killer in production agents:

```
[SYSTEM]  You are a helpful assistant. Today is 2026-11-30T14:22:07Z.
          [1,800 tokens of tool schemas and rules...]
[CACHE BREAKPOINT]
[USER]    Answer this: ...
```

The timestamp is in the *cached* region. Every call has a different second, so
every call misses, every call pays the 25% cache-*write* premium, and the bill
is *higher* than with no cache at all. We have measured teams paying 18–30% more
than uncached baseline because of exactly this.

The fix: move the volatile line below the breakpoint.

```
[SYSTEM]  You are a helpful assistant.
          [1,800 tokens of tool schemas and rules...]
[CACHE BREAKPOINT]
[USER]    Current time: 2026-11-30T14:22:07Z
          Answer this: ...
```

Now the 1,800-token prefix is stable, the first call writes it (125%), and every
subsequent call within the TTL (typically 5 minutes, refreshed on use) reads it
at 10%. Ten-call burst: uncached 10× base; fixed cache = 1.25 + 9×0.10 = 2.15×
base — a 78% input cut on that segment.

**Checklist for cache-safe prompts:**

- [ ] Nothing time-, user-, or request-varying above the breakpoint.
- [ ] Tool schemas and system rules ordered most-static-first.
- [ ] Breakpoint placed immediately after the last stable byte.
- [ ] Breakpoints within the provider's max count (often 4).
- [ ] TTL respected — a cold cache after 5 min idle costs the write premium again.
- [ ] Few-shot examples (static) above the breakpoint, dynamic few-shot below.

`scripts/cache_prefix_check.py` scans your prompt templates and flags volatile
tokens above the breakpoint automatically.

## Retrieval-k reduction with measured quality

Retrieval is the easiest bucket to over-provision. Teams set `k=20` because "more
context is better," then pay for 20 chunks per call when 5 carry the answer.

The method — never reduce k without measuring:

1. **Build a labeled eval set** of 50–200 real queries with known-correct
   answers or acceptable source sets.
2. **Measure at current k**: answer accuracy/correctness, groundedness, latency.
3. **Sweep k downward** (20→10→5→3) re-running the eval each time.
4. **Pick the knee**: the smallest k where accuracy stays within noise (≤2 pts)
   of the current value. That is your new default.
5. **Make k adaptive**: short factual queries get k=3; multi-hop/comparison
   queries get k=8. Route on query classification.

Typical result: k=20→5 cuts the retrieved bucket by 75%. If retrieved is 30% of
input and input is 70% of cost, that is a ~16% total bill cut at flat quality.
Reranking (retrieve 20, rerank, send top 5) gives the same token saving *plus*
better precision — you pay a cheap reranker instead of expensive context tokens.

**Do not** collapse k by truncating chunks mid-sentence to hit a token target;
that destroys answer quality silently and shows up as retry burn instead.

## Batch vs sync economics

Most providers offer a batch API at a **~50% discount** in exchange for
asynchronous completion (often ≤24h, usually much faster). The decision is purely
latency-tolerance:

| Workload | Batch? | Why |
|---|---|---|
| Nightly enrichment, backfills, report generation | Yes | Latency irrelevant; 50% off |
| Offline eval runs, classification of a corpus | Yes | Pure throughput |
| Interactive chat, tool-calling loops | No | Sub-second latency required |
| Anything a user is waiting on | No | — |

A hybrid is common and correct: run every non-interactive job through batch, keep
only the interactive path synchronous. One team moved 62% of monthly calls to
batch and cut blended cost 31% with zero user-facing change, because those calls
were never user-facing to begin with (nightly summaries, embedding refreshes,
eval scoring).

Batch also *shapes* your forecast: batch and sync bill separately, and batch jobs
can silently fail and be retried — reserve budget headroom for batch retries.

## Output caps strategy

Output tokens cost 4–5× input tokens on most models, and unbounded generation is
where bills quietly explode — usually via a model that "helpfully" writes a long
essay when a 3-line answer was needed.

- **Set `max_tokens` to the p95 of your eval set's answer length, plus 20%.**
  Not the model maximum. A summarizer that needs 400 tokens gets `max_tokens=500`.
- **Cap reasoning effort** where the provider exposes it (low/medium/high).
  High reasoning on a retrieval-augmented answer that does not need it is pure
  burn — reasoning tokens bill at output rate.
- **Cap per-loop**: in an agent loop, cap each turn's output; a runaway turn that
  emits 4,000 tokens and then gets discarded is a double hit.
- **Detect truncation**: a response that hits `max_tokens` is a quality failure
  and often a retry — track `finish_reason=length` rate; if it rises above ~2%,
  your cap is wrong for that task, not too low globally.

A support-bot with `max_tokens=2000` default and p95 answer of 180 tokens dropped
to `max_tokens=300`: output cost fell 74%, and the "verbose" complaints fell too.

## Retry-loop burn analysis

Retries are invisible in a per-request dashboard and enormous in a per-call one.
A task that retries 6× costs 6× and looks like one unit of work. Common causes:

- **Schema-validation retries** — model returns malformed JSON, orchestrator
  re-calls with the same prompt. Fix the schema, add a repair step, or lower
  temperature; do not just retry.
- **Rate-limit retries** — your concurrency exceeds the tier; retries stack and
  amplify load. Back off and cap concurrency rather than retrying harder.
- **Quality-loop retries** — a self-critique loop that never converges. Cap
  iterations (e.g. 3) and fall back to best-effort.
- **Tool-error retries** — the tool fails, the agent retries the whole turn
  including re-sending full context. Cache the prefix and retry only the tail.

Measure `retry_index` per call and compute **burn ratio** = total calls / unique
tasks. A burn ratio of 1.6 means 60% of your spend is retries. One team's
extraction agent ran at 2.3 (it retried full 30k-token contexts on JSON parse
errors); fixing the schema and moving to `response_format=json` brought it to 1.1
— a 52% bill cut with *better* output quality.

Instrument retries as first-class records (`attempt`, `parent_task_id`), never
fold them into the parent's cost silently.

## Per-feature / per-tenant attribution

A single bill is not actionable. Attribute every call to `feature` and `tenant`
(or `customer`, `team`, `api_key`). Then:

- **Per-feature P&L**: cost per feature / usage per feature → which feature is a
  cost center vs a value driver. Kill or cap the losers.
- **Per-tenant margin**: for multi-tenant products, revenue per tenant minus
  attributed token cost = gross margin per tenant. The top 10% of tenants by
  token spend are frequently unprofitable under flat pricing; they are your
  repricing or rate-limiting candidates.
- **Cost concentration**: usually 20% of tenants drive 70–80% of spend (Pareto).
  Find them, understand why (large docs? chatty loops? high retry?), and either
  reprice or add fair-use limits.

Attribution requires discipline: one `tenant_id` and one `feature` per call,
propagated through every retry and every sub-call in a loop. Untagged calls
("orphan spend") are a finding in themselves — if 15% of spend is unattributed,
your tagging is broken, not your model.

## Unit economics: cost per resolved ticket

The number that matters to the business is **cost per unit of value delivered**,
not cost per token. Define the unit per feature:

- Support agent → **cost per resolved ticket** = total feature cost / tickets
  resolved without human escalation.
- RAG assistant → **cost per answered query** = total cost / queries with a
  thumbs-up or accepted answer.
- Coding agent → **cost per merged PR** = total cost / PRs merged.

Worked example: a support agent costs $0.038/call, handles 2.1 calls per ticket,
resolves 71% without escalation → cost per resolved ticket = $0.038 × 2.1 / 0.71
= **$0.112**. A human-resolved ticket costs $4.80. The AI unit is 43× cheaper, so
even with a 29% escalation rate the blended economics are overwhelming — *this*
is the frame for a "should we keep doing this" conversation, not raw token spend.

Track the unit-economics trend monthly. Rising cost per resolved ticket with flat
volume means context bloat or retry creep; investigate before it compounds.

## Forecast vs budget

Forecast from **drivers**, not from last month's total:

```
forecast_cost = Σ_bucket ( projected_tokens_bucket × effective_price_bucket )
projected_tokens = current_month_tokens × growth_factor
effective_price  = price × (cache_hit_fraction × 0.10 + (1−hit) × 1.0)
                   + write_premium × write_fraction
```

Method:

1. Take trailing 3-month run-rate per feature.
2. Apply known changes: new tenant onboarding, a planned launch, a model
   migration, a k reduction. Model each explicitly.
3. Compute a P10/P50/P90 band (±20–30% on P50 is honest for a young product).
4. Compare P50 to budget. If P50 > 80% of budget, act *now* — cost fixes take
   weeks to land.
5. Set alerts at 60% / 80% / 100% of monthly budget, on *run-rate projection*,
   not on cumulative spend (which lags).

Re-forecast whenever price or model changes; a vendor price cut is a free
forecast improvement you should claim in the same month.

## The Jevons-paradox caveat

Efficiency does not automatically reduce spend. When tokens get cheaper, teams
use *more* of them: bigger context windows, more retrieval, more agents, more
retries tolerated. This is Jevons' paradox, and in AI it is real.

So state the goal explicitly. **Are you optimizing cost-per-unit (efficiency) or
total spend (budget)?** They are different targets:

- If the goal is cost-per-resolved-ticket, cheaper tokens that get you more
  attempts at harder task is a *win* even if total spend rises.
- If the goal is a fixed monthly budget, efficiency gains must be *captured* as
  reduced total spend — which means capping volume, not just price, or the
  savings leak into more usage.

Report both numbers. A team that cut per-call cost 60% but tripled call volume
cut total spend only ~15% — and should say so, because the board asked about the
bill, not the unit price.

## Worked case study: $18,400 → $3,300

A document-QA agent over a 40k-document corpus, ~52,000 calls/month.

**Baseline (month 0): $18,400.** Attribution after instrumenting:

| Bucket | Tokens/mo | Cost | Share |
|---|---|---|---|
| system | 1.9B | $4,750 | 26% |
| tools | 1.2B | $3,000 | 16% |
| retrieved | 2.6B | $6,500 | 35% |
| history | 1.0B | $2,500 | 14% |
| output | 0.16B | $1,650 | 9% |

**Findings and fixes, in order applied:**

1. **Timestamp above breakpoint** — the system prompt opened with the current
   timestamp, so *every* call missed cache and paid the write premium. Moving it
   below the breakpoint made the 1.9B-token system prefix 94% cache-read:
   $4,750 → $620. *Saving $4,130.*
2. **Tool schemas all loaded every turn** (1.2B tokens, 14 tools, most unused per
   query). Switched to per-query tool routing (load 4 relevant tools): $3,000 →
   $860. *Saving $2,140.*
3. **retrieval-k=20 with no eval** — built a 120-query labeled set, swept k;
   accuracy was flat from k=20 to k=6, dropped 3 pts at k=4. Set k=6 with rerank:
   $6,500 → $2,050. *Saving $4,450.*
4. **Retry burn 1.8** — the JSON-format extractor retried full contexts on parse
   errors. Moved to `response_format=json_schema` + one cheap repair step, capped
   at 2 attempts: effective calls −44% across all buckets. *Saving ~$1,900.*
5. **History growth** — conversation histories were unbounded. Added
   summarize-beyond-8-turns: history $2,500 → $1,400 after compounding with
   retry fix. *Saving ~$1,100 (net of summarizer cost).*
6. **Output caps** — `max_tokens` cut from 4,000 (model default) to 600 (p95 was
   340): output $1,650 → $1,050. *Saving $600.*

**After: $3,300/month** — an 82% reduction. Quality held flat on the 120-query
eval (accuracy 91% → 91.5%, within noise), and cost per resolved query fell from
$0.354 to $0.063. The two biggest wins (cache discipline, retrieval-k) cost
engineering *days*, not model downgrades, and required no quality trade.

## Anti-patterns

| # | Anti-pattern | Symptom | Fix |
|---|---|---|---|
| 1 | **Timestamp/ID above cache breakpoint** | Cache hit rate ~0%, bill *higher* than uncached | Move volatile bytes below breakpoint |
| 2 | **Optimizing on a single monthly total** | No idea which bucket/feature/tenant drives cost | Instrument buckets + tags first |
| 3 | **Reducing retrieval-k without an eval set** | Silent quality drop, then retry burn rises | Measure accuracy at each k; pick the knee |
| 4 | **Leaving `max_tokens` at the model max** | Long rambling outputs, output bucket inflated | Cap at p95 answer length + 20% |
| 5 | **Retrying full context on a tool/parse error** | Burn ratio >1.5, invisible in per-task view | Repair the tail, cache the prefix, cap attempts |
| 6 | **No `tenant_id` / `feature` tag** | "Orphan spend", can't find the unprofitable tenant | Propagate tags through every retry/sub-call |
| 7 | **Pricing the bill from last month's dollars** | Forecast misses price changes and volume shifts | Forecast from tokens × effective price |
| 8 | **Running latency-tolerant jobs synchronously** | Paying 2× for batch-eligible work | Route non-interactive work to batch API |
| 9 | **Truncating retrieved chunks to hit a token target** | Quality falls, retries rise | Reduce k, rerank — don't mid-cut chunks |
| 10 | **High reasoning effort as a default** | Reasoning tokens bill at output rate, unused | Set reasoning effort per task class |
| 11 | **Counting logical tasks, not physical API calls** | Retries and loops invisible; bill unmatchable | One record per physical call, with `attempt` |
| 12 | **Treating efficiency as budget reduction** | Per-unit cost down, total spend flat/up (Jevons) | State the target; capture savings via volume caps |
| 13 | **No cache TTL awareness** | Cold starts pay write premium repeatedly | Batch warm calls within TTL; monitor hit rate |
| 14 | **Cache-write heavy short bursts** | 1–2 calls per 5 min, all writes no reads | Disable cache below a break-even call rate |
| 15 | **Downgrading model before fixing context** | Quality loss with small savings | Cut context first; the model is often not the driver |
| 16 | **Budget alerts on cumulative spend** | Alert fires after the money is gone | Alert on run-rate projection, at 60/80/100% |

## Tooling in this skill

- `scripts/token_audit.py` — parse JSONL usage records, rank cost drivers by
  bucket/feature/tenant/model, compute cache hit rate and retry burn, emit
  prioritized savings recommendations. `--self-test` runs against a golden
  fixture.
- `scripts/cache_prefix_check.py` — scan prompt templates for volatile content
  above the cache breakpoint (timestamps, UUIDs, emails, counters, random
  values). `--self-test` included.
- `references/token-finops-guide.md` — extended guide: attribution models,
  forecasting math, and budgeting strategies.

## How to use this skill

1. If you have usage logs, run `token_audit.py` first and read the ranked
   findings — do not theorize about drivers before measuring them.
2. If cache hit rate is low, run `cache_prefix_check.py` on your templates
   before touching anything else; cache is usually the highest-leverage fix.
3. Apply fixes in cost-of-change order: cache → retrieval-k → retry → output →
   batch → model. Each step re-measure before the next.
4. Report both unit economics and total spend, and state which one the question
   was actually about.
