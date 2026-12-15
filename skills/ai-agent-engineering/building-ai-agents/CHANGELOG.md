# Changelog

## [0.1.0] - 2026-12-15

### Added
- Initial release: `building-ai-agents` under `ai-agent-engineering`.
- The 10-stage build pipeline (role/goal → structured I/O → behavior/protocol → reasoning/tools → multi-agent → memory/RAG → voice/vision → output delivery → UI → evaluation), each stage paired with the artifact it produces and a gate that must pass before the next.
- Technique-selection table: reasoning (instructions → CoT → ReAct), memory (buffer → summary → vector RAG), topology (single → multi-agent), prompting, interop (calls → MCP), output, and interface — with the cost that justifies each escalation.
- Five fill-in-the-blank prompt skeletons (assistant, researcher, code/tool agent, domain expert, multi-agent orchestrator) in `references/prompt-templates.md`, built on a six-block structure (role, scope, output contract, tool policy, refusal rules, stop conditions).
- `scripts/agent_spec_lint.py` — a stdlib spec linter that reads an agent spec (Markdown/YAML/JSON) and reports which pipeline stages it is missing; exits non-zero on a missing core stage (proven: pass fixture → exit 0, fail fixture → exit 1 naming the gaps).
- `evals/evals.json` — 6 cases (5 positive triggers, 1 negative routing case).
- `references/how-to-build-ai-agents-from-scratch.md` — verbatim transcription of the source infographic, credited.
- Explicit scope boundary against `ai-agent-architecture` (build spine vs. design/audit depth) to avoid duplication.