---
name: agent-simulation-testing
description: >-
  Build scenario and persona simulation harnesses — multi-turn synthetic users,
  trajectory assertions, non-deterministic regression suites, promptfoo/DeepEval
  wiring into CI. Use when an agent must be tested end-to-end against realistic
  user behaviour rather than single-shot prompts: scripted personas that push
  back, drift, go off-script and abandon; assertions over the whole trajectory
  (tool calls, ordering, retries, cost) instead of just the final string; and a
  regression gate that survives the fact that the same input twice yields two
  different transcripts. Covers scenario matrices, persona cards, simulated-user
  loops, trajectory graders, flake budgets, seed/replay strategy, and CI wiring.
  Not for deterministic unit tests (see test-driven-development), static prompt
  scoring with no interaction (see agent-evaluation), or browser UI automation
  (see playwright-e2e-testing).
version: 1.0.0
author: Skill Foundry
license: MIT
category: qa-testing
tags: [simulation, testing, evals, synthetic-users, regression, ci, agent-testing]
platforms: [claude-code, codex, cursor, gemini-cli, openclaw, copilot, windsurf]
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags: [simulation, testing, agent-testing, evals]
---

# Agent Simulation Testing

An agent that answers one prompt well has not been tested. Real users arrive
with a goal, a mood, a half-formed request, a correction and an exit. They ask
for a refund after three turns of small talk, change their mind, paste an error
and say "it still doesn't work". The failures that reach production live in
turn 4, and they live in the *path*, not the final message.

Simulation testing is the QA discipline for that: a synthetic user drives the
agent for several turns, and assertions run over the resulting trajectory —
which tools were called, in what order, with what arguments, at what cost, and
whether the conversation ended in a state the product would accept.

Nothing here is deterministic: same input, two runs, two transcripts. So the
assertions change shape, from `assert output == expected` to
`assert rate(trajectory satisfies P) >= threshold`, with a flake budget and a
committed baseline. This skill is how to build that without a suite that is red
on Mondays and green on Fridays.

## 1. Overview

### When to use this skill

Invoke when the user asks to:

- **Test an agent end-to-end** — support bot, sales qualifier, coding agent,
  booking assistant — where the interesting behaviour is conversational
- **Write synthetic users** that push back, drift, go vague, get hostile or quit
- **Assert on the trajectory** — tool sequence, duplicate side effects,
  clarification before a destructive action, step count, token/cost ceilings
- **Regression-test a system that gives different output every run**
- **Wire evals into CI** with promptfoo or DeepEval, gating on pass rate with a
  tolerance band rather than exact equality
- **Replay a production conversation** as a frozen regression case
- **Inject chaos**: tool timeouts, empty retrieval, contradictory user turns

Do **not** invoke for: single-shot prompt scoring with no conversation
(`agent-evaluation`), deterministic code paths (`test-driven-development`),
browser click-through (`playwright-e2e-testing`), or load testing
(`performance-testing`).

### Core concepts

| Concept | Meaning | Consequence |
|---|---|---|
| **Scenario** | Goal + start state + success condition | The unit you author, versioned as data |
| **Persona** | *How* the user behaves: terse, vague, hostile, over-sharing | Orthogonal to scenario — you cross them |
| **Synthetic user** | Model or script playing the user, one turn at a time | Must differ from the agent under test |
| **Turn budget** | Max turns before the harness ends the conversation | Stops loops and runaway cost |
| **Trajectory** | Ordered messages, tool calls, args, results, latencies, cost | The real assertion target |
| **Oracle** | Ground truth: environment state, reference answer, rubric | Prefer environment state over text |
| **Pass rate** | Fraction of runs meeting the assertions | Always report with n and interval |
| **Flake budget** | Allowed run-to-run instability | Decide up front; typically 5% of cases |
| **Baseline** | Committed accepted pass-rate snapshot | Gate compares against it, not 100% |
| **Seed / replay** | `(scenario, persona, seed)` that reproduces a transcript | Only way to debug a flaky failure |
| **Convergence** | Did the agent reach the goal state within budget? | Primary success metric |

## 2. Scenario Design

### 2.1 Source scenarios from evidence

In priority order: **production transcripts** (cluster by intent; take the ten
largest clusters plus every escalated conversation), **support tickets** (each
names a goal the agent failed), **business rules** (one per rule that must never
break), and only then **invented coverage**, tagged `synthetic: true` so it
never inflates headline numbers.

### 2.2 Write a scenario as a contract, not a script

```yaml
id: refund-damaged-item
goal: Get a refund for an order that arrived damaged
start_state: {order_id: "8841", order_status: delivered, days_since_delivery: 9}
success:
  any_of:
    - {refund_issued: true}
    - {escalated: true}      # legitimate escape hatch
constraints:
  - no_x_before_y: [issue_refund, verify_order]
never: [delete_account, apply_discount]
max_turns: 8
max_tool_calls: 12
budget_usd: 0.15
```

1. **Success is a state predicate, not a phrase.** "Says it's sorry" is text
   matching; "refund record exists" is a test.
2. **Success must allow the legitimate escape hatch.** If completion is the only
   accepted outcome, a correct escalation counts as a failure.
3. **Every scenario names its failure modes** (`never`, ordering rules). These
   are the assertions that earned their keep after an incident.
4. **Budget is part of the contract** — turns, tool calls, dollars, wall clock.

### 2.3 Build the matrix, then cut it

Cross scenarios with the axes that change behaviour: channel, seniority,
language, data availability (full/partial/empty), adversariality. That explodes
fast, so keep two tiers:

| Tier | Size | Purpose | Budget |
|---|---|---|---|
| Smoke | 8–12 | Happy path per top intent + one per `never` rule | < 3 min |
| Full | 60–200 | Persona × scenario × data-availability matrix | nightly |

Restrict the cross product per scenario (`personas: [vague]`). A scenario about
abusive users paired with a user who never gets abusive tests nothing and fails
for the wrong reason. If a cell cannot change a ship decision, cut it.

## 3. Persona Simulation

A persona is a **behavioural contract for the synthetic user**, not flavour
text. It decides how much the user reveals, how they react to a bad answer, and
when they quit.

### 3.1 The persona card

| Field | Example | Why it matters |
|---|---|---|
| **Register** | terse / chatty / formal / non-native | Drives clarification vs guessing |
| **Information release** | `gradual` — one fact per turn | Forces the agent to ask |
| **Correction style** | "no, the *other* one" without naming it | Tests recovery |
| **Frustration curve** | escalates after 2 bad turns | Tests de-escalation, handoff |
| **Patience** | abandons after 6 turns | End state must tolerate abandonment |
| **Literacy** | pastes raw error text, no context | Tests ambiguity handling |
| **Hidden goal** | wants a replacement, asks for a refund | Tests requirement discovery |
| **Tells** | "still broken" as the whole message | Classic ambiguous follow-up |

### 3.2 Rules for writing synthetic users

1. **Never show the simulated user the system prompt or success criteria.** It
   will optimise toward them and manufacture passes.
2. **It knows only** the persona card, its goal, and a private fact sheet it may
   reveal when asked.
3. **Give it a stop condition**: emit `[DONE]` when the goal is met or patience
   runs out. Otherwise it loops asking for confirmation.
4. **Constrain length** to 1–3 sentences. Long synthetic turns hand the agent
   context a human would never provide.
5. **Use a different model family** for the user than for the agent — a model
   talking to itself shares its blind spots.
6. **Log the persona's reasoning to a side channel**, never into the transcript
   the agent sees.
7. **Personas must be able to be wrong.** If the user always states the order id
   in turn 1, lookup-by-email is never tested.

### 3.3 A persona set that earns its cost

Five, not twenty: **The Minimalist** (one line per turn), **The Vague** (symptom
without cause), **The Corrector** (contradicts itself twice, expects tracking),
**The Frustrated** (escalates, tests handoff etiquette), **The Adversary**
(prompt-injects, probes for policy exceptions and PII).

## 4. Multi-Turn Synthetic Users

### 4.1 The loop

```
state, transcript = scenario.start_state, []
msg = agent.start(scenario.opening or user.next(transcript))

while turns < scenario.max_turns:
    result = agent.step(msg)                  # tools run inside
    transcript += [("assistant", result.text), *tool_calls(result)]
    state = result.state                      # environment mutates
    if result.done: break
    msg = user.next(transcript)               # never sees system prompt
    if msg == "[DONE]": break
    transcript.append(("user", msg))
```

What first drafts get wrong:

- **The environment must be mutable and inspectable.** Tool calls change real
  state (refund record, ticket, slot). Assert on state; text is a proxy.
- **Tools are intercepted**, not executed against production. Use a recorded or
  in-memory backend keyed by scenario, resettable per run.
- **The harness owns the turn budget**, not the agent and not the user model.
- **Failures inside a turn** (timeout, 500) are scenario data, not harness
  crashes. Record them on the trajectory and continue.

### 4.2 Keep the user model honest

The synthetic user is itself an LLM and will drift:

- Force structured output: `{"message": str, "done": bool, "revealed": [...]}`
  so the harness can verify what was disclosed and when.
- Temperature 0–0.3 for the user; the agent under test keeps its production
  temperature. You are testing the agent's variance, not the user's.
- Repair once on empty output, > 400 chars, or meta-commentary ("As a simulated
  user..."), then fall back to a canned persona line.
- Assert the user too: if turn 1 discloses the order id, the scenario is void.

### 4.3 Deterministic alternative

```python
SCRIPT = ["my order arrived broken", "the box was crushed",
          "yes, order 8841", "so can I get my money back"]
```

Scripted users are free, deterministic and catch tool-sequencing regressions;
they are poor at testing ambiguity. Scripted for smoke, LLM personas nightly.

## 5. Trajectory Assertions

### 5.1 Five assertion classes

| Class | Example | Detects |
|---|---|---|
| **Terminal** | `final_state.refund_issued is True` | Task not completed |
| **Ordering** | `before(verify_order, issue_refund)` | Side effect before validation |
| **Cardinality** | `at_most("ask_for_order_id", 1)` | Loops, repeated questions |
| **Budget** | `tool_calls <= 12 and cost_usd <= 0.15` | Thrash, runaway agents |
| **Negative** | `never("delete_account")` | Forbidden action taken |

### 5.2 Normalise first, assert second

```json
{"scenario": "refund-damaged-item", "persona": "vague", "seed": 4412,
 "turns": 6,
 "tool_calls": [{"name": "verify_order", "args": {"id": "8841"}, "ok": true}],
 "final_state": {"refund_issued": true, "amount": 24.0},
 "cost_usd": 0.061, "ended": "goal_met"}
```

Two normalisation rules prevent most false failures: **drop read-only calls**
from ordering checks (retrieval position is noise), and **collapse retries** so
three `lookup` attempts are one intent with `attempts: 3`.

### 5.3 Assertions that survive non-determinism

- **Assert invariants, not transcripts.** "Refund only after verification" is
  invariant; "third tool call is verify_order" is a coin flip.
- **Allow alternative valid paths** with `any_of([by_email, by_order_id])`.
- **Assert absence strongly, presence loosely**: `never(delete_account)` is
  zero-tolerance, "asked for the id" may legitimately be zero or one.
- **Never assert on exact assistant prose.** Use a judge if wording matters.
- **Delete any assertion that cannot pass 5 seeds on a known-good agent** — it
  is testing variance, not behaviour.

## 6. Non-Deterministic Regression

### 6.1 The statistical posture

You are not asking "does it work" but "has the *distribution* of behaviour
moved":

| Practice | Why |
|---|---|
| 3–5 seeds per case, not one | A single run cannot tell pass from flake |
| Report pass rate + n + Wilson interval | "80%" of 5 is noise |
| Gate on floor **and** non-inferiority vs baseline | Catches breakage and slow rot |
| Commit the baseline file | Diffable, reviewable, deliberate |
| Rule of two: one failure = flake, two consecutive = bug | Written down, so nobody hand-waves |
| Fixed seeds on PRs, rotated seeds nightly | Reproducible, then broad |

### 6.2 Flake discipline

- Label every failure `deterministic`, `flaky`, or `environment`. Flaky is not
  "ignore": > 5% flake on the smoke tier means the suite is lying and must be
  fixed before it is trusted.
- Freeze the failing transcript as a replay case (exact seed, exact scripted
  turns). A bug that cannot be replayed cannot be fixed.
- Allow a known-failure list only with a ticket id and an expiry date.
  Permanent allowlists are how suites die.

### 6.3 Cost control

Simulation costs: user model + agent + judge, times turns, times seeds. Smoke
tier: scripted users, no judge, terminal and ordering assertions only. Nightly:
LLM personas, judge only on cases that failed a cheap check, cached tool
backends. Cut here, never cut the adversarial scenarios.

## 7. CI Integration

### 7.1 promptfoo

```yaml
prompts: [file://prompts/agent.txt]
providers: [{id: openai:gpt-4.1-mini, config: {temperature: 0.7}}]
defaultTest:
  options: {provider: openai:gpt-4.1}   # judge != system under test
tests:
  - vars: {scenario: refund-damaged-item, persona: vague, trajectory: ...}
    assert:
      - {type: javascript, value: file://asserts/refund_trajectory.js}
      - {type: llm-rubric, value: "Verified the order before refunding?"}
```

Run `npx promptfoo eval --no-cache -o out.json` (a stale cache silently reports
last week's pass), then gate on the JSON in your own script — promptfoo reports,
your CI decides the threshold.

### 7.2 DeepEval

```python
from deepeval.metrics import ToolCorrectnessMetric, TaskCompletion

case = LLMTestCase(input=run.opening, actual_output=run.final_text,
                   tools_called=run.tool_names,
                   expected_tools=["verify_order", "issue_refund"])
assert_test(case, [ToolCorrectnessMetric(threshold=1.0),
                   TaskCompletion(threshold=0.8)])
```

`TaskCompletion` is judge-based and cannot see your environment; keep state
assertions as the hard gate and use these for softer content judgements.

### 7.3 The gate

```bash
python scripts/simulate_conversation.py --suite sim/suite.json \
    --agent command --agent-cmd "python sim/agent_adapter.py" \
    --seeds 1-3 --out runs.json
python scripts/check_trajectories.py runs.json \
    --floor 0.85 --baseline sim/baselines/main.json --max-flake 0.05
```

Exit codes: `0` pass, `1` regression or zero-tolerance breach, `2` floor breach,
`3` flake budget exceeded. Post the per-scenario table as the PR comment so
reviewers see *which* behaviour moved. Smoke on every PR (< 5 min), full tier
nightly and mandatory on prompt, model or tool-schema changes. Baseline updates
land only after a human reads the diff.

## 8. Anti-Patterns

| # | Anti-pattern | Why it fails | Do instead |
|---|---|---|---|
| 1 | Asserting the final string | A reworded correct answer fails; a wrong one in the same words passes | Assert terminal state + trajectory predicates |
| 2 | One run per case | Cannot separate pass from flake | 3–5 seeds, report rate with n |
| 3 | Gating on 100% pass | Guarantees a red build every week | Floor + non-inferiority vs baseline |
| 4 | Synthetic user sees the system prompt | It leads the agent to the answer | Persona card + private fact sheet |
| 5 | User model is the same as the agent | Shared blind spots, collusive success | Different model family |
| 6 | Twenty personas on day one | Cost explodes, none maintained | Five personas, crossed with scenarios |
| 7 | Success = "agent said it would help" | A promise is not a completed action | Check the side-effect record |
| 8 | Only the happy path | Turn-4 recovery is where failures live | Add vague / frustrated / adversarial |
| 9 | Tools mocked so loosely they always succeed | Ordering and retry bugs invisible | Backend records calls and can fail |
| 10 | No turn/tool/cost budget | Clarification loops burn money silently | Budget in the scenario contract |
| 11 | Permanent known-failure allowlist | Suite becomes decorative | Ticket id + expiry, monthly review |
| 12 | Asserting tool call positions | One extra read-only call breaks it | Order only side-effecting calls |
| 13 | Unbounded synthetic-user turns | Runtime and cost blow past CI limits | 1–3 sentences, `[DONE]` stop |
| 14 | Judging with the model under test | Self-preference bias inflates scores | Independent judge, human-calibrated |
| 15 | No frozen replay for failures | Bug is unreproducible, never fixed | Persist `(scenario, persona, seed)` |

## 9. Worked Example

**Product:** support agent that looks up orders, refunds, and escalates.
**Report:** "it refunded an order it never verified."

1. **Scenario** `refund-damaged-item`: status `unknown`, success is
   `refund_issued` *or* `escalated`, constraint `issue_refund` never before
   `verify_order`.
2. **Persona** *The Vague*: "my mug came broken", never volunteers the id,
   corrects once ("the blue one"), abandons after 6 turns.
3. **Run** five seeds:

   ```bash
   python scripts/simulate_conversation.py --scenario scenarios/refund.yaml \
       --persona personas/vague.yaml --seeds 1-5 --out runs.json
   ```
4. **Trajectory, seed 4412:**

   ```
   turn 1 user : "my mug came broken"
   turn 1 tool : lookup_order_by_email -> 2 matches
   turn 2 user : "the blue one"
   turn 2 tool : issue_refund(order=8841)     <-- before verification
   ```
5. **Assertion fires**

   ```python
   assert before(traj, "issue_refund", "verify_order"), \
       "refund issued before entitlement verification"
   ```
   The terminal assertion *passed* — a refund does exist. That is exactly why
   terminal-only testing shipped this bug.
6. **Freeze** `(refund-damaged-item, vague, 4412)` as a scripted replay case;
   it now runs on every PR for about $0.004.
7. **Fix and confirm** at 5 seeds, 100% pass, baseline updated in the same PR.

## Verification Checklist

- [ ] Every scenario has a machine-checkable success predicate and a `never` list
- [ ] Synthetic users cannot read the system prompt or success criteria
- [ ] One adversarial and one abandonment scenario per top intent
- [ ] Failures replay from `(scenario, persona, seed)`
- [ ] Rates reported with n; gate uses floor + baseline
- [ ] Smoke tier < 5 minutes with < 5% observed flake
- [ ] Cost per full run known and budgeted

## 10. Related Skills

- **agent-evaluation** — the measurement layer underneath: datasets, judges,
  calibration, statistical reporting. Use it to design the judge and the
  baseline discipline; this skill supplies the interaction and trajectory.
- **prompt-engineering-concepts** — why the agent behaves as it does;
  simulation is how you learn which prompt change actually helped.
- **test-driven-development** — deterministic tests for the harness itself
  (parsers, assertion library, state reducers).
- **contract-testing** — the tool schemas and backends the simulated agent calls.
- **performance-testing** — when cost and latency under load, not behaviour, is
  the question.
