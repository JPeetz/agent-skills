# Token FinOps — Extended Reference

Attribution models, forecasting math, and budgeting strategies for AI token
spend. This is the reference companion to `SKILL.md`; the skill states the
rules, this file shows the mechanics and the numbers behind them.

---

## 1. Why token spend resists ordinary cost control

Cloud infrastructure cost is roughly `instances × time × rate` — visible,
metered per hour, and attributable to a workload. Token spend is
`calls × (context_sent + output_generated) × rate`, where every factor is chosen
by your code at request time. It is a *software design* cost, not a capacity
cost. Consequences:

- Cost is decided by what you put in the prompt, which changes every deploy.
- Rates change underneath you (model upgrades, cache pricing, batch discounts).
- A single retry loop can multiply cost 2-6× invisibly.
- The unit of work (a "ticket", a "query") spans multiple calls with different
  context sizes.

So the practice is instrumentation-first. Without per-call, bucket-level logs,
any "optimization" is a guess about where the money went.

---

## 2. The bucket model in detail

Five buckets, each with a distinct cost structure and owner:

| Bucket | Grows with | Owner | Fixed/variable | Lever |
|---|---|---|---|---|
| system | prompt version | prompt engineer | fixed per call | cache, trim |
| tools | tool count | platform eng | fixed per call | per-turn routing |
| retrieved | k × chunk size | RAG/retrieval eng | per query | k, rerank, chunk policy |
| history | turn count × turns | product eng | per conversation | summarization, windowing |
| output | task generosity | prompt + product | per call | max_tokens, reasoning effort |

Two structural properties matter:

1. **system + tools are a nearly-fixed prefix.** Across a workload they are the
   same bytes every call. That is precisely what a prompt cache is for, and why
   cache discipline is the highest-leverage, lowest-risk fix. You are not
   changing behavior, only where the breakpoint sits.
2. **retrieved + history are the elastic part.** They scale with query
   complexity and conversation length. This is where retrieval-k tuning and
   history summarization bite, and where quality risk lives — so they require an
   eval set before changing.

### Reconstructing a bill

For each record:

```
cost = Σ_bucket tokens_b × rate_b
       − cache_read_tokens × (rate_input − rate_cache_read)
       + cache_write_tokens × (rate_cache_write − rate_input)
```

`scripts/token_audit.py` implements exactly this. If your reconstruction is
within ~2% of the provider invoice, your instrumentation is trustworthy and you
can attribute. If it is off by 20%, you are missing calls (async/streaming,
retries, embedding calls) — find them before optimizing.

### The missing-calls audit

Common sources of unattributed spend:

- Embedding calls (often billed separately from chat calls).
- Streaming responses where the client aborts mid-stream.
- Batch jobs recorded in a different log.
- Internal evals and dev traffic on the same key.
- Retries logged as part of the parent rather than as their own record.

Reconcile invoice vs. reconstructed total monthly. Any gap above 3% is a finding.

---

## 3. Attribution models

Attribution answers "who/what spends the money." Four models, used together:

### 3.1 Direct attribution (default)

Each call carries `tenant_id` + `feature`. Cost is summed by tag. Requires
propagation through retries and sub-calls in agent loops. This is the only model
that supports per-tenant margin, so get it right first.

Failure mode: orphan spend. If >5% of cost is untagged, fix tagging before
trusting any per-tenant number — an untagged call is usually a retry or a tool
sub-call that silently escaped.

### 3.2 Proportional / shared-cost allocation

Some cost is genuinely shared: a shared embedding index, a shared system prompt
warmed once, a gateway. Allocate shared cost by a driver:

- By call count (simple, fair for similar queries).
- By input tokens (fairer when query sizes vary widely).
- By output tokens (fair when the expensive part is generation).
- By revenue (for a portfolio view — but do not use revenue to decide
  engineering priorities; use tokens).

State the allocation basis on any per-tenant P&L. A tenant that looks
unprofitable under call-count allocation may be fine under token allocation.

### 3.3 Marginal attribution

What does the *next* unit cost? Useful for pricing and for deciding whether to
add a tenant. Marginal cost ≈ variable tokens (retrieved + output + non-cached
input) at current rates. Fixed prefix cost is shared and should not be loaded
onto a single tenant's marginal calculation.

### 3.4 Causation vs. correlation in retries

A retry's cost "belongs" to the task that triggered it, but the *cause* may be a
flaky tool, a bad schema, or a rate limit. Attribute retry cost to the task
(marginal) but count retry *frequency* against the cause (schema/tool) so the fix
lands in the right place. The audit reports both: burn ratio per workload and
retry share overall.

---

## 4. Prompt cache economics, quantified

Cache pricing is typically: read ≈ 10% of input, write ≈ 125% of input, TTL ~5
minutes (refreshed on use, provider-dependent).

Break-even: cache pays off when
`write_premium × 1 + read_discount × (n−1) < n × base`, i.e. when the number of
calls reusing the prefix within the TTL exceeds ~1.5. In practice:

- A burst of ≥3 calls sharing a static prefix: cache wins clearly.
- A single call every 5+ minutes with no reuse: cache loses (write premium, no
  reads). Disable it or batch the calls together.
- A prefix that changes per user (name/email above breakpoint): cache is
  strictly worse than off.

### Worked cache table (per 1,000 calls, 2,000-token static prefix, $2.50/M input)

| Scenario | Effective input cost | vs. no cache |
|---|---|---|
| No cache | 2,000 × 1,000 × $2.50/M = $5.00 | baseline |
| Correct cache (1 write, 999 reads) | (2,500 + 999×200)×$2.50/M ≈ $0.51 | −90% |
| Timestamp above bp (all writes) | 1,000 × 2,500 × $2.50/M = $6.25 | +25% |
| Per-user name above bp, 1 call/user | same as all-writes | +25% |

The third and fourth rows are the "caching made it worse" cases. They are
common and entirely preventable by placement.

### Cache-safe prompt layout

```
[static persona + rules]           ← cached
[static tool schemas, ordered]     ← cached
[static few-shot]                  ← cached
{{cache_breakpoint}}               ← last stable byte
[current time / user / request]    ← volatile
[retrieved chunks]                 ← volatile (changes per query)
[history]                          ← volatile
[user question]                    ← volatile
```

Order static-most-first. Keep breakpoints within the provider limit (often 4),
placing them at natural segment boundaries if you have several static regions.

---

## 5. Retrieval-k and the quality knee

Retrieval cost is `k × avg_chunk_tokens × rate`. It dominates when k is large.
The knee-finding method:

1. Labeled eval set: 50–200 queries, each with an acceptable answer or source
   set. Small but representative beats large but skewed.
2. Baseline at current k: accuracy / groundedness / latency.
3. Sweep k ∈ {current, 10, 8, 6, 5, 4, 3}. Re-run eval each time.
4. Knee = smallest k whose accuracy is within tolerance (≤2 points) of baseline.
5. Route adaptively: simple factual queries → low k; multi-hop → higher k.

Typical curve (illustrative accuracy by k, 120-query set):

| k | Accuracy | Retrieved tokens/query | Relative cost |
|---|---|---|---|
| 20 | 91.0% | 6,000 | 1.00 |
| 10 | 91.2% | 3,000 | 0.50 |
| 6 | 91.0% | 1,800 | 0.30 |
| 5 | 90.6% | 1,500 | 0.25 |
| 4 | 88.1% | 1,200 | 0.20 |
| 3 | 85.4% | 900 | 0.15 |

The knee is k=6 (or 5 within tolerance). Going to k=3 costs 5.6 accuracy points
— that is the silent quality loss that shows up later as retries or escalations.
Reranking (retrieve 20, rerank, keep top 5) preserves precision at the low-k cost
by paying a cheap reranker call instead of expensive context tokens.

---

## 6. Batch vs. sync: the decision rule

Batch APIs trade latency for ~50% discount. Rule: **if no human is waiting, it is
batch-eligible.** Classify every endpoint:

| Endpoint class | Latency budget | Route |
|---|---|---|
| Interactive chat / tool loop | < 2 s | sync |
| Async job queue (summaries, enrichment) | minutes–hours | batch |
| Nightly / scheduled | hours | batch |
| Eval / backfill / corpus labeling | hours | batch |
| Webhook-triggered user action | seconds | sync |

Blended cost after routing depends on the batch share: if `b` of calls are
batch-eligible, blended rate = `(1−b) × sync + b × 0.5 × sync`. At b=0.6,
blended is 0.70× sync — a 30% cut with no UX change. Budget for batch retries:
batch failures retry silently; reserve ~5% headroom.

---

## 7. Output caps and reasoning effort

Output is priced 4–5× input. Two controls:

- **max_tokens = p95 answer length + 20%**, per feature. Not the model max.
  Track `finish_reason=length` rate; >2% means the cap is wrong for that feature.
- **Reasoning effort** (where exposed): low/medium/high. High reasoning bills at
  output rate and can double output cost. Set it per task class; do not default
  to high.

A summarizer with p95 180 tokens and `max_tokens=2000` wastes up to 1,800 tokens
per call in the worst case and encourages verbosity in the median. Cutting to 300
reduced output cost ~74% in one measured deployment and *improved* user
satisfaction ("less rambling").

---

## 8. Retry burn analysis

Burn ratio = physical calls / logical tasks. Above ~1.3 is worth investigating;
above 1.5 is a major line item.

| Cause | Signature | Fix |
|---|---|---|
| JSON parse errors | attempt>1 with schema validation failures | `response_format=json_schema`, one repair step |
| Rate limits | bursts of attempt>1 at high concurrency | cap concurrency, exponential backoff |
| Quality loops | attempt climbing 1..N with self-critique | cap iterations, best-effort fallback |
| Tool errors | attempt>1 correlated with one tool | fix tool, retry tail only |
| Truncation retries | finish_reason=length then attempt>1 | raise cap for that feature |

Key insight: a retry that re-sends the full context pays for the whole context
again. If the prefix is cached, the retry pays only for the tail — so cache
discipline and retry control compound. Conversely, a retry that misses cache
because of a timestamp above the breakpoint pays the write premium *every
attempt*.

---

## 9. Forecasting methods

Three methods, increasing sophistication:

### 9.1 Run-rate extrapolation (fast, low effort)

`forecast = trailing_30d_cost × (days_in_month / 30) × growth_factor`.
Fine for stable workloads; wrong whenever volume or price changes.

### 9.2 Driver-based forecast (recommended)

```
for each feature f:
    calls_f   = calls_last_month_f × volume_growth_f
    tokens_f  = calls_f × avg_bucket_tokens_f          (per bucket)
    price_f   = rate × (hit_rate × 0.10 + (1−hit_rate))  (input buckets)
    cost_f    = Σ_bucket tokens_f,b × price_f,b + output_tokens × rate_out
total = Σ_f cost_f × (1 + batch_retry_headroom)
```

This makes each assumption explicit (volume growth, hit rate, price) so a
forecast review is a review of assumptions, not of a single number.

### 9.3 Scenario band (for planning)

Produce P10/P50/P90:

- P50: base driver forecast.
- P90: volume +20%, hit rate −20 pts (cache regression), one model price increase.
- P10: planned k reduction lands, hit rate recovers, one feature retired.

Present P50 against budget and P90 as the exposure. A forecast without a band is
a guess wearing a suit.

### Re-forecast triggers

- Model or price change (vendor announcement).
- Launch of a new tenant or feature.
- Cache hit-rate shift >10 pts week over week.
- Burn ratio shift >0.2.

Re-forecast within the same month; do not wait for month-end to discover a miss.

---

## 10. Budgeting strategies

### 10.1 Fixed monthly budget

Simplest: one cap per tenant/feature. Risk: Jevons — efficiency gains are spent
on more usage. Pair with volume caps, not just price fixes.

### 10.2 Unit-cost budget (recommended for products)

Budget on **cost per unit of value**, e.g. "cost per resolved ticket ≤ $0.15" or
"token cost ≤ 12% of tenant revenue." This survives volume growth and aligns
engineering to efficiency rather than throttling. Track alongside total spend so
the CFO still sees the dollar line.

### 10.3 Envelope + allocation

A total envelope (e.g. $60k/quarter) split across features/tenants by forecast.
Teams own their envelope; overruns require a trade. Works when features are owned
by distinct teams.

### 10.4 Tiered alerts on run-rate projection

Alert at 60% / 80% / 100% of monthly budget **projected from current run-rate**,
not on cumulative spend. Cumulative alerts fire after the money is spent; run-rate
projections fire while there is still time to act. Pair a 100% hard cap with a
graceful degradation path (lower k, cheaper model, batch) rather than a hard
failure.

---

## 11. Model tiering and the downgrade trap

Downgrading the model is often the *last* thing to try, because it trades quality
for cost linearly, while cache and retrieval fixes are near-free on quality.
Order of operations:

1. Cache discipline (free quality, big saving).
2. Retrieval-k + rerank (measured quality, big saving).
3. Retry control (improves quality, big saving).
4. Output caps + reasoning effort (neutral/small quality, medium saving).
5. Batch routing (free quality, medium saving).
6. Model tiering (quality risk, medium saving).
7. Fine-tuning a smaller model (capex, quality risk, large saving at scale).

Only after 1–5 should you consider trading model quality for price. In the case
study, steps 1–4 delivered 82% of the savings with quality held flat; a model
downgrade would have added risk for a fraction of the remaining budget.

---

## 12. The Jevons-paradox caveat, in practice

Cheaper tokens invite more use. When you report savings, be explicit:

- **Cost-per-unit down, total flat:** you optimized efficiency; volume ate it.
  This is fine *if* the goal was unit economics — say so.
- **Cost-per-unit flat, total down:** you capped volume. This is the budget win.
- **Both down:** ideal; usually requires both efficiency and volume discipline.

Never present a per-call cost reduction as a bill reduction unless volume is held
flat. The board's question ("why is the bill up?") is about total spend; answer
that question with total spend, and answer "are we efficient?" with unit cost.

---

## 13. Putting it together: a 30-day plan

Week 1 — instrument and attribute.
- Emit bucket-level JSONL with tenant/feature/task/attempt tags.
- Reconcile reconstruction to invoice within 3%.
- Run `token_audit.py`; publish the ranked drivers.

Week 2 — cache and retry.
- Run `cache_prefix_check.py` on all prompt templates; fix breakpoints.
- Diagnose burn ratio; fix the top retry cause.
- Re-measure: expect 30–50% total cut if cache was broken.

Week 3 — retrieval and output.
- Build the eval set; sweep k to the knee; add rerank.
- Set per-feature output caps and reasoning effort.
- Re-measure quality held flat.

Week 4 — routing and budget.
- Move batch-eligible endpoints to batch.
- Publish unit economics and a driver-based forecast with P10/P50/P90.
- Set run-rate alerts at 60/80/100% of budget.

This sequence is deliberately ordered by cost-of-change and quality risk. Each
week re-measures before the next; never stack two unmeasured changes, or you
cannot attribute the result.

---

## 14. Reference figures (directional, verify against your contract)

| Figure | Typical range | Note |
|---|---|---|
| Input share of bill (naive agent) | 60–80% | output is the smaller line |
| System+tools share of input | 40–50% | cache target |
| Cache read price | ~10% of input | provider-specific |
| Cache write price | ~125% of input | provider-specific |
| Cache TTL | 5 min, refreshed on use | batch calls within TTL |
| Batch discount | ~50% | async, hours-to-day |
| Retrieval-k knee | 5–6 (from 20) | workload-specific; measure |
| Retry burn acceptable | < 1.3 | >1.5 is a major line |
| Output share | 15–25% of cost | can spike via reasoning |
| Cost reduction from cache fix alone | 25–45% | when cache was broken |
| Full optimization (cache+retrieval+retry+output) | 60–82% | quality held flat |

These are directional medians from production deployments, not survey-exact
benchmarks. Use them to sanity-check a result, and replace them with your own
measured figures as soon as you have two months of history.
