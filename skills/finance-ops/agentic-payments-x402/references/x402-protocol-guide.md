# x402 Protocol — Extended Reference

Companion to `SKILL.md` §2. Covers the message schemas, the facilitator
contract, security properties, and the operational failure modes in detail.
Figures and field names reflect **x402 v2**; v1 differs and is not
wire-compatible.

## 1. Why HTTP 402, and why stablecoin

RFC 9110 reserves `402 Payment Required` "for future use" and never defined a
body. x402 fills that gap with three properties HTTP already has: a status code,
request headers, and a retry. The result is a payment that needs no account, no
API key, and no session — ideal for machine clients that appear, buy one call and
disappear.

Stablecoin (USDC) is chosen because the quoted price *is* the settled value.
There is no FX drift between quote and settlement, no card-network authorization
latency, and settlement is final in seconds. The trade-off is that the buyer must
hold a wallet and the seller must handle chain mechanics — which is exactly what
the facilitator abstracts.

## 2. Roles

```
client (buying agent)
   │  1. GET /resource            (no payment)
   │◄─ 2. 402 + PAYMENT-REQUIRED
   │  3. sign PaymentPayload
   │  4. GET /resource + PAYMENT-SIGNATURE
   ▼
resource server ──5. POST /verify──► facilitator
   │  ◄──── isValid ────────────────┘
   │  6. run handler
   │  7. POST /settle ─────────────► facilitator ──► chain
   │  ◄──── SettlementResponse ─────┘
   │  8. 200 + resource + PAYMENT-RESPONSE
   ▼
client
```

- **Client** — owns a key, selects a requirement, signs.
- **Resource server** — prices the resource, enforces verify-before-work,
  settles, returns the resource.
- **Facilitator** — verifies signatures, simulates the transfer, broadcasts,
  pays gas (EVM) or acts as `feePayer` (Solana), waits for confirmation.
  Endpoints: `POST /verify`, `POST /settle`, `GET /supported`.
  The facilitator is **optional in the spec** — a server can self-facilitate with
  its own node — but almost every seller uses one.

## 3. Wire format (v2)

All protocol objects are JSON, Base64-encoded into HTTP headers. Nothing goes in
the body.

| Header | Direction | Object | Sent with |
|--------|-----------|--------|-----------|
| `PAYMENT-REQUIRED` | server → client | `PaymentRequired` | `402` |
| `PAYMENT-SIGNATURE` | client → server | `PaymentPayload` | retried request |
| `PAYMENT-RESPONSE` | server → client | `SettlementResponse` | `200` (or `402` on failure) |

### 3.1 `PaymentRequired`

```json
{
  "x402Version": 2,
  "error": "payment required",
  "accepts": [
    {
      "scheme": "exact",
      "network": "eip155:8453",
      "amount": "500000",
      "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
      "payTo": "0x3C5C...d5fA",
      "resource": "https://gpu.example/credits/1000",
      "description": "1,000 GPU credits",
      "mimeType": "application/json",
      "maxTimeoutSeconds": 120,
      "extra": { "name": "USD Coin", "version": "2" }
    }
  ]
}
```

Field notes:

- `amount` — **atomic units, string**. USDC = 6 decimals: `500000` → $0.50;
  `8000` → $0.008. Never parse this as a float.
- `network` — **CAIP-2**: `eip155:8453` Base, `eip155:84532` Base Sepolia,
  `eip155:1` Ethereum, `solana:<genesis-hash-prefix>` Solana.
- `asset` — token contract address (EVM) or mint (Solana).
- `extra` — scheme-specific; for EIP-3009 USDC it carries the EIP-712 domain
  `name`/`version` needed to build the signature.
- `accepts` is an **array** — a seller can offer several networks/assets and the
  client picks one.

### 3.2 `PaymentPayload`

```json
{
  "x402Version": 2,
  "resource": "https://gpu.example/credits/1000",
  "accepted": { "scheme": "exact", "network": "eip155:8453", "...": "..." },
  "payload": {
    "signature": "0x<65 bytes>",
    "authorization": {
      "from": "0xAgent...",
      "to": "0x3C5C...d5fA",
      "value": "500000",
      "validAfter": "0",
      "validBefore": "1733558400",
      "nonce": "0x<32 bytes>"
    }
  },
  "extensions": {}
}
```

The `exact` scheme on EVM uses **EIP-3009 `transferWithAuthorization`**: the
buyer signs an EIP-712 typed message authorizing a specific transfer; anyone can
submit it before `validBefore`. The **nonce** is single-use per `(from, nonce)`
on-chain — this is the replay guard. `Permit2` is an alternate transfer method
with a different `payload` shape.

### 3.3 `SettlementResponse`

```json
{
  "success": true,
  "transaction": "0x9f2a...be71",
  "network": "eip155:8453",
  "payer": "0xAgent..."
}
```

On failure, `success: false` with an `errorReason` (e.g. `insufficient_funds`,
`invalid_signature`, `nonce_already_used`, `expired`).

## 4. Facilitator contract

`POST /verify` and `POST /settle` share a request body:

```json
{ "x402Version": 2, "paymentPayload": {...}, "paymentRequirements": {...} }
```

`VerifyResponse`: `{ "isValid": true|false, "invalidReason": "..." }`.

Rules that matter operationally:

- **`/verify` must not write state.** It is a read-only simulation. This is what
  lets the server decide whether to do work before committing funds.
- **The default ordering is verify → work → settle.** That trades speed of
  response for guarantee of payment: if the work fails, no funds moved. A seller
  that must guarantee payment before expensive work can settle first, then work —
  but then a failed handler means a refund path is required.
- **The facilitator pays gas** in the common configuration, so micro-payments
  stay viable for the buyer.

## 5. Security properties

| Property | Mechanism | Residual risk |
|----------|-----------|---------------|
| Replay of one payment | EIP-3009 single-use nonce | Nonce consumed but response lost → ambiguity (§6) |
| Over-charge | Signed `value` is exact; server verifies amount | Client signs a requirement it did not inspect |
| Wrong payee | `payTo` is in the signed authorization | Prompt-injected `payTo` if client has no allowlist |
| Stale authorization | `validBefore` + `maxTimeoutSeconds` | Long windows widen replay surface |
| Free work | Verify before handler | Work-before-settle reorders the risk |
| Token drain | Wallet key isolation, spend caps | Key in agent memory = full compromise |

**Buyer-side invariants:** allowlist `payTo`/network/asset; cap per-tx and per-run;
reserve budget atomically; inspect the exact `accepts` entry you sign; never sign
a payload whose `to`/`value` you did not derive from that entry.

**Seller-side invariants:** verify before doing work; settle before returning a
durable resource; store `PAYMENT-SIGNATURE` + settlement tx for dispute evidence;
make `/verify` idempotent and side-effect free.

## 6. The settled-but-no-response problem

Chain state is final; HTTP is not. Sequence:

1. Client sends `PAYMENT-SIGNATURE`.
2. Server verifies, does work, settles on-chain → tx `0xabc`.
3. The `200` is lost (timeout, crash, network partition).

The client now knows payment *may* have succeeded. Because the nonce is consumed,
re-sending the same payload will be rejected at settle — but that rejection does
not prove the resource was delivered. Re-signing a **new** authorization is the
dangerous move: it is a second, valid payment.

Mitigations, in order of preference:

1. **Idempotency store on the seller**: `key → response` for a TTL; a retry with
   the same `Idempotency-Key` replays the stored `200` without re-charging.
2. **Settlement lookup**: query the facilitator or chain by `nonce`/`payer`/tx and
   return the stored result if found.
3. **Never** mint a fresh nonce to "retry" a payment whose prior outcome is
   unknown.

The idempotency key is derived from the *intent* (`agent, task, resource, amount,
asset, payTo`) — **not** from the nonce or a timestamp. See
`scripts/x402_spend_guard.py key`.

## 7. Discovery — the Bazaar extension

Without a directory, a buyer must already know which endpoints are paid. The
Bazaar extension publishes paid-resource metadata so agents can discover
endpoints, prices and schemas. It ships as an `extensions` entry rather than a
fork, which is the v2 pattern for additive features.

## 8. Version migration checklist (v1 → v2)

- [ ] Replace `X-PAYMENT` → `PAYMENT-SIGNATURE`, `X-PAYMENT-RESPONSE` →
      `PAYMENT-RESPONSE`; add `PAYMENT-REQUIRED` on the 402.
- [ ] Move terms from the 402 body into the `PAYMENT-REQUIRED` header.
- [ ] Replace bare network strings (`base-sepolia`) with CAIP-2 (`eip155:84532`).
- [ ] Reshape payload to `resource` / `accepted` / `payload` (+ `extensions`).
- [ ] Pin `x402Version: 2` on both sides; do not run mixed SDK majors.
- [ ] Re-test the exact-cap boundary and atomic-unit decoding.

## 9. Error codes and what to do

| `invalidReason` | Meaning | Action |
|-----------------|---------|--------|
| `insufficient_funds` | Wallet balance < value | Top up; do not retry blindly |
| `invalid_signature` | Signature/domain mismatch | Rebuild EIP-712 domain from `extra` |
| `nonce_already_used` | Replay or prior settle | Look up settlement; do not re-sign |
| `expired` | Past `validBefore` | Build a fresh authorization (new intent) |
| `unsupported_scheme` / `unsupported_network` | No matching `accepts` entry | Pick another entry or abort |
| `amount_mismatch` | Signed value ≠ requirement | Bug in payload construction |

## 10. Reference figures (directional)

- Base block time ≈ 2 s; USDC settlement typically confirms in one to a few
  blocks. Treat "settled" as confirmed, not merely broadcast.
- USDC has **6 decimals** on every chain in scope. Hard-code the decimals per
  asset; do not infer from the amount's string length.
- Micro-payment economics: a $0.001 payment is only viable when gas is sponsored
  by the facilitator. Self-facilitating on mainnet usually loses money below a
  few cents per call.

All figures above are directional and should be re-verified against the live
spec and the facilitator you integrate with before production.
