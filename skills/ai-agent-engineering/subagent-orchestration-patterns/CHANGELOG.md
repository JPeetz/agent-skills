# Changelog

All notable changes to this skill are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-07

### Added

- Initial release: `subagent-orchestration-patterns` under the
  `ai-agent-engineering` category.
- **Topology catalog** with control flow, ASCII diagrams, failure modes, and
  cost/latency profiles for supervisor, fan-out/fan-in, pipeline, debate,
  ensemble, and router — plus a one-table selection guide.
- **Context isolation economics**: the transfer-cost equation (brief + return),
  the reading-vs-conclusion delegation heuristic, re-derivation tax, and shared
  prompt-cache prefix discipline.
- **Tool scoping by role**: least-privilege table, one-writer-per-path rule,
  spawn-depth cap, and a per-worker scope schema.
- **Result contracts**: a standard envelope (`status`, `summary`, `findings`,
  `artifacts`, `confidence`, `open_questions`, `tokens_used`, `next_action`)
  with seven contract rules and schema-validation-on-receipt.
- **Cost accounting**: per-worker and topology cost formulas, per-worker budget
  allocation, width/turn caps, model-tier matching, retry budgeting, and a
  multiplier table by topology.
- **Failure handoff**: seven-class failure taxonomy mapped to worker returns and
  parent actions, phantom-success detection, per-class retry budgets,
  idempotency keys, and circuit breaking.
- **16-row anti-pattern table** covering single-tool delegation, transcript
  briefs, unbounded fan-out, parallel writers, missing contracts, swallowed
  failures, and unbudgeted recursion.
- **Worked example**: 40-file PR review as router → supervisor → fan-out →
  targeted debate → reducer, with costs and gap handling.
- **`scripts/orchestration_audit.py`**: validates a JSON orchestration plan
  (unknown topology, duplicate ids, missing contracts/failure policy, parallel
  writer collisions, dependency cycles, dependent fan-out workers, budget
  overrun, unbudgeted writes, width/depth warnings), estimates cost, and ships a
  `--self-test`.
- **`scripts/render_brief.py`**: renders a deterministic, contract-complete
  subagent brief from a plan worker spec, with a `--self-test`.
- **`references/subagent-patterns-guide.md`**: implementation guide with a
  Python reference supervisor, brief and judge prompt templates, a testing
  strategy, and per-platform notes.
- Seven evals, including two negative activation cases (A2A protocol
  integration; single-agent long-horizon context engineering).
