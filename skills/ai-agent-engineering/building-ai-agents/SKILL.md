---
name: building-ai-agents
description: >-
  Use this skill when building an AI agent from scratch or taking one from idea
  to a shippable, evaluated product. Activates on "build an agent", "agent from
  scratch", "agent spec", "design an AI agent", "system prompt design", "agent
  I/O schema", "wrap agent in a UI", "agent memory design", "agent that needs
  voice or vision". Runs a 10-stage build pipeline — role/goal, structured I/O,
  behavior and protocol, reasoning and tools, multi-agent logic, memory and RAG,
  voice/vision, output delivery, UI, and evaluation — each stage producing an
  artifact and a gate that must pass before the next. Ships prompt skeletons for
  five agent archetypes and a spec linter (scripts/agent_spec_lint.py) that
  reports which pipeline stages a spec is missing. Defers topology depth and
  architecture audit to the ai-agent-architecture skill.
version: 0.1.0
author: Joerg Peetz
license: MIT
category: ai-agent-engineering
compatibility: >-
  Cross-platform: Claude Code, OpenAI Codex, GitHub Copilot, Cursor, Windsurf,
  Gemini CLI, OpenClaw, Hermes Agent, and any SKILL.md-compatible agent.
tags:
  - agents
  - agent-architecture
  - prompt-engineering
  - tool-use
  - memory
  - evaluation
  - from-scratch
platforms:
  - claude-code
  - codex
  - cursor
  - gemini-cli
  - openclaw
  - copilot
  - windsurf
  - hermes-agent
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: false
  dangerous: false
metadata:
  tags:
    - agents
    - agent-architecture
    - prompt-engineering
    - tool-use
    - memory
    - evaluation
  related_skills:
    - ai-agent-architecture
    - agentic-eval
    - prompt-engineering-concepts
---

# Building AI Agents

## Overview

A 10-stage pipeline that takes an agent from a one-line idea to a shipped, evaluated
product: role → I/O contract → behavior → reasoning/tools → multi-agent → memory →
modalities → output → UI → evaluation. It is the **build spine** — the order in which
to make decisions and the artifact each stage owes.

**Relationship to `ai-agent-architecture` (read this to avoid duplication).** This skill is
the *sequential, from-scratch build path* for someone taking an agent to first ship: the
stage order, the artifact/gate at each stage, fill-in-the-blank prompt skeletons, and a spec
linter. `ai-agent-architecture` is the *senior design and audit reference*: five topology
patterns with trade-offs, a severity-ranked audit framework, ADR templates, and evaluation
design. Use this skill to build; use `ai-agent-architecture` to choose topology under load,
audit an existing system, or record an architectural decision. Where they touch (I/O contract,
multi-agent, eval) this skill defers the depth to that skill.

Source: the "How to Build AI Agents from Scratch" infographic, transcribed verbatim in
`references/how-to-build-ai-agents-from-scratch.md`. Deeper per-stage guidance is in
`references/phase-detail.md`; ready-to-use system prompts are in
`references/prompt-templates.md`.

## When to Use

- "Help me build an AI agent" / "turn this workflow into an agent"
- Designing a new agent's system prompt, tool set, memory model, or output contract
- Auditing an existing agent spec for gaps — run the linter (see Verification)
- Choosing between reasoning frameworks, memory types, or a first interface
- **When not to use:** fine-tuning or training a model; infra/deployment; choosing a topology
  for a high-volume production system or auditing one (use `ai-agent-architecture`); building
  the eval harness scoring code (use `agentic-eval`); prompt-injection defense in depth.

## Core Principle

Build in the order the agent will actually run. **Contract before prompt, prompt before
tools, tools before orchestration, orchestration before memory, memory before UI, and
evaluation last — on a running artifact, never on the design.** Each stage produces one
artifact and one gate; do not start stage N+1 until stage N's gate passes. Jumping to the
UI before the I/O contract settles is the most common reason a demo can never ship.

## The 10-Stage Pipeline

| # | Stage | Artifact it produces | Gate to pass before moving on |
|---|-------|----------------------|-------------------------------|
| 1 | Define role & goal | one-paragraph role statement | you can name who it helps and what it emits |
| 2 | Design structured I/O | input/output schema (Pydantic / JSON Schema) | a sample input validates and a sample output round-trips |
| 3 | Tune behavior & protocol | system prompt + protocol (MCP) | the prompt survives 3 varied inputs without drifting |
| 4 | Add reasoning & tools | tool inventory + reasoning loop | every tool has a typed signature and a failure path |
| 5 | Structure multi-agent logic (if needed) | orchestration graph / role roster | you can justify why one agent is not enough |
| 6 | Add memory & long-term context | memory design (conv / summary / vector RAG) | you can state what is remembered and for how long |
| 7 | Add voice / vision (optional) | modality adapters | the non-text path works end to end |
| 8 | Deliver the output | formatter (Markdown / PDF / JSON) | output is both human-readable and machine-parseable |
| 9 | Wrap in a UI | Gradio / Streamlit / FastAPI surface | a non-author can run it without reading the code |
| 10 | Evaluate & monitor | eval suite + logs/benchmarks | the suite runs green on the shipped build and red on a broken one |

### Per-stage detail

**1 — Define the role and goal.** One paragraph: what the agent does, who it helps, what kind
of output it produces. Worked example from the source: a medical assistant that reads X-rays,
summarizes findings, and speaks results. *Gate:* a stranger can restate the agent's job after
reading only this paragraph.

**2 — Design structured input & output.** Pin the contract with Pydantic or JSON Schema. Avoid
messy free text; make the agent think like an API. *Gate:* a canonical sample input validates
against the input schema and a produced output parses against the output schema.

**3 — Tune behavior & protocol.** Start from a role-based system prompt; iterate with prompt
tuning or prefix tuning; standardize tool/agent interop with MCP. *Gate:* the prompt holds its
tone and boundaries across 3 deliberately varied inputs.

**4 — Add reasoning and tool use.** Pick a reasoning framework (ReAct, Chain-of-Thought) and
give the agent tools (web search, code interpreter, document retriever). *Gate:* every tool has
a typed signature and a defined behavior when it errors or returns empty.

**5 — Structure multi-agent logic (only if needed).** Use an orchestration framework to define
roles and coordination (e.g. Planner / Researcher / Reporter, each with its own I/O schema).
*Gate:* a written justification for why a single agent cannot do the job. If you can't write it,
collapse back to one agent.

**6 — Add memory and long-term context.** Decide what must persist: conversational memory,
summary memory, or vector-based retrieval (RAG). *Gate:* you can state, per memory type, what is
stored, how it is retrieved, and when it expires.

**7 — Add voice or vision (optional).** TTS (Coqui, ElevenLabs) and image understanding
(GPT-4o, LLaMA 3.2 Vision). *Gate:* the non-text path works end to end, not just on the happy
frame.

**8 — Deliver the output.** Format results as Markdown, PDF, or JSON so they are both readable
and parseable. *Gate:* the same result renders for a human and parses for a downstream program.

**9 — Wrap in a UI.** A front-end (Gradio, Streamlit, FastAPI) is what turns the agent into a
product. *Gate:* a non-author can run a task unaided.

**10 — Evaluate and monitor.** Run test prompts and tools end to end; use logs, benchmarks, and
feedback to improve over time. *Gate:* the eval suite passes on the shipped build and fails on a
deliberately broken one.

## Technique Selection (choose the cheapest thing that works)

Don't reach for the heaviest option by default. Pick per row, then record the choice.

| Decision | Cheap / default | Escalate to | When the escalation earns its cost |
|----------|-----------------|-------------|-------------------------------------|
| Reasoning | plain instructions | Chain-of-Thought | multi-step arithmetic/logic where the trace is auditable |
| Reasoning | Chain-of-Thought | ReAct | the task needs tools + observation between steps |
| Memory | conversation buffer | summary memory | context overflows the window |
| Memory | summary memory | vector RAG | the knowledge base is large, changing, or citation-bearing |
| Topology | single agent | multi-agent orchestration | roles have genuinely different tools/prompts and you can justify it (stage 5 gate) |
| Prompting | role-based system prompt | prompt/prefix tuning | behavior must be locked beyond prompt-level steering |
| Interop | direct function calls | MCP | tools must be shared across agents/vendors |
| Output | JSON | JSON + rendered view | a human reads the same result a program parses |
| Interface | CLI script | Gradio/Streamlit | a non-author must run it |
| Interface | Gradio/Streamlit | FastAPI | it must be called by other services |

## Prompt Skeletons

Every agent needs a role-based system prompt (stage 3). Start from the archetype closest to
your role statement in `references/prompt-templates.md` (assistant, researcher, code/tool agent,
domain expert, multi-agent orchestrator). Each template is a fill-in-the-blanks block: role,
scope, output contract, tool policy, refusal rules, and stop conditions. Ground every agent in a
real reference where one exists — do not invent a persona the task did not ask for.

## Pitfalls

1. **Building the UI first.** It feels productive and hides a broken contract. Contract is stage 2;
UI is stage 9.
2. **Multi-agent by default.** Orchestration adds latency, cost, and failure modes. Pass stage 5's
justification gate or stay single-agent.
3. **Unbounded tool output into context.** A tool that returns 50k tokens will evict your
instructions. Cap and summarize tool returns at the boundary.
4. **Memory with no expiry story.** "Remember everything" becomes stale context that contradicts
current input. Every memory type needs a write, read, and expiry rule (stage 6 gate).
5. **Evaluating on the design, not the artifact.** Run the eval suite against the running build;
red on a broken build proves the suite works.
6. **Delegating a spec-less task.** An agent with no stage-2 output contract invents a format.
Pin stage 2 before stage 3.
7. **Fabricated capability.** Never claim a stage is done without the artifact. A gate that was
never exercised is not passed.

## Verification

Run the spec linter against the agent's spec file (Markdown, YAML, or JSON). It checks the
flattened text for evidence of each pipeline stage and exits non-zero on a missing core stage.

```
python scripts/agent_spec_lint.py path/to/agent-spec.md
```

Proven behaviour: a spec covering all core stages exits 0; a spec missing I/O, memory, delivery,
UI, and evaluation exits 1 and names the gaps. Treat a green run as a floor, not a substitute for
the per-stage gates above — the linter checks presence of concerns, the gates check they are
correct.

## Related

- `ai-agent-architecture` — topology patterns, audit framework, ADRs, evaluation design (depth)
- `agentic-eval` — rubric judges, calibration, pairwise ranking, eval harness scoring code
- `prompt-engineering-concepts` — the underlying prompting techniques as a selection table