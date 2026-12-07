# MCP Gateway Implementation Guide

Companion reference for `mcp-gateway-and-registry-ops`. Covers implementations,
protocol details, auth flows, registry schema, quota algorithms, and audit
pipelines.

## 1. Gateway implementations

| Implementation | Aggregation | Transports | Auth | Notes |
|---|---|---|---|---|
| **Docker MCP Gateway** | merge + virtual servers | stdio, HTTP | secrets injection | Container-oriented; good local/dev parity |
| **IBM ContextForge** | merge, virtual servers, federation | stdio, HTTP, SSE | OIDC, RBAC, per-tool policy | Rich control plane, heavier footprint |
| **MetaMCP** | merge, namespaced groups | stdio, HTTP | OIDC/basic | UI-driven grouping; good for teams |
| **Kong / Envoy AI Gateway** | route-level only | HTTP | full OIDC/JWT stack | Use when MCP rides existing API infra; less MCP-aware |
| **mcp-proxy / supergateway** | 1:1 + simple merge | stdio↔HTTP bridge | pass-through | Minimal; bridge stdio servers to HTTP |
| **Custom (FastMCP/TypeScript SDK)** | any | any | any | Choose only when policy/audit requirements exceed off-the-shelf |

Selection criteria, in order: aggregation model (merge vs virtual servers), auth
depth (per-tool scopes, not just JWT validation), audit hooks (per-call events),
session handling (sticky/shared/stateless), then licence and ops burden.

## 2. Protocol details worth re-checking

- **Lifecycle:** `initialize` (client sends `protocolVersion`, `capabilities`,
  `clientInfo`) → server responds with its version/capabilities → client sends
  `notifications/initialized` → normal operation. Gateways must proxy
  `capabilities` conservatively: advertise only what the aggregate can honour
  (`tools`, `resources`, `prompts`, `logging`, `completions`).
- **Versions seen in the wild:** `2025-06-18`, `2025-03-26`, `2024-11-05`. A
  gateway should negotiate the highest version all upstreams support for a
  given virtual server and record the negotiated value in the session.
- **Streamable HTTP request/response:** `POST /mcp` with a JSON-RPC message.
  The server answers either `application/json` (single response) or
  `text/event-stream` (streamed messages + progress). Batch arrays were removed
  in `2025-06-18`; do not rely on them across a mixed fleet.
- **Session termination:** `DELETE /mcp` with the session header. Gateways
  should terminate upstream sessions when the client session ends or TTLs.
- **Progress and cancellation:** `notifications/progress` carries
  `progressToken` from the original request; `notifications/cancelled` carries
  `requestId` and an optional `reason`. Both must be routed, not dropped.
- **Error codes:** `-32700` parse, `-32600` invalid request, `-32601` method not
  found, `-32602` invalid params, `-32603` internal, `-32000..-32099`
  implementation-defined (use for quota, policy denial, upstream unavailable).
- **Tool annotations** are hints, not enforcement: `readOnlyHint`,
  `destructiveHint`, `idempotentHint`, `openWorldHint`. The gateway uses them to
  pick quotas and approval flows but must not trust them for security.

## 3. Authorization flow, end to end

```
client                     gateway (resource server)            IdP
  |  POST /mcp (no token)          |                              |
  |------------------------------->|                              |
  |  401 + WWW-Authenticate:       |                              |
  |    resource_metadata="..."     |                              |
  |<-------------------------------|                              |
  |  GET /.well-known/oauth-protected-resource                   |
  |------------------------------->|                              |
  |  {authorization_servers, scopes_supported}                   |
  |<-------------------------------|                              |
  |  GET /.well-known/oauth-authorization-server (IdP)           |
  |------------------------------------------------------------->|
  |  authorize + PKCE, resource=https://gw/mcp                   |
  |------------------------------------------------------------->|
  |  code -> token (aud = gateway)                               |
  |<-------------------------------------------------------------|
  |  POST /mcp  Authorization: Bearer <token>                    |
  |------------------------------->|  validate sig/iss/aud/exp     |
  |                                |  map scopes -> tool policy   |
  |                                |  mint upstream credential    |
  |                                |---------- tool call -------->| upstream
```

Checks the gateway must perform on every request (not just `initialize`):
signature, `iss`, `exp`/`nbf` with ≤60s skew, `aud` contains gateway URI, scope
claim (`scope` string or `scp` array), and revocation status if the IdP offers
introspection (cache introspection 30–60s, never per call).

**Client registration.** Prefer static clients with an explicit redirect-URI
allow-list; loopback redirects (`http://127.0.0.1:<random>/callback`) are
legitimate for desktop clients and must be matched by pattern, not exact string.
If you enable DCR, rate-limit by IP, expire clients unused for 30 days, and log
every registration.

## 4. Registry schema (practical subset)

```json
{
  "$schema": "https://static.modelcontextprotocol.io/schemas/2025-09-29/server.schema.json",
  "name": "io.github.acme/github-mcp",
  "description": "GitHub issues, PRs and code search for agents",
  "version": "2.4.1",
  "repository": { "url": "https://github.com/acme/github-mcp", "source": "github" },
  "packages": [
    {
      "registryType": "oci",
      "identifier": "ghcr.io/acme/github-mcp",
      "version": "2.4.1",
      "transport": { "type": "stdio" },
      "environmentVariables": [
        { "name": "GITHUB_TOKEN", "isRequired": true, "isSecret": true }
      ]
    }
  ],
  "remotes": [
    { "type": "streamable-http", "url": "https://mcp.acme.example/github" }
  ]
}
```

Rules enforced by a sane registry / CI:

1. `name` is reverse-DNS, lowercase, immutable, and owned by the publishing org.
2. `version` is SemVer; the registry rejects an existing `(name, version)` pair.
3. If `packages[].registryType == "oci"`, CI records the image digest and the
   manifest references the digest in production pins.
4. `description` ≤100 chars, no marketing adjectives.
5. Signing (sigstore/cosign) is optional now, but mirror the public servers you
   depend on with digests so upstream deletion or takeover cannot reach you.

## 5. Quota algorithms

**Token bucket (per `(subject, tool)`):**

```
capacity   = burst
refill     = calls_per_min / 60 per second
cost       = tool.cost_weight
on request: tokens = min(capacity, tokens + refill * elapsed)
            if tokens >= cost: tokens -= cost; allow
            else: reject with retry_after = ceil((cost - tokens) / refill)
```

Implementation notes:

- Store in Redis with a Lua script for atomicity, or in-process per replica with
  a shared coarse ceiling (accepting up to N× overshoot across replicas). Prefer
  Redis when the limit is contractual.
- **Concurrency semaphores** are separate and must be released in a `finally`
  path plus on `notifications/cancelled` and on client disconnect.
- **Cost weighting** is what makes quotas fair: a `query_readonly` on a 2 TB
  table and `list_schemas` are not equal. Weight by observed p95 upstream cost.
- **Daily budgets** catch the slow bleed: 55 calls/min sustained never trips a
  per-minute limit but burns a metered API in a day.
- **Retry guidance:** return `Retry-After` for the bucket, and tell clients to
  add full jitter. Never return `Retry-After: 0`.

## 6. Audit pipeline options

| Option | Retention model | Good for | Costs |
|---|---|---|---|
| Object storage (S3/GCS) + retention lock, Parquet/JSONL | WORM, cheap, slow query | Compliance, 1 year+ | Query layer needed |
| Loki / OpenSearch hot index | 7–30 days hot | Ops debugging, trace joins | Volume cost |
| SIEM (Splunk/Sentinel) | Policy-driven | Correlation with IdP and network events | Per-GB ingest |
| Warehouse (BigQuery/Snowflake) | Years | Usage analytics, quota tuning | Latency, schema work |

Emit to at least two: hot index for operations, WORM sink for audit. Include a
per-replica monotonically increasing sequence number and hourly digest hash so
gaps are detectable.

**What to capture, minimum:** timestamp, trace id, session id, subject, client
name/version, upstream, tool, args digest + byte count, outcome, error code,
duration (total and upstream), result byte count, quota remaining, scopes,
policy decision + reason.

**What never to capture:** bearer tokens, cookies, session ids in clear,
`Authorization` headers, secrets in tool arguments. If compliance demands raw
arguments, capture to a separate encrypted store with a named approver, an
access log, and ≤30-day retention.

## 7. Capacity sizing

- Gateway replicas: 2 per 250 concurrent sessions, N+1 minimum; CPU-bound on
  JSON parsing and JWT validation, so 2 vCPU / 2 GB is a reasonable unit.
- JWT validation is warm-cache cheap; JWKS fetch storms after a rotation are the
  usual latency spike — cache with a 300s TTL and refresh on unknown `kid`.
- Redis for sessions and quota: ~5 KB per session; 10k sessions ≈ 50 MB.
- Audit volume: 1 event ≈ 1 KB; 1M calls/day ≈ 1 GB/day raw. Budget the hot
  index at 14 days and roll to object storage.
