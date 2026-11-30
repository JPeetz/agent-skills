# Changelog

All notable changes to this skill are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning follows [SemVer](https://semver.org/).

## [1.0.0] — 2026-11-30

### Added
- Initial release.
- `SKILL.md` — AI token FinOps stack: instrumentation → bucket-level attribution → cache discipline → retrieval-k → retry burn → output caps → batch routing → per-feature/tenant attribution → unit economics → forecast vs. budget. Fixed five-bucket cost model, prompt-cache breakpoint rules (including the timestamp-above-breakpoint bug), the retrieval-k knee method, batch vs. sync decision rules, the cost-per-resolved-ticket unit frame, driver-based forecasting, the Jevons-paradox caveat, a 16-row anti-pattern table, and a worked case study ($18,400 → $3,300, 82% cut at flat quality).
- `scripts/token_audit.py` — stdlib-only JSONL usage auditor: reconstructs cost from bucket tokens, model price and cache read/write, ranks cost by bucket/feature/tenant/model, computes cache hit rate, retry burn ratio and output truncation rate, and emits prioritized savings recommendations with estimated dollar impact. `--self-test` runs against a deterministic golden fixture and validates malformed-input rejection.
- `scripts/cache_prefix_check.py` — scans prompt templates for volatile content (ISO timestamps, dates, UUIDs, emails, per-request/per-user variables, nonces) placed above the cache breakpoint, with severity, line/column, context and advice; supports text/JSON output and directory recursion. `--self-test` covers five cases including the canonical bug and its fix.
- `evals/evals.json` — four positive and two negative evaluation cases (attribution-first, cache diagnosis, measured retrieval-k, unit economics; cloud-FinOps and model-selection near-misses).
- `references/token-finops-guide.md` — extended guide: bucket mechanics, four attribution models, cache break-even math and tables, the retrieval-k accuracy curve, batch routing, retry taxonomy, three forecasting methods with scenario bands, four budgeting strategies, model-tiering order of operations, Jevons economics, a 30-day rollout plan, and directional reference figures.
- `LICENSE` (MIT), `CHANGELOG.md`.

### Notes
- New category: `finance-ops` (4th skill in the category).
- Pricing tables in `token_audit.py` are illustrative defaults for common models; `--prices` overrides them with your contract rates. All figures in the reference are directional and labelled as such.
