---
name: context-engineering
description: >-
  Use when you need to optimize AI agent context usage — attention budgeting,
  context rot prevention, progressive disclosure, compaction strategy,
  tool-interface design, and pre-ship audit.
version: 1.0.0
author: Skill Foundry
license: MIT
category: ai-agent-engineering
compatibility: >-
  Cross-platform: Claude Code, OpenAI Codex, GitHub Copilot, Cursor, Windsurf,
  Gemini CLI, OpenClaw, Hermes Agent, and any SKILL.md-compatible agent.
tags:
  - context
  - prompt-engineering
  - token-budget
  - context-management
  - compaction
  - attention-economics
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
  files.write: false
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags:
    - context-engineering
    - attention-budget
    - progressive-disclosure
    - compaction
    - tool-design
  related_skills:
    - ai-agent-architecture
    - agent-memory-management
    - agentic-eval
  canonical_location: skills/ai-agent-engineering/context-engineering
---

# Context Engineering

## Overview

Context engineering decides **what enters the model's window, in what order, at
what altitude, and what gets evicted** — then proves the result still performs.
It is not prompt wording; that is the last 5%. The other 95% is which tokens
exist at all.

Core thesis:

> An agent's quality ceiling is set by the quality of its context, and the
> marginal value of context is **not monotonic**. It rises, plateaus, then falls.
> Past the plateau, every added token is slower, costlier, and measurably dumber.

Three facts drive every technique here:

1. **Attention is a budget, not a bucket.** A 200k window is not 200k of usable
   reasoning. Attention concentrates at head and tail; the middle decays, and
   long low-signal context dilutes every instruction, including critical ones.
2. **Context is state that rots.** Transcripts accumulate stale plans, retried
   failures, and facts superseded ten turns ago. Left alone, stale state becomes
   the dominant signal and the agent argues with itself.
3. **The interface is context.** Descriptions, errors, and sub-agent returns
   cost tokens. A tool returning 4,000 tokens for one boolean is a context bug
   even when the code works.

This skill is operational: a budget model, a rot taxonomy, an ordering rule, a
compaction strategy, a tool-design method, and a 12-point audit.

### Routing — read before starting

This skill deliberately does not overlap with two neighbours. If the request is
theirs, route:

- **Not `agent-memory-management`.** That skill owns *persistence across
  sessions* — vector stores, facts ledgers, episodic/semantic memory, retrieval
  ranking, consolidation. This skill owns *the single window* — what is in it
  now, in what order, how it is compacted. Rule: **"what do we store and fetch
  back later" is memory; "what do we put in front of the model for this call" is
  context.**
- **Not `skill-portability-and-packaging`.** That skill owns *shipping* —
  frontmatter schema, directory layout, cross-platform install, versioning.
  This skill owns *whether the shipped content is context-efficient*. Writing a
  fast-loading SKILL.md is context engineering; making it installable on Cursor
  and Codex is packaging.
- **Not `agentic-eval`.** This skill consumes eval results; building the harness
  belongs there.

---

## Attention-budget mental model

Treat the window as a **fixed budget with a tax curve**, not free storage.

### Four-segment budget

| Segment | Share | Contents | Starved | Bloated |
|---|---|---|---|---|
| System / policy | 10–15% | Role, hard constraints, output contract, tool rules | Rules ignored, tone drifts | Rules drown each other |
| Task / state | 25–35% | Goal, plan, open questions, recent turns | Agent forgets the ask | Restates plan, never acts |
| Retrieved / reference | 30–45% | Docs, files, search results, tool output | Hallucinated facts | Lost-in-middle, stale chunks |
| Output reserve | 15–20% | Room to generate | Truncated JSON | Wasted window |

The reserve is **not optional**. A 96%-full context has no room to think;
generation clips mid-structure and tool-call JSON breaks. Reserve first.

### The tax curve

Quality by context length is inverted-U:

```
quality
  ▲        ┌────────────┐
  │      ┌─┘            └─┐
  │    ┌─┘                └──┐
  └────┴────┴────┴────┴─────┴────▶ length
   minimal  optimal  sat.   diluted
```

- **Minimal → optimal:** more context helps. Cutting here is false economy.
- **Optimal → saturated:** flat. More tokens buy nothing. Most teams ship here.
- **Saturated → diluted:** negative return. Irrelevant length *lowers* accuracy
  via attention spread and keyword-matching distractors.

### Arithmetic

1 token ≈ 4 chars ≈ 0.75 words. A 500-line file ≈ 4–6k tokens. A 300-line
`CLAUDE.md` ≈ 3.5k tokens, **charged every turn**. A 200-field JSON result ≈
1.5k tokens for one useful boolean.

Worked 128k example, 20% reserve → 102k usable:

```
system + tools     8k   ( 7.8%)
task + recent     14k   (13.7%)
retrieved files   60k   (58.8%)  ← over-retrieval smell
output reserve    20k   (19.6%)
```

Fix over-retrieval by fetching later and less (progressive disclosure), not by
buying a bigger window. `scripts/budget_plan.py` produces this table for a real
system.

### Ordering rule

Attention decays in the middle, so **order matters as much as content**:

1. **Hard constraints + output contract** — head; anchors decoding.
2. **Task + current state** — head to upper-middle.
3. **Retrieved material** — middle; may be long because it is reference.
4. **Immediate next action** — tail. The last text before generation is the
   action, not a wall of docs.

Never bury a critical rule mid-context and expect it to hold. Restate it at the
tail or promote it to the head. This one change fixes most "ignored the
constraint" bugs.

---

## Context rot prevention

Rot is stale, redundant, or contradictory state. A window at 40% can be fully
rotted.

| Rot | Symptom | Fix |
|---|---|---|
| Stale plan | References an abandoned approach | Rewritten-in-place plan; mark steps superseded |
| Phantom completion | "Already done" for a failed step | Status/effect log; tag failures |
| Contradiction | Two incompatible facts asserted | Newest wins per key; supersede old |
| Distractor drift | Answers a nearby question | Rerank on intent; cut score tail |
| Instruction amnesia | Early rules stop applying | Pin outside summarizer; restate at tail |
| Verbosity creep | Longer, vaguer output | Compaction + terse output contract |
| Tool-output flood | Signal buried in noise | Summary + fetch handle |

### Three control loops

1. **Rewrite-in-place state.** Keep a small structured block (goal, plan,
   decisions, open questions, identifiers) and **rewrite** it each turn. A
   transcript can only grow; a rewritten block stays bounded and current.
2. **Threshold compaction.** Compact at 70–80% of usable budget, never at 99%
   on the critical path. At the wall, quality already degraded.
3. **Pinned invariants.** Constraints, identifiers, and the original task live
   outside the summarizer's input scope and are re-injected verbatim.

### What rot costs

An unmanaged 80-turn session typically spends 30–50% of its window re-reading
edited files and 10–20% on superseded plans, with rising false "already fixed"
claims. The cost is trust: every phantom completion forces re-verification.

---

## Right-altitude prompting

Altitude is the abstraction level. Too low (pseudocode steps) caps the model at
the 2023 ceiling and breaks on novel input. Too high ("make it good") gives
generic output. Right altitude is where the **constraint is stable but the path
is free**.

- Too low: "call read_file, check line 4, if semicolon then patch with this
  exact string…"
- Too high: "Improve the codebase."
- Right: "Cut p95 of `search()` below 200ms without changing its signature; the
  suite stays green; prefer measurement over guessing. Three hot call sites
  follow."

State **goal + hard constraints + acceptance test + minimum grounding**, then
stop. Everything else is discovered just-in-time.

| Too low looks like | Too high looks like | Correction |
|---|---|---|
| Pseudocode | One vague sentence | Goal + 2–4 constraints + one acceptance test |
| Breaks on format change | Misses obvious requirements | Add the *why* and failure mode, not steps |
| Many if/then branches | Asks what you could pre-answer | Pre-answer top ambiguities |
| Costs more than the code | Human rewrites output | Lower altitude where acceptance is objective |

### Judgment, not rules (2026 update)

Through 2024–2025 the winning move was encoding **rules** — checklists, always/
never lists, example piles — because models under-inferred. Models now infer
intent well enough that rule piles hurt: rules conflict and the model guesses
which wins; they bloat every turn; and they over-constrain unforeseen cases,
producing rigid output.

Current practice:

- Replace "always do X" with **the principle and the tradeoff**. "Prefer the
  smallest change that makes the test pass; if the test looks wrong, say so
  before editing it." Judgment covers cases you didn't enumerate.
- Keep **hard rules only for non-negotiables** — safety, data loss,
  irreversible effects, output schema.
- **Fewer, sharper instructions.** If two rules would conflict, merge them into
  one sentence naming the tension and the tiebreak.

Rule of thumb: over ~400 words of *rules* is usually 150 words of *principles
plus a schema*. Delete half; if quality holds, the half was noise.

---

## Expressive tool interfaces over example piles

Under-specified tools get patched with 15 usage examples that cost context every
turn and still miss the breaking case. Fix the interface instead; then zero to
two examples suffice.

### Principles

1. **Description says when to use and when NOT to**, not argument formatting.
   "Do not use for exact-ID lookup — use `get_by_id`." One sentence kills a
   class of bad calls.
2. **Errors are instructive and short**: "q must be 2+ words; got ''. Pass a
   real query." Not a stack trace. The error *is* context.
3. **Return the minimum + a handle.** Three of 200 fields plus an `id` for a
   follow-up fetch. Server-side progressive disclosure usually beats prompt
   tweaks.
4. **Enums over prose.** `mode: "fast" | "thorough"` beats a paragraph.
5. **Idempotent, predictable effects.** Hidden state forces probing, and probing
   costs turns and tokens.

### Pile vs interface

Bad — ~600 tokens, still ambiguous:

```
create_ticket(title, body, priority, labels, assignee, ...)
Examples: 15 pasted calls with prose descriptions of priority...
```

Good — ~90 tokens, unambiguous:

```
create_ticket(
  title: str,    # <= 80 chars, imperative: "Fix login timeout"
  body: str,     # repro + expected vs actual
  severity: "p0"|"p1"|"p2"|"p3",  # p0=prod down, p3=nice-to-have
  area: "auth"|"perf"|"ui"|"data"|"infra")
```

The enum encodes the decision the examples taught. 6.6× fewer tokens, covers
unseen inputs.

**Test:** delete every example. Correct call on a novel input → interface is
good. Wrong call → the interface is the bug, not the example count.

---

## Progressive disclosure / just-in-time loading

Load the index, not the contents. Load a file when you edit it, not when you
list the directory.

| Tier | Loaded | Size | Example |
|---|---|---|---|
| L0 always | Every call | < 1–2k | System prompt, tool names + one-liners, gotchas |
| L1 task start | Task begins | 2–10k | Skill body, target file outline, acceptance test |
| L2 on demand | Step needs it | rest | Full files, search hits, references, payloads |

The model must **know L2 exists without holding it**. A tool description saying
"call `read_file(path)` to load contents" is the entire mechanism.

### Discipline

- **Fetch by decision, not topic.** "The file I'm about to edit" beats
  "everything about auth."
- **Cut the tail.** Top-3 with a score floor usually beats top-10; the extras
  are distractor surface.
- **Defer expensive reads.** Load a symbol outline, then one function body.
- **Chunk at decision boundaries**, not fixed 512-token windows. A chunk ending
  mid-thought forces a second fetch.

### Skills are a progressive-disclosure system

`description` = L0 index; `SKILL.md` body = L1; `references/`, `scripts/`,
examples = L2. This is why a 5,000-line reference belongs in `references/`, not
the body — inline makes every trigger pay 5,000 lines. Point, don't contain.

---

## Delete redundancy + one canonical location

Every fact gets **exactly one home**. Duplicated instructions are worse than
missing ones: they drift, disagree, and force reconciliation every turn.

- **Assign a canonical file.** Rules → policy block or `CLAUDE.md`. Tool
  contracts → the tool description. Architecture → the ADR. Never copy a fact
  "for convenience."
- **Reference, don't restate.** Say "see `config.yaml:retry`," don't re-type the
  number. Re-typing is how copies drift.
- **Delete on sight.** Two copies → delete one now. "Keep both in sync" is a
  promise you will break.

| Redundancy | Hides in | Fix |
|---|---|---|
| Same rule in prompt and skill | Copy-paste at skill creation | Canonical in one; other points |
| Same example in 3 tools | Authors training the model | Encode in enums/comments |
| Volatile stats in cached prefix | "Model is X, 200k, $3/M" | Move after cache breakpoint |
| Full file when an outline works | "Just in case" | Outline + read on demand |
| Overlapping nested `CLAUDE.md` | Each dir has a copy | One root; local deltas only |

`scripts/context_audit.py --root <dir>` finds duplicate instruction lines,
volatile prefixes, and oversized bodies.

---

## CLAUDE.md gotcha-only rule

The project file (`CLAUDE.md`, `AGENTS.md`, `.cursorrules`) is the most
expensive text you own: **loaded every turn of every session**. 300 lines ≈ 3.5k
tokens × 60 turns ≈ 210k tokens of standing cost — often more than the work.

Keep only what a new engineer would get **wrong** without being told.

**Belongs:**
- Non-obvious invariants: "Never call `db.commit()` outside `unit_of_work`."
- Foot-guns: "`pytest -n auto` deadlocks on the redis fixture — use `-n 2`."
- Non-discoverable workflow: "Run `make gen` after `*.proto` edits or CI fails."
- Pointers: "Architecture: `docs/adr/`."

**Does not belong:**
- Obvious conventions the model already follows ("write tests").
- Codebase restatements (directory trees, dependency lists) — discoverable and
  instantly stale.
- Tutorials and long examples — move to `references/`, point to them.
- Anything already canonical elsewhere — reference it.

**Size:** < 150 lines / < 1,500 tokens. For each line ask: "would a competent
agent get this wrong without it?" If no, delete. `context_audit.py` flags the
size.

---

## Long-horizon triad: compaction / notes / sub-agents

Long tasks cannot fit one window by definition. Three mechanisms, three failures.

### 1. Compaction

- **Trigger on a fraction, not the wall** — 70–80% of usable budget.
- **Protect invariants** — exclude pinned block from the summarizer, re-inject
  verbatim.
- **Summarize narrative, keep the ledger.** Prose → summary. Facts, paths, IDs,
  numbers, completed effects → structured ledger that is never summarized.
- **Cut order:** duplicate reads/outlines → verbose tool outputs (→ handles) →
  old filler → completed-phase narration → broad summarization. Never cut the
  pinned block, current task, or unresolved errors.
- **Verify:** after compacting, ask for the goal, constraints, and open question
  verbatim. Wrong → protection failed, not the summary prompt.

### 2. Structured notes

A bounded block rewritten in place; it *is* the state, not a summary of it.

```
GOAL         <one sentence, verbatim>
CONSTRAINTS  <hard rules, numbered, never dropped>
PLAN         <steps: todo|active|done|blocked|superseded>
DECISIONS    <decision -> reason, append-only>
FACTS        <paths, IDs, versions, metrics>
OPEN Qs      <unresolved + who can answer>
NEXT         <the immediate action>
```

Typically < 800 tokens; makes a 100-turn task coherent and compaction-safe.

### 3. Sub-agents

A sub-agent runs in its **own** window and returns only a distillation; the
parent never pays for exploration.

- **Use** for broad search, multi-file reading, trying approaches — when process
  is noise and only the conclusion persists.
- **The return contract is the context engineering:** "5-bullet answer, chosen
  approach + one-line rationale, files touched, blocker. No process narration."
  A sub-agent returning its transcript moved the problem, not solved it.
- **Don't use** when work needs the parent's evolving state, or for tiny tasks
  where spawn overhead exceeds the saving.

**Together:** sub-agents keep exploration out of the parent; notes carry durable
state; compaction reclaims space while protecting notes and pinned invariants.
Parent window stays roughly constant across a task 10× its budget.

---

## 12-point pre-ship audit

Automate 1, 2, 4, 5 with `scripts/context_audit.py`; the rest are judgment.

1. **Budget explicit** — four-segment split stated; output reserve ≥ 10%.
2. **No volatile text before the cache breakpoint** — dates, model names,
   prices, per-request stats live after it.
3. **Ordering rule followed** — constraints head, next action tail, reference in
   the middle.
4. **Constraints pinned outside summarization** — force a compaction and ask for
   them.
5. **No duplicate instructions** — one canonical location; no copy-paste lines.
6. **`CLAUDE.md` gotchas-only, < ~1,500 tokens** — apply the "would it get this
   wrong?" test.
7. **Altitudes right** — goal + constraints + acceptance test, not pseudocode or
   a one-liner.
8. **Principles where possible** — always/never reserved for safety, schema,
   irreversibility.
9. **Tool results minimal + handle** — no full payloads; errors are one
   instructive line.
10. **Progressive disclosure real** — index/outline L0–L1; full contents L2.
11. **Compaction verified** — a long session crossed the threshold and the goal,
    constraints, and open question survived.
12. **Measured, not assumed** — before/after on a fixed task set. Context edits
    without measurement are guesses.

12/12 ship; 10–11 fix first; ≤9 do not ship.

---

## Anti-patterns

1. **"More context is safer."** Dumping full files and histories "just in case."
   Past the plateau it lowers accuracy and always raises cost and latency.
2. **Ever-growing transcript.** Never rewritten; fills with abandoned plans and
   stale reads until the agent argues with its history.
3. **The 60-rule system prompt.** Conflicting always/never walls that drown the
   model. Use ~10 principles + a schema.
4. **Example piles instead of interfaces.** 15 examples patch an under-specified
   tool. Fix arguments, enums, and when-not-to-use; delete the examples.
5. **Volatile prefix.** Date, model name, or request id at the top of a cached
   prompt — every request is a cache miss.
6. **Compacting at the wall.** Summarizing at 99%, losing constraints with the
   chatter. Trigger at 70–80% and pin invariants.
7. **Summarizing the ledger.** Compaction eats facts, IDs, and numbers. Keep a
   structured ledger out of the summarizer.
8. **Duplicate truth.** The same rule in prompt, skill, and `CLAUDE.md`; they
   drift and force reconciliation every turn.
9. **Full-payload tools.** 4k tokens of JSON for one boolean, stack traces for
   errors. Return the minimum + a handle.
10. **Sub-agent transcript return.** Handing back exploration instead of a
    contract-shaped summary.
11. **Tutorial `CLAUDE.md`.** 400 lines of conventions charged every turn.
    Gotchas only, < 1,500 tokens.
12. **Unmeasured context edits.** Trimming tokens and assuming quality held.
    Token count is not quality.
13. **Retrieval by topic, not decision.** "Everything about auth" bloats the
    middle with distractors that keyword-match but intent-miss.

---

## Tooling

- **`scripts/context_audit.py`** — walks a `skills/` + `CLAUDE.md` tree; flags
  duplicate instruction lines, volatile cache-prefix text, `CLAUDE.md` over
  budget, and bodies over 5k rendered tokens. `--self-test`.
- **`scripts/budget_plan.py`** — four-segment budget table, utilization,
  headroom, compaction trigger, per-kind warnings, cost estimate. `--self-test`.
- **`references/context-engineering-guide.md`** — mechanism, compaction
  pseudocode, full notes schema, tool patterns, measurement method, case studies.

Related: `agent-memory-management` (persistence), `ai-agent-architecture`
(topology), `agentic-eval` (measurement), `skill-portability-and-packaging`
(shipping, not context).
