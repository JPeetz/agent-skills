# Phase Detail — expanding the 10 stages

Deeper guidance for stages that need it. SKILL.md holds the spine; this file holds the
how. Each section ends with the same artifact/gate contract as the spine.

## Stage 2 — The I/O contract

Write two schemas and refuse to proceed without them:

```python
from pydantic import BaseModel, Field

class AgentInput(BaseModel):
    task: str = Field(..., description="The user's request, verbatim")
    context: list[str] = Field(default_factory=list, description="Retrieved or supplied context")

class AgentOutput(BaseModel):
    answer: str
    citations: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
```

Rules that prevent rework:
- Every field is typed; no `Any` without a written reason.
- The output schema is a superset of what the UI (stage 9) and any downstream program need.
- Errors are a modelled branch, not an exception: add an `error: str | None` path or a status enum.

*Artifact:* the two schemas + one passing sample each.

## Stage 3 — Behavior as a locked contract

A role-based system prompt has six blocks in this order: Role, Scope (what it does NOT do),
Output contract (points at the stage-2 schema), Tool policy, Refusal rules, Stop conditions.
Iterate at prompt level until stable; reach for prefix/prompt tuning only when behavior must be
locked beyond what prompting can steer (see the selection table in SKILL.md).

## Stage 4 — Reasoning loop and tool inventory

For each tool record: name, typed signature, side effects, timeout, and the empty/error behavior.
Prefer ReAct when the model must act, observe, then act again; prefer plain Chain-of-Thought when
the reasoning is internal and the trace only needs to be readable. Cap tool returns at the boundary
(summarize large results before they enter context).

## Stage 5 — When multi-agent actually pays

Multi-agent earns its cost when roles need (a) different tools, (b) different system prompts, or
(c) independent evaluation — and coordination cost is lower than a monolith. Otherwise collapse to
one agent with a routing prompt. If you keep multiple agents, give each its own stage-2 I/O schema
and define the handoff payloads explicitly (Planner → Researcher → Reporter).

## Stage 6 — Memory design worksheet

Answer three questions per memory type before writing code: what is written, how it is retrieved,
and when it expires.

| Type | Write | Read | Expires |
|------|-------|------|---------|
| Conversation buffer | every turn | last N turns | session end |
| Summary memory | on threshold | rolling summary | session end / TTL |
| Vector RAG | on ingest | similarity search | on source update |

RAG only earns its cost when the corpus is large, changing, or must be cited. For small static
facts, put them in the system prompt instead.

## Stage 10 — Evaluation that can actually fail

An eval that has never rejected anything is untested. Ship at least: (a) N golden inputs with
expected outputs, (b) a rubric or exact-match grader, (c) a deliberately broken build the suite
must flag. Wire the suite into CI so "the suite ran" is a fact, not a claim. Log tool calls, token
spend, latency, and refusals — feedback without telemetry cannot improve the agent.
