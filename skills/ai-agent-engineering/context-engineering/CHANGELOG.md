# Changelog

All notable changes to this skill are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-30

### Added

- Initial release: `context-engineering` skill under the `ai-agent-engineering`
  category.
- **Attention-budget mental model**: four-segment budget (system / task /
  retrieved / output reserve) with healthy share ranges, the non-monotonic
  quality/context curve, token arithmetic for prose and code, and the
  attention-ordering rule (constraints at head, next action at tail, reference
  in the middle).
- **Context rot prevention**: seven-type rot taxonomy (stale plan, phantom
  completion, contradiction, distractor drift, instruction amnesia, verbosity
  creep, tool-output flood) with detection signals and fixes; the three control
  loops (rewrite-in-place state, threshold compaction, pinned invariants).
- **Right-altitude prompting** with a calibration table, and the **2026
  judgment-not-rules** update: replace rule piles with principles + tradeoffs,
  keep hard rules only for safety/schema/irreversibility, and merge conflicting
  rules instead of stacking them.
- **Expressive tool interfaces over example piles**: five interface principles,
  a concrete 600-token-example-pile vs 90-token-interface contrast, and the
  delete-the-examples test.
- **Progressive disclosure / just-in-time loading**: L0/L1/L2 tiers, making
  on-demand detail discoverable without loading it, retrieval discipline, and
  decision-boundary chunking. Documents skills as a progressive-disclosure
  system.
- **Delete-redundancy + one canonical location**: canonical-location rule,
  reference-don't-restate, delete-on-sight, and a redundancy audit table.
- **CLAUDE.md gotcha-only rule**: inclusion/exclusion lists, the
  "would a competent agent get this wrong?" test, and a < 150-line / < 1,500
  token target with per-turn standing-cost arithmetic.
- **Long-horizon triad**: compaction (trigger fractions, cut order, protected
  invariants, verify-after-compaction), structured notes (full schema), and
  sub-agents (when to spawn, return contract, orchestration pattern).
- **12-point pre-ship audit checklist** with pass/fail criteria and a shipping
  score threshold.
- **14 anti-patterns** covering over-retrieval, the ever-growing transcript,
  rule walls, example piles, volatile prefixes, compacting at the wall,
  summarizing the ledger, duplicate truth, full-payload tools, transcript
  returns, tutorial CLAUDE.md files, unmeasured edits, and altitude mistakes.
- **Explicit routing** so the skill does not overlap with
  `agent-memory-management` (cross-session persistence) or
  `skill-portability-and-packaging` (distribution), and defers eval-harness
  construction to `agentic-eval`.
- **`scripts/context_audit.py`**: walks a `skills/` + `CLAUDE.md` tree and flags
  duplicate instruction lines (exact and near-duplicate), volatile text in the
  cacheable prompt prefix (dates, model names, prices, token counts, versions,
  timestamps), skill bodies over 5k rendered tokens, and project instruction
  files over their token budget. Supports `--json`, `--out`, `--strict`, a
  cache-break marker, and a 10-check `--self-test`.
- **`scripts/budget_plan.py`**: token budget planner that emits the four-segment
  table, utilization and headroom, a 75%-of-usable compaction trigger, per-kind
  share warnings (output reserve, system/task/retrieved caps, dilution zone),
  and an optional cost estimate. Segment-name aliases, `--config`, `--json`,
  `--print-schema`, and a 16-check `--self-test`.
- **`evals/evals.json`**: six evaluation cases — four triggering (over-retrieval
  budgeting, long-horizon compaction/notes, tool-interface redesign, CLAUDE.md
  audit) and two routing negatives that must defer to
  `agent-memory-management` and `skill-portability-and-packaging`.
- **`references/context-engineering-guide.md`**: 13-section extended reference
  covering prefill/decode economics, lost-in-the-middle, prompt-cache ordering,
  dilution, allocation procedure, expanded rot taxonomy with code, compaction
  pseudocode and verification, the full structured-notes schema, sub-agent
  orchestration, tool-interface patterns, progressive-disclosure design,
  a measurement method, four worked case studies, a pre-ship worksheet, and a
  glossary.
- MIT `LICENSE` and this changelog.
