# Changelog

All notable changes to this skill are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versioning follows [SemVer](https://semver.org/).

## [1.0.0] — 2026-12-07

### Added

- Initial release.
- `SKILL.md` — agentic payments stack: the three-rail model (x402 / AP2 / ACP) and how they compose; the x402 v2 message flow (`PAYMENT-REQUIRED` → `PAYMENT-SIGNATURE` → facilitator `/verify` → work → `/settle` → `PAYMENT-RESPONSE`), CAIP-2 networks, USDC atomic units, EIP-3009 nonce semantics; the AP2 mandate chain (Intent → Cart → Payment) for human-present and human-not-present modes; the ACP checkout-session state machine and Shared Payment Token flow; a 12-row spend-guardrail table with reserve→settle→release discipline; idempotency keys, the settled-but-no-response window, an append-only ledger and daily three-way reconciliation; a 16-row anti-pattern table; and a worked end-to-end example (agent buying GPU credits for $0.50 USDC on Base).
- `scripts/x402_spend_guard.py` — stdlib-only helper with three subcommands:
  - `check` evaluates a `PaymentRequirements` object against a policy (scheme,
    network/asset/merchant allowlists, per-tx cap, timeout ceiling, velocity,
    approval threshold, run and daily budgets including reservations) and returns
    allow / approve / deny with every failed rule.
  - `key` derives a deterministic idempotency key from payment *intent* fields,
    deliberately excluding nonce and timestamps so retries collapse to one charge.
  - `reconcile` performs a three-way match over a JSONL ledger and classifies
    exceptions (`paid_not_delivered`, `delivered_not_paid`, `amount_mismatch`,
    `duplicate`, `unmatched_tx`).
  - `--self-test` runs 24 deterministic assertions covering atomic-unit
    conversion, cap boundaries, allowlist denial, budget reservation, approval
    tiers, timeout, key stability/nonce-independence, and reconciliation cases.
- `references/x402-protocol-guide.md` — extended reference: roles and sequence
  diagram, v2 wire schemas (`PaymentRequired`, `PaymentPayload`,
  `SettlementResponse`), the facilitator contract and verify-before-work rule, a
  security-properties table with buyer/seller invariants, the settled-but-no-
  response analysis, Bazaar discovery, a v1→v2 migration checklist, and an error-
  code table.
- `evals/evals.json` — five positive and three negative evaluation cases
  (x402 v2 loop, lost-200 ambiguity, prompt-injected payee, AP2 HNP cart
  conformance, ACP dropped `shared_token`; near-misses routed away: traditional
  storefront checkout, crypto speculation, and LLM token-cost optimization).
- `LICENSE` (MIT), `CHANGELOG.md`.

### Notes

- x402 field names and headers target **v2** (post 2025-12-09 header rename);
  v1's `X-PAYMENT` / `X-PAYMENT-RESPONSE` are explicitly called out as
  incompatible in both `SKILL.md` and the reference.
- AP2 is versioned pre-1.0 (0.2 at time of writing); treat mandate field shapes
  as moving and pin a version.
- Reference figures (block times, fee economics) are directional and labelled as
  such.
