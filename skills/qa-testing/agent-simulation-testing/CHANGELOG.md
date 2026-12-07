# Changelog

All notable changes to this skill are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] — 2026-12-07

### Added
- Initial release of `agent-simulation-testing` (qa-testing category).
- Scenario contract model: goal, start state, machine-checkable success
  predicate, `must_not`/`never` list, and turn/tool/cost budgets.
- Persona card schema (register, information release, correction style,
  frustration curve, patience, hidden goal) with the isolation rule that a
  synthetic user never sees the system prompt or success criteria.
- Multi-turn synthetic-user loop with scripted and LLM-backed drivers, turn
  budget ownership, and user-model repair/fallback handling.
- Trajectory assertion classes: terminal state, ordering, cardinality,
  forbidden tools, budgets, content.
- Non-deterministic regression posture: multi-seed runs, Wilson intervals,
  absolute floor plus non-inferiority vs a committed baseline, flake budget,
  rule-of-two for failures, frozen replay cases.
- CI integration for promptfoo and DeepEval, including judge-provider
  separation and PR-vs-nightly tiering.
- 15-row anti-pattern table.
- `scripts/simulate_conversation.py` — stdlib-only harness with `mock`,
  `replay`, and `command` agent adapters; emits normalised run JSON.
- `scripts/check_trajectories.py` — gate with exit codes `0` pass,
  `1` regression/zero-tolerance, `2` floor breach, `3` flake budget.
- `scripts/fixtures/suite.json` — self-test suite (2 scenarios, 2 personas)
  used to exercise the harness in CI and as a worked example.
- `references/simulation-testing-guide.md` — schemas, assertion library,
  statistics, CI YAML, chaos-injection table, debugging recipe, cost model.
- `evals/evals.json` — 7 positive and 3 negative trigger cases.
