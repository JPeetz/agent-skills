---
name: agentic-payments-x402
description: >-
  Integrate agent-initiated payments — the x402 HTTP-402 stablecoin flow, AP2 mandates,
  ACP checkout, plus spend limits, idempotency keys, and reconciliation.
version: 1.0.0
author: Skill Foundry
license: MIT
category: finance-ops
tags:
  - agentic-payments
  - x402
  - stablecoin
  - finops
  - payment-gateway
  - web3
  - blockchain
platforms:
  - claude-code
  - codex
  - cursor
  - gemini-cli
  - openclaw
  - copilot
  - windsurf
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags:
    - agentic-payments
    - x402
    - stablecoin
    - finops
  related_skills:
    - ai-token-finops
    - financial-modeling
    - month-end-close
---

# Agentic Payments (x402 / AP2 / ACP)

Letting an agent spend money is not "add a Stripe key and call `charge()`". Three
distinct problems have to be solved at once: **how the agent pays a machine
endpoint** (x402 — HTTP 402 plus stablecoin), **how a human's consent is proven
after the fact** (AP2 — signed mandates), and **how a purchase completes against
a real merchant's cart and inventory** (ACP — checkout sessions and scoped
payment tokens). This skill covers all three, then the two disciplines that keep
them from becoming an incident: spend guardrails and idempotent reconciliation.

## Overview

An agentic payment is a **programmable authorization** followed by a
**settlement** that may land on-chain, at a card network, or in a merchant's
PaymentIntent. The authorization is the part you control and must make
inspectable; the settlement is the part that must be reconciled, never assumed.

Three rails, three jobs — they compose rather than compete:

| Rail | Job | Who moves the money | Artifact that proves consent |
|------|-----|---------------------|------------------------------|
| **x402** | Machine-to-machine micro-payment over HTTP | Stablecoin (USDC) on-chain | Signed payment payload + settlement tx |
| **AP2** | Prove a human authorized the agent | Card / bank / stablecoin (wraps any) | Intent → Cart → Payment mandate chain |
| **ACP** | Complete a purchase at a merchant | Merchant's PSP (e.g. Stripe SPT) | Checkout session + shared payment token |

The operating rule: **authorize before you act, verify before you settle,
reconcile before you sleep.** An agent that can pay is an agent that can be
drained by a bug, a prompt injection, or a replay. Every section below exists to
close one of those holes.

## x402 Protocol (HTTP 402 + stablecoin)

x402 revives the long-reserved `402 Payment Required` status as a working
payment negotiation. A resource server states its price in a machine-readable
header; the client signs a stablecoin transfer off-chain; a **facilitator**
verifies and settles it. No API keys, no accounts, no invoicing — one request and
one retry.

**Roles:**

- **Client** — the buying agent. Holds a wallet key, signs the payment payload.
- **Resource server** — the seller. Returns `402`, then the paid resource.
- **Facilitator** — optional but near-universal. Exposes `POST /verify`,
  `POST /settle`, `GET /supported`. Absorbs chain RPC, gas, nonce and reorg
  handling so the API never runs a node.

**The v2 message flow (all protocol data travels in Base64-encoded JSON headers,
not the body):**

1. Client requests the resource with no payment attached.
2. Server returns `402` with a `PAYMENT-REQUIRED` header carrying a
   `PaymentRequired` object: an array of acceptable `PaymentRequirements`
   (scheme, network, amount, asset, `payTo`, `resource`, `maxTimeoutSeconds`).
3. Client picks one requirement, builds and signs a `PaymentPayload`.
4. Client retries the **same** request with a `PAYMENT-SIGNATURE` header.
5. Server posts `{x402Version, paymentPayload, paymentRequirements}` to the
   facilitator's `/verify`. **Verify must not write state.**
6. Only on `isValid: true` does the server run the protected handler.
7. Server posts the same body to `/settle`; the facilitator broadcasts the
   transfer and pays gas.
8. Server returns `200` with the resource and a `PAYMENT-RESPONSE` header
   (`success`, `transaction`, `network`, `payer`).

**Key wire facts:**

- **Headers changed in v2.** v1 used `X-PAYMENT` / `X-PAYMENT-RESPONSE` with
  terms in the 402 body. v2 uses `PAYMENT-REQUIRED`, `PAYMENT-SIGNATURE`,
  `PAYMENT-RESPONSE`. The two versions are **not wire-compatible** — pin the
  protocol version and do not mix client and server SDK majors.
- **Networks are CAIP-2 IDs**: `eip155:8453` (Base), `eip155:84532` (Base
  Sepolia), `eip155:1` (Ethereum), `solana:<genesis-prefix>` (Solana). A bare
  string like `base-sepolia` is v1.
- **`amount` is atomic units.** USDC has 6 decimals: `8000` = $0.008. Getting
  this wrong by 10^6 is the most expensive rounding error in the protocol.
- **`exact` scheme on EVM** uses EIP-3009 `transferWithAuthorization`: the signed
  payload contains `from`, `to`, `value`, `validAfter`, `validBefore`, and a
  32-byte `nonce`, plus a 65-byte EIP-712 signature. Permit2 is an alternate
  transfer method with a different payload shape.
- **The asset is almost always USDC** — a stablecoin, which is the point: the
  price you quote is the value that settles.
- **Discovery** (optional) ships as the **Bazaar** extension so a buyer can find
  paid endpoints without knowing them in advance.

The authoritative schema is `type PaymentRequirements` in the x402 spec repo; the
extended walkthrough, decoded header examples and error-code table are in
`references/x402-protocol-guide.md`.

## AP2 Mandates

AP2 (Agent Payments Protocol) answers a different question than x402: *not "how
does the agent pay" but "how do we prove a human authorized this agent to buy
this?"* It defines a chain of **signed Verifiable Credentials (W3C VC) called
Mandates**. Each link is cryptographically tamper-evident; together they are a
portable audit trail that survives even if every server log is lost.

| Mandate | Signed by | Contains | Purpose |
|---------|-----------|----------|---------|
| **Intent Mandate** | User | What to buy, merchant/category scope, **spend limits**, expiry | Standing authorization & constraints |
| **Cart Mandate** | Merchant, counter-signed by user (HP) or agent (HNP) | Exact items, prices, tax, shipping, total | "What you see is what you pay" |
| **Payment Mandate** | Payment credential provider | Payment method ref, amount, agent participation flag | Risk signal to network/issuer |

**Two authorization modes:**

- **Human-Present (HP)** — the user is in the loop. The Intent Mandate is broad
  ("this merchant, this category"); the user **signs the Cart Mandate
  themselves** at checkout. The user's signature is the binding authorization.
- **Human-Not-Present (HNP)** — the agent runs autonomously against a standing
  Intent Mandate. The agent counter-signs the Cart Mandate **only if the cart
  conforms to the Intent's constraints** (merchant scope, item limits, total
  ≤ ceiling). This is where most agentic-payment risk lives: the constraint
  check is the whole safety mechanism.

**What AP2 is and is not:** it is the **consent and non-repudiation layer**. It
does not move money. It wraps cards, bank rails, or an x402 stablecoin transfer —
a dispute can be answered by producing the three signed artifacts showing exactly
what was authorized. AP2 rides on A2A as its transport extension; version it
(e.g. `0.2`) because pre-1.0 field shapes still move.

**Implementation rule:** treat a mandate as an **input to your policy engine**,
not a substitute for one. Verify the VC signature, check expiry, check the cart
is within intent bounds, and only then construct the payment. Never let a Cart
Mandate's own self-declared total be the thing you compare the charge to.

## ACP Checkout Flow

ACP (Agentic Commerce Protocol, OpenAI + Stripe) standardizes the **agent ↔
merchant** exchange for a real purchase with a real cart. The merchant remains
merchant of record; the agent just drives checkout. The money never touches the
agent — a **Shared Payment Token (SPT)** is a scoped reference the merchant
redeems through its existing PSP.

**Checkout session state machine:**

```
not_ready_for_payment → ready_for_payment → in_progress → completed
                                                 └────────→ canceled
```

**Endpoints (representative):**

- `POST /checkout_sessions` — create a session from the agent's intent.
- `GET /checkout_sessions/:id` — read line items, totals, shipping, tax.
- `POST /checkout_sessions/:id` (update) — change quantities, address, method.
- `POST /checkout_sessions/:id/complete` — submit payment token + billing; the
  merchant charges and returns the order confirmation.
- `POST /checkout_sessions/:id/cancel` — abandon with an `intent_trace`.

**Protocol conventions:** a date-based `API-Version` header (e.g.
`2026-01-30`), Bearer auth, and **`Idempotency-Key` on every mutating call**.

**Shared Payment Token (SPT) — the security primitive:** a token bound to
*one merchant, one maximum amount, one currency, one checkout session, one
expiry, one-time use*. It never exposes a card number. The agent passes it on
`complete`; the merchant calls Stripe with
`payment_method_options.shared_token = <spt>` on the PaymentIntent. Stripe
validates the token against the user's authorized scope before charging.

**The classic silent failure:** an internal PaymentIntent wrapper whitelists
known fields and **drops `shared_token`**. The charge still succeeds — but on the
user's *default* card, outside the authorized scope, breaking the audit trail.
Always assert the token field survives your wrapper; log the resolved payment
method id.

**How the three compose:** ACP defines *merchant-side* checkout; AP2 supplies
*proof of consent*; x402 is the *machine-native stablecoin rail*. A single
purchase can carry an AP2 mandate chain, execute through an ACP session, and — for
a machine seller — settle via x402. Do not assume one protocol replaces another.

## Spend Limits & Guardrails

A payment-capable agent without limits is a liability with an API key. Enforce
limits **in the policy engine, before signing** — never rely on the seller, the
facilitator, or the model to enforce them. Deny by default.

| Guardrail | Rule | Why |
|-----------|------|-----|
| Per-transaction cap | `amount ≤ T_max` per single payment | Bounds a single bad call |
| Per-run/session budget | cumulative `≤ B_run` across a task | Bounds an agent that loops |
| Rolling window budget | `≤ B_day` / `B_hour` over settled txs | Bounds a runaway agent |
| Merchant allowlist | `payTo` ∈ approved set (or CAIP-2 + address) | Blocks prompt-injected payees |
| Asset allowlist | only USDC (or named stables) | Stops draining into a memecoin |
| Network allowlist | only reviewed chains (e.g. Base mainnet) | Avoid unknown-bridge risk |
| Price-drift tolerance | `amount ≤ quoted × (1 + δ)` | Catches a seller re-pricing the 402 |
| Approval threshold | `amount > A` → human approves | Escalation tier for big spend |
| Velocity limit | `≤ N` payments per window | Blocks rapid-fire drain |
| Timeout ceiling | honor `maxTimeoutSeconds`, cap it | Limits stale-authorization replay |
| Fee/gas ceiling | reject if fee eats the margin | Micro-payments must stay positive |
| Kill switch | one flag halts all signing | Incident containment |

**Reservation before spend, reconcile after.** Before signing, atomically
*reserve* the amount against the run/window budget. On settlement, convert the
reservation to *actual*; on failure/timeout, *release* it. Without reservation,
two concurrent payments each see "budget available" and together blow the cap —
a classic TOCTOU bug in spend control.

**Approval tiers** (example): auto-approve `< $1`; log-and-approve `$1–$25` by
policy; require human for `> $25` or any new merchant, or any first payment to a
merchant. Tie the threshold to the same Intent Mandate ceiling so AP2 and your
engine agree.

## Idempotency & Reconciliation

Agents retry. Networks drop responses. Chain settlements are final but the `200`
that reports them can be lost. The two disciplines below are what keep retries
from becoming double charges.

**Idempotency keys.** Derive a deterministic key per logical intent, e.g.
`sha256(agent_id | task_id | resource | amount | asset | payTo)`, and reuse it on
every retry of that intent. The server stores `key → response` for a TTL and
replays the stored response instead of re-charging. For ACP, put it in the
`Idempotency-Key` header. For your own x402 seller, implement the same store.
**Do not** fold the nonce or timestamp into the key — that makes every retry a
new key and defeats the purpose.

**The dangerous window in x402.** EIP-3009's `nonce` makes the *on-chain* transfer
single-use, so the chain will not double-settle. But consider: the transfer
settles, then the response is lost in transit. The client retries. The nonce is
already consumed, so the facilitator rejects the *second* settle — but the client
never saw the 200 and may not know the resource was paid for. Handle it by
**looking up settlement by nonce/tx** (from `PAYMENT-RESPONSE` if caught, else a
facilitator/explorer query) and returning the cached result, not by re-signing a
fresh authorization.

**Append-only ledger.** Record four immutable events per payment:
`intent` → `authorization` (signed payload/mandate) → `settlement` (tx hash or
PaymentIntent id) → `fulfillment` (resource/order delivered). Every dollar must be
reconstructible from this ledger.

**Three-way match (daily):** reconcile **on-chain transfers / PSP charges** ↔
**ledger settlement** ↔ **invoices or fulfilled resources**. Break the match into
an exception queue with a reason: `paid_not_delivered`, `delivered_not_paid`,
`amount_mismatch`, `duplicate`, `unmatched_tx`. Do not silently drop mismatches —
an unreconciled agent payment is an audit finding waiting to happen.

**Dispute evidence.** Keep the full mandate chain and the settlement artifact.
For AP2, hand over Intent → Cart → Payment mandates; for x402, the signed payload,
nonce and tx hash. That bundle is the answer to "prove the agent was authorized."

## Anti-Patterns

| # | Anti-pattern | Why it hurts | Do instead |
|---|--------------|--------------|------------|
| 1 | Trusting the model to respect budget | Prompt injection bypasses instructions | Enforce caps in a policy engine before signing |
| 2 | Checking budget without reserving it | Concurrent payments both pass, cap blown | Atomically reserve → settle → release |
| 3 | Treating `amount` as dollars | USDC 6 decimals: off by 10^6 | Always treat amount as atomic units, assert decimals |
| 4 | Mixing x402 v1 and v2 headers | Not wire-compatible; silent 402 loops | Pin `x402Version`, use one SDK major |
| 5 | Performing work before `/verify` | Free work on invalid payment | Verify → work → settle |
| 6 | Skipping `/settle` after `/verify` | Verified ≠ paid; no funds move | Always settle; confirm `success` |
| 7 | Regenerating the idempotency key per retry | Every retry charges again | Deterministic key per intent, reuse on retry |
| 8 | Re-signing after a lost 200 | Nonce consumed; ambiguous state | Look up settlement by nonce/tx, replay result |
| 9 | Blind payee from the 402 | Attacker-supplied `payTo` drains funds | Allowlist `payTo` + network + asset |
| 10 | Accepting cart total from Cart Mandate | Self-declared total defeats the check | Compare charge to Intent ceiling, recompute total |
| 11 | Dropping `shared_token` in the PI wrapper | Charges default card, breaks audit trail | Assert token survives; log resolved method |
| 12 | No rolling-window limit | Agent loops and drains in minutes | Velocity + hourly/daily caps |
| 13 | Settling to unknown chains | Bridge/contract risk, no recovery | Network allowlist |
| 14 | Treating on-chain finality as reconciliation | Paid ≠ delivered ≠ invoiced | Daily three-way match with exception queue |
| 15 | Storing card/secret material in the agent | One compromise = full drain | Use scoped tokens (SPT) and mandate refs only |
| 16 | Ignoring `maxTimeoutSeconds` | Stale authorizations replay later | Honor and cap the validity window |

## Worked Example — agent purchasing compute credits

An agent needs GPU compute and buys **credits from a machine seller** priced in
USDC on Base. Constraints: per-tx cap `$0.50`, run budget `$5.00`, merchant
allowlist contains the seller, auto-approve below `$25`.

**Step 1 — request, get terms.** The agent `GET`s the credits endpoint with no
payment. The seller returns `402` with a `PAYMENT-REQUIRED` header. Decoded:

```json
{
  "x402Version": 2,
  "accepts": [{
    "scheme": "exact",
    "network": "eip155:8453",
    "amount": "500000",
    "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
    "payTo": "0x3C5C...d5fA",
    "resource": "https://gpu.example/credits/1000",
    "maxTimeoutSeconds": 120,
    "extra": { "name": "USD Coin", "version": "2" }
  }]
}
```

`amount` `500000` atomic = **$0.50** — exactly the per-tx cap, so it passes
(`≤`, not `<`). Policy checks: asset is USDC ✓, network is Base ✓, `payTo` is on
the allowlist ✓, `$0.50 ≤ $0.50` cap ✓, reserving $0.50 leaves $4.50 of the $5
run budget ✓. Auto-approve (well under $25).

**Step 2 — reserve and sign.** The engine atomically reserves `$0.50` against the
run budget, then signs an EIP-3009 authorization: `to = payTo`, `value = 500000`,
`validBefore = now + 120`, fresh 32-byte `nonce`. Idempotency key =
`sha256(agent|task-4417|/credits/1000|500000|USDC|0x3C5C...)`.

**Step 3 — retry with payment.** The agent re-sends the request with the
Base64 `PAYMENT-SIGNATURE` header. Seller calls `/verify` → `isValid: true`, runs
the credit-issuance handler, calls `/settle`. Facilitator broadcasts the transfer
and pays gas.

**Step 4 — 200 + settlement.** Seller returns the 1,000 credits and a
`PAYMENT-RESPONSE`:

```json
{ "success": true, "transaction": "0x9f2a...be71",
  "network": "eip155:8453", "payer": "0xAgent..." }
```

**Step 5 — ledger + reconcile.** Four rows written: `intent` (task-4417),
`authorization` (payload+nonce), `settlement` (tx `0x9f2a...be71`, $0.50),
`fulfillment` (1,000 credits). Reservation becomes actual; run budget now $4.50.
Overnight, the three-way match confirms the on-chain USDC transfer of 500000
atomic to `0x3C5C...` equals the ledger settlement equals the credits delivered.
Match ✓.

**Failure variant — lost 200.** Suppose settlement succeeds but the response is
dropped. The agent retries with the *same* idempotency key. The seller's store
finds the key → returns the cached 200 and credits. If the seller had no store,
the agent would query settlement by `nonce`/tx before re-signing, because the
nonce is now consumed and a fresh authorization would be a **second** $0.50
charge. Either way: one payment, one credit grant.

## Related Skills

- **ai-token-finops** — the other half of agent unit economics. This skill covers
  money the agent *pays out*; token FinOps covers the *model spend* that produced
  the decision to pay. Reconcile both into one cost-per-task number.
- **financial-modeling** — budget envelopes, burn forecasts, and the approval
  thresholds that back the guardrail table.
- **month-end-close** — fold the agent payment ledger into the close and the
  exception queue into the reconciliation pack.
- **saas-metrics-coach** — when agent payments are customer-facing, translate
  settled volume into revenue and unit-cost metrics.
