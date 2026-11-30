# Context Engineering: Extended Guide

Companion to `SKILL.md`. The skill gives the decisions and the audit; this
document gives the depth — mechanism, algorithms, patterns, worked cases, and
the measurement method. Read it when you are designing a context pipeline rather
than applying a quick fix.

---

## 1. Why context is a budget: the mechanics

### 1.1 Prefill, attention, and cost

Every request has two phases with different economics:

- **Prefill** — the model processes the whole prompt in parallel. Cost and
  latency scale with prompt length. A 100k-token prompt takes longer to
  prefill than a 10k one, and you pay per token.
- **Decode** — the model generates output one token at a time, attending over
  the prompt **plus everything it has generated**. This is where per-token cost
  is highest and where a large prompt slows every step.

Two consequences an engineer should internalize:

1. **Long context is a recurring cost, not a one-time one.** In an agent loop,
   the prompt is re-sent (or re-prefilled, modulo caching) each turn. A
   `CLAUDE.md` of 4k tokens across 60 turns is ~240k tokens of input billing.
2. **Attention is not uniform.** Transformer attention distributes weight across
   positions. With more positions, any single instruction receives a smaller
   share of the probability mass unless it is structurally privileged (head,
   repeated at the tail, or isolated in its own segment).

### 1.2 Lost in the middle

The empirical result that matters: for retrieval-style tasks, models perform
best when the relevant information is at the **beginning or end** of the context
and measurably worse when it is in the middle. The curve is U-shaped. It does
not disappear with larger windows; it often worsens because there is simply more
middle.

Engineering implications:

- Put instructions and the "what to do now" at the edges.
- Do not bury a constraint between two 20k-token documents.
- If a fact must be found mid-context, either promote it to the head or repeat it
  at the tail. Repetition costs ~30 tokens; a missed constraint costs a failed
  task.

### 1.3 Prompt caching changes the ordering rule

Providers cache a **stable prefix**. If the first N tokens are byte-identical
across requests, they are billed at a discount and skip re-prefill. The cache
breaks at the **first differing token**. Therefore:

```
[ stable: system prompt, tool defs, static policy ]   <- cacheable
--- cache breakpoint ---
[ volatile: date, user message, retrieved docs ]       <- not cached
```

If you put `Today is 2026-11-30` at the top, **every request is a cache miss**
and you pay full price forever. This is one of the most common and most
expensive context bugs, and it is trivially fixable: move volatile text below
the breakpoint.

Caveats:

- Cache TTLs are short (minutes to an hour depending on provider). Agent loops
  with sub-minute turn gaps benefit most.
- Tools defined mid-conversation can invalidate the cached tool block; keep tool
  definitions stable and at the head.
- `context_audit.py` flags volatile tokens before a `<!-- cache-break -->`
  marker (or in the first 50 lines if none).

### 1.4 The dilution effect

Beyond lost-in-the-middle, there is a second, subtler effect: **distractor
dilution**. Adding plausible-but-irrelevant text lowers accuracy even when the
relevant text is present and well-placed. The model spends attention on
keyword-matching distractors and sometimes averages them into the answer. This
is why "retrieve top-10 and hope" underperforms "retrieve top-3 with a score
floor" on many tasks. The fix is retrieval discipline, not a better prompt.

---

## 2. The four-segment budget in practice

### 2.1 Allocation procedure

```
1. window = model context limit
2. reserve = 15% of window (min 10%, max 25%)  -> output room
3. usable = window - reserve
4. allocate usable:
     system    <= 15% of usable
     task      ~30% of usable
     retrieved <= 45% of usable
     slack     remainder (do not fill to 100%)
5. if a segment needs more than its cap, the answer is usually
   "fetch less / defer / split", not "take from another segment"
```

### 2.2 Worked table (128k window)

| Segment | Tokens | % usable | Assessment |
|---|---:|---:|---|
| system + tool defs | 8,000 | 7.8% | healthy |
| task + recent turns | 14,000 | 13.7% | healthy |
| retrieved files | 46,000 | 45.1% | at the cap |
| slack | 8,400 | 8.2% | buffer |
| output reserve | 25,600 | — | 20% of window |

If retrieved wants 70k, do not raise the cap. Convert static reads to on-demand
fetches: the agent that reads a file when it edits it needs the *outline* at task
start (~800 tokens) and the *function body* at edit time (~1,200 tokens), not the
whole 6k-token file up front.

### 2.3 When to break the budget

Rules are defaults. Legitimate reasons to exceed a cap:

- **Genuine long-document task** (summarize a 100-page contract): retrieved
  dominates by design. Mitigate with map-reduce (chunk, summarize per chunk,
  combine) rather than one giant window.
- **High-stakes schema work**: output reserve can be 30% if responses are long
  structured JSON.
- **Cache-heavy workloads**: a large stable prefix is cheap on hits; measure
  actual billed tokens, not window occupancy.

Document any deviation and why. An undocumented budget is a budget nobody
respects.

---

## 3. Context rot: full taxonomy and treatment

Rot is stale or contradictory state, independent of window fullness. A window at
35% can be completely rotted.

### 3.1 Detection signals

| Signal | Likely rot | First move |
|---|---|---|
| Agent re-reads files it already edited | stale working state | structured notes with touched-files ledger |
| "Already done" for something that failed | phantom completion | status/effect log; tag failures |
| Two incompatible facts asserted | contradiction | newest-wins at same key |
| Answers drift to adjacent topics | distractor dilution | cut retrieval tail, rerank intent |
| Early rules stop applying | instruction amnesia | pin + restate at tail |
| Responses get vaguer and longer | verbosity creep | compaction + terse output contract |
| Tool output dominates the window | payload flood | summary + fetch handle |

### 3.2 The rewrite-in-place pattern

The single highest-leverage change. Instead of appending to a message list:

```python
state = {
    "goal": "<verbatim user goal>",
    "constraints": ["never touch migrations/", "public API frozen"],
    "plan": [{"step": "extract fn", "status": "done"},
             {"step": "add cache", "status": "active"},
             {"step": "bench", "status": "blocked", "why": "needs prod data"}],
    "decisions": [("Chose LRU over LFU", "hit rate 91% vs 88% in trace")],
    "facts": {"entry": "src/search.py:search()", "p95_before": "410ms"},
    "open_questions": ["does cache need invalidation on write?"],
    "next": "add TTL=60s and rerun bench",
}
# each turn: render to ~600 tokens, replace previous render
```

Properties: bounded size, always current, compaction-survivable (it *is* the
state), and it gives the model a single place to look. Costs one render per turn.

### 3.3 Supersede, don't silently delete

When a fact changes (address, plan, decision), add the new value with a
timestamp and mark the old `superseded_by`. Deleting loses the audit trail and
can resurrect the old value from a summary. Marking keeps history while making
the live value unambiguous.

### 3.4 Failure tagging

A failed tool call must not read like a success in the transcript. Tag it:

```
[tool:run_tests] FAILED (exit 1): 3 failed, 41 passed
  first failure: test_search_cache — AssertionError p95 240ms > 200ms
[tool:run_tests] status=FAILED  <-- do not claim this step complete
```

Phantom completion usually starts here: a failure line that looked like ordinary
output, later summarized as "tests were run."

---

## 4. Compaction algorithm

### 4.1 Pseudocode

```python
def compact(ctx, budget, pinned):
    if used(ctx) < 0.75 * budget:
        return ctx                      # do not compact early
    # 1. drop previews / duplicate reads
    ctx = dedupe_reads(ctx)
    # 2. replace full payloads with handles
    ctx = [handle_if_large(m) for m in ctx]
    # 3. elide old conversational filler (acks, restatements)
    ctx = drop_filler(ctx, keep_last=6)
    # 4. summarize completed phases (prose only)
    phase_summaries = summarize([m for m in ctx if m.phase_done])
    # 5. NEVER pass ledger/pinned to the summarizer
    ledger = extract_ledger(ctx)         # facts, ids, paths, numbers
    summary = narrate(phase_summaries)   # prose
    return pinned + ledger + summary + recent(ctx, n=6)
```

### 4.2 Cut order (least damaging first)

1. Outlines and duplicate reads.
2. Verbose tool outputs (replace with one-line results + handle).
3. Old conversational filler.
4. Completed phase narration (summarize).
5. Only then, broad summarization of still-relevant history.

Never cut: pinned block, current task, unresolved errors, the immediate next
action.

### 4.3 Verification after compaction

One cheap check catches most compaction bugs:

```
After compacting, ask: "State the goal, the hard constraints, and the
current open question, verbatim."
```

If any is wrong, the summarizer ate something protected. Fix the protection, not
the summary prompt.

### 4.4 Compaction anti-patterns

- **Compacting at 99%.** Quality already degraded; also no room to run the
  summarizer.
- **Summarizing the ledger.** Numbers, paths, IDs vanish. Keep it structured.
- **Lossy tool-state.** "Ran tests" without the pass/fail counts is worse than
  deleting the block.
- **Compaction on the critical path of a user-facing request.** Prefer
  background compaction between turns.

---

## 5. Structured notes: full schema

Minimum viable schema (see SKILL.md for the short form). Extended fields for
long tasks:

```
GOAL            one sentence, verbatim
CONSTRAINTS     numbered hard rules; never dropped; include source
PLAN            steps with status: todo|active|done|blocked|superseded
DECISIONS       append-only: decision -> reason -> evidence
FACTS           key=value: paths, line numbers, IDs, versions, metrics
TOUCHED         files created/modified/deleted (prevents re-editing)
FAILURES        failed attempts + one-line why (prevents retry loops)
OPEN_QUESTIONS  unresolved, with who/what can answer
NEXT            the single immediate action
```

Discipline that makes it work:

- **Rewrite, don't append.** The block is replaced each turn.
- **Verbatim goal and constraints.** Paraphrasing is how requirements drift.
- **Bounded.** If it exceeds ~1,000 tokens, you are journaling; prune.
- **Rendered near the tail** if the model must act on `NEXT` immediately, or at
  the head if it must respect constraints first — often both: constraints head,
  state tail.

---

## 6. Sub-agents as context isolation

### 6.1 When to spawn

| Spawn | Do not spawn |
|---|---|
| Broad search across many files | Tiny task; overhead exceeds saving |
| Try 3 approaches, keep 1 | Work needing the parent's evolving state |
| Read 30 docs to answer 1 question | A single tool call that already answers it |
| Long deterministic subtask whose process is noise | Latency-critical path |

### 6.2 The return contract

The return contract *is* the context engineering. Specify it precisely:

```
Return ONLY:
1. Answer: <= 5 bullets.
2. Chosen approach + one-line rationale (if applicable).
3. Files/paths touched or relevant.
4. Blocker (or "none").
Do not include process narration, tool logs, or intermediate drafts.
```

A sub-agent that returns its transcript has moved the context problem, not solved
it. Measure: returned tokens should be < 5% of the sub-agent's peak window.

### 6.3 Orchestration pattern

```
parent (small, stable window)
  ├─ subagent A: search codebase -> {files, symbols}
  ├─ subagent B: read 20 docs -> {answer, citations}
  └─ parent merges distilled results into structured notes
```

The parent's window grows by summaries, not by exploration. A task that would
need 400k tokens in one window can run in a 128k parent.

---

## 7. Tool-interface patterns

### 7.1 The four-part tool description

```
<name>: one line — what it does.
When to use: one line.
When NOT to use: one line (name the alternative tool).
Args: typed, enum-constrained, inline format comments.
```

That is usually 60-120 tokens and removes the need for examples.

### 7.2 Error design

| Bad | Good |
|---|---|
| 40-line stack trace | `q must be 2+ words; got ''. Pass a real query.` |
| `400 Bad Request` | `severity must be one of p0,p1,p2,p3; got "urgent". Use p1 for customer-facing.` |
| Silent empty result | `0 matches for "authz typo". Did you mean "authz"?` |

The error is read by the model on the next turn. Make it a correction, not a
corpse.

### 7.3 Return minimization

```python
# bad: whole record
return {"id": ..., "created": ..., ...200 fields...}

# good: decision fields + handle
return {"id": "inv_8812", "status": "paid", "amount": 42.00,
        "detail": "call get_invoice('inv_8812') for line items"}
```

Rule: return the fields the *next decision* needs, plus a way to get the rest.

### 7.4 Idempotency and predictability

A tool that behaves differently on retry forces the model to probe, and probing
costs turns and tokens. Make side-effecting tools idempotent on a key, and make
read tools deterministic for the same input.

### 7.5 The deletion test

Remove all examples. Run the tool on a novel input. Correct call → interface is
good. Wrong call → fix the interface, not the examples. This test is the fastest
way to tell whether your context bloat is teaching or compensating.

---

## 8. Progressive disclosure design

### 8.1 Tiers

| Tier | When | Budget | Content |
|---|---|---|---|
| L0 | always | < 1-2k | system, tool names + one-liners, gotchas |
| L1 | task start | 2-10k | skill body, file outline, acceptance test |
| L2 | on demand | remainder | full files, search results, references |

### 8.2 Making L2 discoverable without loading it

The model must *know L2 exists* without holding it. Mechanisms:

- Tool descriptions that name the fetch path ("call `read_file(path)`").
- Outline documents listing symbols + line ranges.
- Index files: one line per reference with "read when X."
- A `NEXT` pointer in structured notes.

### 8.3 Chunking for disclosure

Chunk at **decision boundaries**, not fixed token windows. A doc chunk should end
where a reader stops needing it. Fixed 512-token chunks cut mid-argument and
force a second fetch, which costs more than a slightly larger well-bounded chunk.

### 8.4 Skill structure as the canonical example

- `description` = L0 index (cheap, always visible).
- `SKILL.md` body = L1 (loaded on trigger).
- `references/*.md`, `scripts/*` = L2 (read/run on demand).

A 5,000-line reference inlined into the body makes every trigger pay 5,000
lines. The body should *point*, not *contain*. This is why `context_audit.py`
flags bodies over 5k rendered tokens.

---

## 9. Measurement

Context changes without measurement are guesses. Minimum viable method:

1. **Fix a task set.** 10-30 representative prompts with known-good outputs or
   objective checks (tests pass, schema valid, exact answer).
2. **Record before**: quality (pass rate / rubric score), input tokens per task,
   latency p50, cost per task.
3. **Change one thing.** Trim, reorder, compact, or redesign a tool.
4. **Record after** on the same set.
5. **Compare.** Ship only if quality holds (within noise) and cost/latency
   improve. If quality rises and cost falls, you found real rot.

Metrics worth tracking:

- Input tokens per completed task (not per call).
- Turns to completion.
- Tool-error rate.
- Cache hit rate (if using prompt caching).
- "Human re-verification" rate: how often a claimed completion is false. This is
  the clearest rot signal and the one teams forget to measure.

Statistical note: with 10 tasks, a 1-task swing is noise. Use ≥30 tasks or report
confidence intervals before claiming improvement.

---

## 10. Worked case studies

### 10.1 The 420-line CLAUDE.md

**Symptom:** agent ignored two project rules while following dozens of generic
conventions; every turn cost ~5k extra input tokens.

**Audit:** 420 lines, ~4,800 rendered tokens. 70% was directory structure,
dependency lists, and conventions the model already followed. Two critical
foot-guns were buried at lines 180 and 300.

**Fix:** reduced to 96 lines / ~1,100 tokens. Kept: the two foot-guns, three
non-obvious invariants, one required workflow step, and pointers to `docs/adr/`
and a references file with the tutorials. Moved tutorials to
`references/dev-guide.md`.

**Result (observational, on a 20-task set):** input tokens per task −38%, rule
adherence on the two foot-guns went from intermittent to consistent, p50 latency
−22%. The win was not "shorter prompt"; it was **fewer competing instructions**.

### 10.2 The summary that ate the error strings

**Symptom:** long refactor agent summarized every 20 turns; after turn 60 it
retried fixes that had failed and could not recall exact assertion text.

**Diagnosis:** whole-transcript summarization put error strings, file paths, and
pass/fail counts through a lossy prose compressor.

**Fix:** three changes — (1) structured notes rewritten each turn; (2) a facts
ledger (paths, IDs, error strings, test counts) excluded from summarization;
(3) compaction triggered at 75% of usable budget with the ledger and constraints
pinned and re-injected verbatim.

**Result:** retry loops on known-failed fixes dropped to near zero; the agent
held the original requirement through 140+ turns; compaction no longer needed to
be supervised.

### 10.3 The tool that returned 4,000 tokens for a boolean

**Symptom:** an `inventory_check` tool returned the full product record; the
agent only needed in-stock yes/no. Each call added ~4k tokens and pushed the
conversation into the dilution zone by turn 5.

**Fix:** returned `{sku, in_stock: bool, qty: int, detail: "call
get_product(sku) for full record"}` — ~25 tokens. Added an enum for `warehouse`
and a one-line error for unknown SKUs.

**Result:** ~160× reduction per call; the number of turns before the agent lost
the thread roughly doubled.

### 10.4 The cache-miss prefix

**Symptom:** prompt-cache hit rate near 0 despite a large static system prompt.
Bill was ~3× projection.

**Cause:** a "Current date: ..." line and a per-request request-id at the very
top of the prompt. Every request differed at token 12.

**Fix:** moved date and request-id below the cache breakpoint; kept system +
tool defs byte-stable at the head.

**Result:** hit rate rose to the expected range on repeated turns, and effective
input cost fell sharply. No model or prompt-content change.

---

## 11. Pre-ship worksheet

Copy this into the PR description:

```
[ ] window = ____ ; reserve = ____% ; usable = ____
[ ] segments: system ____ | task ____ | retrieved ____ | slack ____
[ ] output reserve >= 10% of window
[ ] hard constraints + output schema at head
[ ] "next action" at tail
[ ] no volatile text before cache breakpoint
[ ] constraints pinned outside summarization
[ ] one canonical location per fact; duplicates deleted
[ ] CLAUDE.md < ~150 lines / ~1,500 tokens, gotchas only
[ ] tool results minimal + handle; errors one instructive line
[ ] L0/L1/L2 split real; nothing huge inlined "just in case"
[ ] forced-compaction test: goal + constraints + open question survive
[ ] before/after measured on a fixed task set
```

---

## 12. Glossary

- **Altitude** — abstraction level of an instruction; right altitude states goal
  + constraints + acceptance test, not steps or vibes.
- **Attention budget** — the finite, non-uniform attention available across
  positions; the reason ordering matters.
- **Cache breakpoint** — the first differing token; everything before it is a
  reusable prompt prefix.
- **Compaction** — reclaiming window space by summarizing/eliding old context
  while protecting invariants.
- **Context rot** — stale, redundant, or contradictory state accumulated in a
  window, independent of fullness.
- **Dilution** — accuracy loss from plausible-but-irrelevant context.
- **Gotcha-only** — the rule that project instruction files contain only
  non-obvious failure modes, not conventions or tutorials.
- **L0/L1/L2** — always-on index, task-start body, on-demand detail.
- **Lost in the middle** — U-shaped accuracy by position; middle is weakest.
- **Phantom completion** — claiming a failed step succeeded.
- **Pinned block** — invariants excluded from compaction/summarization.
- **Progressive disclosure** — staging information so each step reveals only what
  the next decision needs.
- **Structured notes** — bounded, rewritten-in-place working state.
- **Supersede** — replace a fact by marking the old one, keeping history.

---

## 13. References and lineage

The ideas here synthesize public work on long-context behavior, prompt caching,
and agent scaffolding: the "lost in the middle" ordering result, retrieval
dilution studies, context-compaction practice in coding agents, and the
2025-2026 shift from rule-heavy prompts toward judgment-oriented instructions.
Numbers in the case studies are observational from applied work and should be
re-measured on your own task set; treat them as direction, not constants.
