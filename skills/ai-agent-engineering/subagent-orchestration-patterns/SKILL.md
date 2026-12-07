---
name: subagent-orchestration-patterns
description: >-
  Implement supervisor, fan-out, pipeline, and debate topologies with
  fresh-context subagents — tool scoping, result contracts, cost accounting,
  and failure handoff back to the parent.
version: 1.0.0
author: Skill Foundry
license: MIT
category: ai-agent-engineering
tags: [orchestration, subagents, delegation, multi-agent, topologies, supervisor, fan-out]
platforms: [claude-code, codex, cursor, gemini-cli, openclaw, copilot, windsurf]
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags: [orchestration, subagents, delegation, topologies]
  related_skills:
    - a2a-protocol
    - context-engineering
    - ai-agent-architecture
    - agentic-eval
  canonical_location: skills/ai-agent-engineering/subagent-orchestration-patterns
---

# Subagent Orchestration Patterns

## 1. Overview

The parent agent owns the objective, the budget, and the final answer. A
subagent is a worker that starts with a **fresh context window**, a **scoped
toolset**, and a **brief**, and returns a **result** — never a transcript.

Two ideas carry the whole skill:

- **Delegation is a context operation, not a compute operation.** You spawn a
  subagent because the work needs a clean window (too much to read, too many
  paths to try, or an opinion uncontaminated by the first attempt), not because
  more agents are better. Parallelism is the side effect; isolation is what you
  paid for.
- **The boundary is the product.** Everything that crosses parent → worker →
  parent is the interface: a brief in, a contract out. Topology, model choice,
  retry policy, and tool scoping exist only to move a small, correct payload
  across that boundary cheaply.

### When a subagent is the right tool

| Condition | Why a fresh window wins |
|---|---|
| The subtask reads far more than it concludes (search 200 files, return 5 findings) | Parent context stays small; the bulk is paid once, in a window that dies |
| Subtasks are independent and latency matters | Fan-out converts wall-clock into tokens |
| The work needs adversarial distance (review, red-team, verify) | A worker without the author's reasoning cannot inherit its blind spots |
| The work needs a different toolset or permission level | Scope is enforced by construction, not by instruction |
| You want to try N approaches and keep one | Losers' context is discarded, not accumulated |

### When it is not

Single tool call; work that needs the parent's full conversational history;
anything where the brief would be longer than the task; a step whose output the
parent must inspect token by token. If the subagent cannot succeed from the
brief alone, the task is not delegable yet — the parent has not finished
thinking.

**Default posture:** one agent until proven otherwise, then the narrowest
topology that removes the actual bottleneck. Every added worker multiplies cost
and adds a failure surface that the parent must now handle.

## 2. Topology Catalog

Six shapes cover almost all production orchestration. Name the topology before
you build; mixed graphs are compositions of these, not a seventh thing.

### 2.1 Supervisor (orchestrator–workers)

```
            ┌────────────┐
   task ───▶│ supervisor │──▶ plan, dispatch, integrate
            └─────┬──────┘
        ┌─────────┼─────────┐
        ▼         ▼         ▼
     worker A  worker B  worker C     (fresh context each)
        └─────────┼─────────┘
                  ▼
             integrated result
```

The supervisor decomposes, decides **what to do next based on what came back**,
and owns synthesis. Use it when the decomposition is unknown up front and later
steps depend on earlier findings — the general-purpose default for open-ended
work. **Control:** adaptive loop, not a fixed DAG; it may spawn zero workers if
the first result suffices. **Fails when:** it becomes a bottleneck or re-does the
work — cap its turns and forbid leaf edits. **Cost:** highest orchestration
overhead (serial supervisor turns); cheapest when it plans once and dispatches a
batch.

### 2.2 Fan-out / fan-in (map–reduce)

```
          ┌──▶ worker 1 ──┐
   task ──┼──▶ worker 2 ──┼──▶ reducer ──▶ result
          └──▶ worker N ──┘
```

Fixed independent subtasks in parallel, then one reduce. Use for homogeneous
work — review every changed file, summarize every document, check every
endpoint. **Control:** static; if you cannot enumerate the units before dispatch,
you want a supervisor. **Fails when:** one slow worker stalls the barrier or one
poisoned unit skews the reduce — per-worker timeout, mark the gap. **Cost:**
N × worker + 1 × reduce, linear and predictable: the topology to pick when the
budget must be defensible.

### 2.3 Pipeline (chain)

```
  task ──▶ stage 1 ──▶ stage 2 ──▶ stage 3 ──▶ result
           (research)   (draft)     (critique)
```

Sequential stages, each consuming the previous artifact. Use when work refines
rather than partitions: research → outline → draft → edit → fact-check. Each
stage gets a fresh window, which is the point: the editor should not see the
researcher's dead ends. **Control:** linear with an explicit artifact at each
boundary; a stage may reject back to the prior stage, bounded. **Fails when:**
errors compound and drift telephone-games — enforce a structured artifact per
stage (outline, claim list), not free prose. **Cost:** sum of stages, serial
latency; cheaper than a supervisor when the stage list is known.

### 2.4 Debate (adversarial)

```
   question ──┬──▶ advocate ──┐
              └──▶ critic  ───┼──▶ judge ──▶ verdict + rationale
                              │
                        (optional rounds)
```

Two or more workers argue positions; a judge with explicit criteria decides. Use
for high-stakes single answers, verification of a confident claim, and decisions
where the first answer is likely agreeable rather than correct. **Control:**
fixed rounds (1–2), then judge; open-ended debate is a cost sink. **Fails when:**
both sides share the same wrong prior, or the judge splits the difference —
give it a rubric and let it return "insufficient evidence". **Cost:** rounds ×
(advocate + critic) + judge; highest per-question cost of the simple topologies.

### 2.5 Ensemble (vote / merge)

```
   task ──┬──▶ attempt 1 ──┐
          ├──▶ attempt 2 ──┼──▶ aggregator ──▶ result
          └──▶ attempt N ──┘     (vote | merge | pick-best)
```

N independent attempts at the same task, aggregated by majority vote, merge, or
selection. Use when the answer is checkable (tests pass, schema valid, numeric)
or when variance is the enemy and you can afford N× to cut it. Unlike debate,
attempts never see each other. **Control:** one parallel round, then aggregate.
**Fails when:** errors are correlated — N samples of one model fail the same way,
so the vote is confidently wrong; ensembling cuts variance, not bias. **Cost:**
N × attempt + cheap aggregation; use a cheaper model for attempts when the task
tolerates it.

### 2.6 Router (dispatch)

```
   request ──▶ classifier ──▶ one specialist ──▶ result
                  │
                  └──▶ (fallback / generalist)
```

One cheap step classifies the request and hands it to exactly one specialist.
Use for heterogeneous traffic (bug vs feature vs question; language; domain) and
cost control — a small model routes, an expensive one runs only when needed.
**Control:** single dispatch, no aggregation; the router needs a low-confidence
fallback. **Fails when:** it misroutes with no recovery — require a confidence
score, a generalist fallback, and log the decision for offline tuning. **Cost:**
lowest of all topologies when routing is accurate; a silent misroute is worse
than no router.

### Choosing

| Topology | Decomposition | Parallel | Latency | Cost shape | Best when |
|---|---|---|---|---|---|
| Supervisor | adaptive | partial | medium | supervisor overhead + workers | unknown decomposition |
| Fan-out | static | yes | best | linear in N | homogeneous independent units |
| Pipeline | static, ordered | no | worst | sum of stages | refinement with artifacts |
| Debate | fixed sides | yes | medium | rounds × 2 + judge | high-stakes verification |
| Ensemble | static | yes | best | N × attempt | checkable answers, variance |
| Router | one step | n/a | best | cheap classify + one worker | heterogeneous traffic |

## 3. Context Isolation Economics

A subagent is a bounded context you rent: the rent is the tokens spent briefing
it and reading its return; the benefit is everything it read is discarded.

```
transfer_cost ≈ brief_tokens + return_tokens          (per worker, per call)
total_context_cost ≈ Σ transfer_cost + orchestration_tokens
benefit ≈ parent_context_saved − re_derivation_cost
```

Three quantities decide whether delegation pays: **brief size** (objective,
constraints, inputs, tool contract, schema — if it approaches the size of the
work, inline the work), **return size** (findings not dumps, references not
contents, a few hundred tokens of prose plus fields), and **re-derivation** (what
the worker must rediscover that the parent already knew — put paths, ids,
versions, error strings, and settled decisions in the brief).

**Rules of thumb**

- Delegate when the subtask's *reading* is ≫ its *conclusion*. A worker that
  reads 20k tokens and returns 300 is the canonical win; one that needs most of
  the parent's history means the task is not yet decomposed.
- Fresh context is also a correctness tool: a reviewer who never saw the
  author's justification cannot rationalize it. Independence is the product in
  review/verify topologies.
- Keep the **shared prefix** identical across workers (system prompt, tool
  definitions, project invariants) so prompt caching applies; divergent prefixes
  silently multiply input cost by N.
- Isolation loses tacit constraints. Anything the parent knows but does not
  write down is gone; the brief is a lossy channel.

## 4. Tool Scoping per Subagent

Scope tools by **role**, not by convenience. A worker gets the minimum set that
lets it finish, and nothing that lets it damage shared state it does not own.

| Role | Typical tools | Writes | Why this scope |
|---|---|---|---|
| Researcher / explorer | read, search, fetch | no | Cannot mutate what it is surveying; cheap to run N-wide |
| Implementer | read, search, edit, run tests | yes, own files | Side effects confined to an assigned path set |
| Reviewer / critic | read, search, diff | no | Independent, cannot "fix" what it is judging |
| Verifier | read, run tests/checks | no (or sandbox) | Must observe, not repair |
| Router / classifier | none (single completion) | no | Pure decision; tools invite drift |
| Synthesizer / reducer | read artifacts, write final | yes, output only | Consumes contracts, produces the one artifact |
| Supervisor | spawn, read contracts, write plan | orchestrates | Does not touch leaf artifacts directly |

**Rules**

- **Least privilege.** Withhold write tools from every read-oriented role. A
  researcher with `write_file` will eventually write.
- **One writer per path.** Two parallel workers editing the same file is a lost
  update, not a merge. Partition by file, directory, or module; serialize
  anything that shares a path.
- **No recursive spawning by default.** Give only the supervisor the spawn tool,
  and cap depth (1 is right for most systems; 2 is the practical maximum).
- **Smaller tool block = better selection.** Each tool's schema is standing
  context and a distractor. A 6-tool worker picks correctly more often than a
  20-tool worker.
- **Declare scope in the brief, enforce it in config.** "Only edit `src/auth/`"
  is a hint; a tool allowlist plus a write-root is a guarantee.

```json
{
  "role": "reviewer",
  "tools": ["read_file", "search_files", "git_diff"],
  "write_roots": [],
  "network": false,
  "max_turns": 12,
  "can_spawn": false
}
```

## 5. Result Contracts & Schemas

Every worker returns the same envelope. The parent integrates fields, never
prose. A contract that is not machine-checkable is a suggestion.

```json
{
  "worker_id": "review-auth-01",
  "status": "ok",                     // ok | partial | blocked | failed | refused
  "summary": "2 findings; 1 high severity",
  "findings": [
    {"id": "F1", "severity": "high", "path": "src/auth/session.py",
     "line": 142, "claim": "token compared with ==", "evidence": "L142"}
  ],
  "artifacts": [{"kind": "patch", "ref": "artifacts/auth-01.patch"}],
  "confidence": 0.78,
  "open_questions": ["is rotation enforced upstream?"],
  "tokens_used": 8421,
  "next_action": "escalate F1 to author"
}
```

**Contract rules**

1. **Status is mandatory and honest.** `ok` completed, `partial` completed with
   declared gaps, `blocked` missing input, `failed` an error. Never encode
   failure as an empty success list; artifacts travel by reference (paths, ids,
   handles), never as inlined contents.
2. **Evidence per claim.** A finding without a locator (path:line, test name,
   URL, query) is unverifiable and must be treated as low confidence.
3. **Bounded size, calibrated confidence.** Cap `summary` (≤ ~200 tokens) and
   `findings` (≤ ~50); low-confidence `ok` results get verified or re-run.
4. **Schema-validate on receipt and echo the brief id.** Reject and re-ask once
   on malformed output; never regex-parse prose, and attribute every result by
   the id it echoes.

## 6. Cost Accounting & Budgeting

Delegation multiplies tokens. Account for it before dispatch, not after the bill.

```
worker_cost   = (brief_in + context_read) * p_in + output * p_out
topology_cost = Σ worker_cost + orchestration_cost + retry_cost + integration_cost
orchestration_cost ≈ supervisor_turns * supervisor_context * p
retry_cost    ≈ failure_rate * attempts_per_failure * worker_cost
```

**Budget guardrails**

- **Set the ceiling first.** Allocate the parent's budget across workers before
  spawning: `per_worker_budget = (total − reserve) / planned_width`. Refuse to
  spawn when the plan exceeds it; shrink width or model tier instead.
- **Cap width and per-worker spend.** Fan-out above ~10–15 rarely improves
  quality and always multiplies cost; a runaway worker is the most common cost
  incident. Batch units, hard-stop at the per-worker cap, return `partial`.
- **Match model tier to role.** Router and summarizer can be small; implementer
  and judge usually need the strong model. Paying flagship prices for
  classification is pure waste.
- **Share the cacheable prefix.** Identical system prompt + tool block across
  workers lets prompt caching cut input cost materially. Put volatile content
  (dates, ids, unit-specific text) **after** the stable prefix.
- **Kill early; meter the orchestration layer.** In best-of-N fan-outs the first
  worker to satisfy the objective can cancel its siblings. Supervisor turns
  re-send the growing plan every turn — often 20–40% of total cost — so keep its
  context to contracts, not transcripts.

| Scenario | Workers | Rough multiplier vs single agent |
|---|---|---|
| Fan-out review, 8 units | 8 | 6–9× |
| Pipeline, 4 stages | 4 | 2.5–4× |
| Debate, 1 round + judge | 3 | 3–4× |
| Ensemble of 5 | 5 | 4–5× |
| Supervisor, 6 adaptive steps | 1 + 6 | 4–8× |

The multiplier is the price of the topology. If you cannot state what it buys
(isolation, latency, independence, variance reduction), do not pay it.

## 7. Failure Handoff Patterns

Failure is data. A worker that dies silently is worse than one that fails loudly,
because the parent will synthesize around a hole it cannot see.

| Failure class | Signal | Worker returns | Parent action |
|---|---|---|---|
| Transient (rate limit, timeout) | error code / no response | `failed`, `retryable: true` | Retry with backoff, max 2; then degrade |
| Malformed contract | schema validation fails | `failed`, raw error | Re-ask once with the schema; then substitute |
| Partial completion | some units done | `partial` + `gaps[]` | Integrate with gaps marked; decide if gaps matter |
| Blocked on input | missing file/credential/decision | `blocked` + `needs` | Resolve, then re-dispatch; do not guess |
| Refusal / policy | refusal text | `refused` + reason | Re-scope or escalate; never retry identically |
| Contradiction | two workers disagree | both `ok` | Debate/verify the specific claim; do not average |
| Phantom success | `ok` with empty artifacts | treated as `failed` | Audit the worker; add a non-empty check |

**Rules**

1. **Never let a failure look like success.** Empty list ≠ "no problems found"
   unless the contract explicitly says so.
2. **Retry budgets are per-class.** Transient gets 2 retries, malformed 1,
   refusal 0; give write tasks idempotency keys so a retry cannot duplicate.
3. **Escalate with the contract, not the transcript.** The parent needs
   `status`, `needs`, and evidence — not 8k tokens of the worker's confusion.
4. **Circuit-break the topology.** If > 50% of workers fail, stop dispatching
   and report the systemic cause instead of burning the budget on retries.
5. **Preserve the gap in the final answer.** A synthesized result that hides a
   missing unit is a correctness bug, not a polish decision.

## 8. Anti-Patterns

| # | Anti-pattern | Symptom | Fix |
|---|---|---|---|
| 1 | Subagent for a single tool call | Latency and cost up, quality flat | Call the tool directly |
| 2 | Full transcript as the brief | Brief is huge, worker ignores it | Extract objective + constraints + inputs |
| 3 | Unbounded fan-out | 100 workers, 20 useful | Cap width; batch units per worker |
| 4 | Parallel writers on one file | Lost updates, conflicting patches | Partition paths; serialize shared writes |
| 5 | No result schema | Parent regex-parses prose | Enforce the envelope; validate on receipt |
| 6 | Swallowing failures | Confident answer with a hidden hole | Mandatory status; empty ≠ success |
| 7 | Supervisor redoing the work | Double cost, no isolation benefit | Supervisor integrates only; forbid leaf edits |
| 8 | Recursive spawning | Runaway tree, budget gone in minutes | Spawn only at depth 1; hard depth cap |
| 9 | Flagship model for routing | 10× cost for a label | Small model for classify/summarize |
| 10 | Open-ended debate | Rounds never converge | Fixed rounds + judge rubric + "insufficient evidence" |
| 11 | Fan-out over dependent steps | Races, stale inputs | Pipeline the dependent stages |
| 12 | Divergent worker prefixes | Cache misses everywhere | Shared stable prefix; volatile text last |
| 13 | Measuring "all workers returned" | Green dashboard, wrong answer | Measure task correctness, not completion |
| 14 | Delegating to hide bad decomposition | Workers thrash, briefs overlap | Decompose first; delegate second |
| 15 | Passing context "just in case" | Brief bloat, distractor drift | Minimum necessary facts only |
| 16 | No per-worker token cap | One worker eats the budget | Hard cap + `partial` on breach |

## 9. Worked Example

**Task:** review a 40-file pull request before merge.

1. **Route:** a cheap model classifies the diff (auth, API, tests, docs) at 0.9
   confidence → supervisor path.
2. **Partition:** the supervisor splits it into 6 module units of 4–9 files. Each
   brief carries repo path, file list, PR intent, rubric, and output schema;
   tools are read + diff, **no writes**; 20k-token and 10-turn caps. The shared
   prefix (system + rubric + schema) is identical for cache hits, unit list last.
3. **Fan out** 6 reviewers. Run 3 returns `partial` (2 binary files); run 6 times
   out, retries once, then returns `blocked` with `needs: ["assets/"]`. Both gaps
   are recorded, not dropped.
4. **Resolve the contradiction:** reviewers 1 and 4 disagree on whether the token
   comparison is constant-time. A debate pair plus a judge with the rubric "cite
   the comparison site and library semantics" returns *not constant-time* — a
   high-severity finding, worth the 3 extra workers.
5. **Reduce and account:** the reducer merges 14 findings, dedupes 3, drops 2
   without locators, and reports severity counts, both gaps, and a merge
   recommendation. Total ≈ 9 workers, ~85k tokens, ~7× a single pass — bought
   parallel wall-clock, six independent reads, one verified claim. For a 5-file
   PR the same plan would be over-orchestration: one reviewer, done.

Machine-check the plan before spending: `scripts/orchestration_audit.py` catches
unbounded width, parallel writers, missing contracts, dependency cycles, and
budget overruns; `scripts/render_brief.py` renders a compliant brief from a
worker spec.

## 10. Related Skills

- **a2a-protocol** — when the worker is a remote opaque agent; its task
  lifecycle maps onto this skill's result envelope.
- **context-engineering** — the budget, compaction, and progressive-disclosure
  machinery that decides what belongs in a brief.
- **ai-agent-architecture** — where orchestration sits relative to planning,
  memory, and tool layers; **agentic-eval** — measuring whether the topology
  improved outcomes rather than just spending more tokens.
