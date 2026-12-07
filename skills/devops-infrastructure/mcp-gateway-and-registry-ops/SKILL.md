---
name: mcp-gateway-and-registry-ops
description: >-
  Operate MCP at fleet scale — gateway aggregation of many servers, remote
  Streamable HTTP, OAuth/OIDC, registry publishing and versioning, per-tool
  quotas and audit logging.
version: 1.0.0
author: Skill Foundry
license: MIT
category: devops-infrastructure
tags: [mcp, gateway, registry, model-context-protocol, tool-management, oauth, infrastructure]
platforms: [claude-code, codex, cursor, gemini-cli, openclaw, copilot, windsurf]
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags: [mcp, gateway, registry, infrastructure]
---

# MCP Gateway and Registry Operations

Running one MCP server is a config snippet. Running fifty is a distributed system: an inventory problem, an identity problem, a capacity problem, and an audit problem. This skill covers the control plane that makes a large MCP estate operable — a gateway that aggregates servers behind one endpoint, remote transport over Streamable HTTP, OAuth/OIDC that survives an auditor, a registry that pins versions, per-tool quotas, and an audit trail that answers "which agent called what, with whose credentials, and what came back".

## 1. Overview

### The scaling failure modes

| Symptom at N servers | Root cause | Control that fixes it |
|---|---|---|
| Tool-name collisions (`search`, `get_file` in six servers) | Flat namespace in aggregation | Deterministic prefixing (`files__get_file`) |
| Every client needs every server configured | Point-to-point wiring, N×M config | Single gateway endpoint, server-side fan-out |
| Credential sprawl: one token per client per server | No central auth | Gateway-terminated OIDC, per-tool scope mapping |
| A bad server rolls back the whole fleet | Unpinned `latest` + no canary | Immutable registry versions, staged rollout |
| One agent burns the shared API quota | No per-identity accounting | Token buckets keyed on (identity, tool) |
| "Who deleted the record?" unanswerable | No call-level logging | Structured audit events with args digests |
| Slow server hangs every session | Synchronous fan-out, no timeouts | Per-upstream timeouts, circuit breaking, health checks |

**The invariant:** clients talk to *one* URL and *one* identity provider; the fleet's complexity lives behind the gateway. Every server is a leaf dependency with a pinned version, a health check, a quota, and a log line.

### When to Use This Skill

- Consolidating more than a handful of MCP servers behind a single endpoint, or removing per-developer config files.
- Exposing MCP servers remotely over Streamable HTTP, with SSO instead of shared API keys.
- Publishing servers to a registry, or fixing "same version, different behaviour" drift.
- Adding per-tool rate limits, concurrency caps, or cost budgets after an agent burned a shared quota.
- Answering audit questions about which agent called which tool with whose credentials.
- Debugging gateway symptoms: tool-name collisions, `404` on sessions, stalled progress streams, cascading timeouts.

**Not this skill:** authoring a single server (use `mcp-server-development`), or a generic REST API gateway with no MCP semantics.

### Terms used in this skill

- **Upstream** — one MCP server the gateway proxies to (local stdio process or remote HTTP).
- **Aggregate** — the merged tool/resource/prompt surface exposed to clients.
- **Namespace** — stable prefix derived from server identity, not from display name.
- **Registry** — the versioned catalogue of server manifests; the source of truth for what runs.
- **Fleet manifest** — the gateway's declarative list of upstreams, pins, quotas, and auth policy.

## 2. Gateway Architecture

### 2.1 Aggregation and namespacing

A gateway exposes one `initialize` / `tools/list` surface. Two aggregation styles:

| Style | Behaviour | Use when |
|---|---|---|
| **Merge (flat)** | All tools in one list, names prefixed | Default; single agent, many servers |
| **Virtual servers** | One gateway, several named surfaces (`/mcp/finance`) | Per-team or per-tenant isolation, different auth |
| **Filtered view** | Subset of tools per client profile | Read-only agents, small context budgets |
| **Passthrough** | 1:1 proxy, no merge | Remote server that must keep its own identity |

Rules that prevent years of pain:

1. **Prefix with a stable slug**, lowercase `[a-z0-9_]+`, max 64 chars total: `github__create_pull_request`. Derive from the registry name, never the human label ("My GitHub Tools" will be renamed).
2. **Never rewrite a tool name between versions.** A renamed tool is a `MAJOR` change for consumers even if the function is identical; ship an alias for one minor cycle.
3. **Reject collisions at load time**, not first call. `scripts/mcp-gateway-audit.py` does this for a manifest.
4. **Cap the aggregate surface.** Above ~120 tools, model tool-selection accuracy degrades and prompt cost climbs. Split into virtual servers or filtered views.
5. **Preserve annotations and schemas verbatim** (`inputSchema`, `outputSchema`, `readOnlyHint`, `destructiveHint`). Gateways that "normalise" schemas break client-side argument validation.

### 2.2 Routing

Routing decisions are made on: tool name → owning upstream; identity → policy; and optionally on argument content (tenant hint, resource URI). Keep routing **static and declarative** — a manifest — so a routing change is a reviewed diff, not a code deploy.

```yaml
# fleet.yaml (excerpt) — declarative gateway config
gateway:
  listen: 0.0.0.0:8765
  path: /mcp
  max_sessions: 500
  default_upstream_timeout_ms: 15000
  max_aggregate_tools: 120

upstreams:
  - name: github
    namespace: github
    transport: http
    url: https://mcp.internal/github
    version: "2.4.1"            # pinned; must match registry
    health: { path: /healthz, interval_s: 15, unhealthy_after: 3 }
    timeout_ms: 20000
    required_scopes: [github.read, github.write]
    quotas: { calls_per_min: 300, burst: 60, concurrency: 20 }

  - name: postgres
    namespace: db
    transport: stdio
    command: ["/opt/mcp/postgres-server", "--dsn", "${DB_DSN}"]
    env_allow: [DB_DSN, PGPORT]
    tools_allow: [query_readonly, list_schemas]   # deny-by-default
    quotas: { calls_per_min: 60, burst: 10, concurrency: 4, cost_weight: 5 }
```

### 2.3 Load balancing and resilience

- **Horizontal gateway replicas** are safe only if sessions are stateless or pinned. Streamable HTTP sessions are addressed by `Mcp-Session-Id`; either (a) use sticky routing on that header, or (b) keep session state in Redis keyed by session id. Do not round-robin a stateful session across replicas — you will get intermittent `400` on every other call.
- **Upstream pools:** for remote upstreams with replicas, balance with least-outstanding-requests, not round-robin; MCP calls have wildly different durations (a `query` vs `tools/list`).
- **Circuit breaking:** open after 5 consecutive transport errors or 3 timeouts in 30s; half-open with one probe. Return a tool-level error (`isError: true`, code `-32603` internally) rather than hanging the session.
- **Timeouts:** per-upstream, per-tool override allowed, hard ceiling below the client's own timeout. A 60s tool under a 30s client timeout is a guaranteed failure.
- **Health checks must not be `tools/list`.** It is cheap but does not prove the database connection works. Use the server's `/healthz` or a designated read-only probe tool with a 2s budget.
- **Backpressure:** bound the gateway's in-flight count. When saturated, return `429` with `Retry-After` (Section 6), never queue without a limit.

## 3. Remote MCP Servers and Streamable HTTP

### 3.1 Transport facts that matter operationally

Streamable HTTP replaced HTTP+SSE (2024-11-05) as the remote transport. One endpoint, `POST` for client→server messages (JSON-RPC batch or single), optional `GET` for a server→client SSE stream, `DELETE` to terminate a session, `OPTIONS` for CORS preflight.

- **`Accept` header:** clients must send `Accept: application/json, text/event-stream`; the server may answer either. A gateway that only returns JSON breaks servers that stream progress.
- **Session:** server may return `Mcp-Session-Id` on `initialize`. Clients must echo it on every subsequent request. Missing/expired → `404`; the client must re-`initialize`. Treat session ids as secrets: unguessable, short TTL (default 30–60 min idle), bound to the authenticated principal.
- **Resumability:** SSE events carry `id`; on reconnect the client sends `Last-Event-ID` and the server replays from that point. Keep a per-session replay buffer (bounded, e.g. 1000 events / 5 min) or declare resumability unsupported and let clients re-run the call. Half-implemented resumability is worse than none.
- **Protocol version header:** `MCP-Protocol-Version` on every request after `initialize`; reject unknown versions with a clear error instead of guessing.
- **Stateless mode:** servers that expose only pure functions can run without sessions (`Mcp-Session-Id` omitted). This is the only mode that scales trivially behind a plain L7 load balancer.

### 3.2 Edge configuration

| Concern | Setting |
|---|---|
| Idle timeout | ≥ 300s (SSE streams look idle between events) |
| Request buffering | Off for the streaming path; buffering deadlocks progress notifications |
| Body size | 1–4 MB; tool arguments are small, but file-upload tools need a documented cap |
| Keep-alive | 30–60s to upstreams, shorter than the idle timeout |
| CORS | Explicit origin list, `Mcp-Session-Id` and `Last-Event-ID` in `Access-Control-Expose-Headers` |
| TLS | Terminate at the edge; internal hops mTLS for remote upstreams |

```nginx
location /mcp {
    proxy_pass http://mcp_gateway;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_buffering off;
    proxy_read_timeout 300s;
    client_max_body_size 4m;
    proxy_set_header Mcp-Session-Id $http_mcp_session_id;
}
```

## 4. OAuth/OIDC Auth Integration

The MCP authorization model is *resource-server* OAuth: the MCP server (gateway) is a resource server, not the authorization server. Get the four moving parts right and the rest follows.

1. **Protected Resource Metadata (RFC 9728).** Serve `/.well-known/oauth-protected-resource` listing the authorization server(s) and supported scopes. On an unauthenticated call, return `401` with `WWW-Authenticate: Bearer resource_metadata="https://gw/.well-known/oauth-protected-resource"`. Clients discover auth instead of being hand-configured.
2. **Authorization Server Metadata (RFC 8414).** The IdP publishes `/.well-known/oauth-authorization-server` (or OIDC discovery). Use an IdP that supports it — Okta, Entra ID, Keycloak, Auth0, Authentik all do.
3. **Resource indicators (RFC 8707).** Clients request a token *for this gateway* (`resource=https://gw.example/mcp`). The gateway validates `aud` contains its canonical URI. Without audience binding, a token minted for another service is replayable at your tool surface.
4. **Dynamic Client Registration (RFC 7591)** when clients cannot be pre-registered. Prefer static clients with a fixed redirect URI list; DCR invites registration abuse, so rate-limit and expire unused clients.

**Scope granularity.** Map scopes to *capability classes*, not to tools one-by-one: `tools:read`, `tools:write`, `tools:admin`, plus per-domain scopes (`github:repo`, `db:read`). Enforce at the gateway per upstream (`required_scopes`) and per tool where annotations mark `destructiveHint`. Effective permission = token scope ∩ gateway policy ∩ upstream allow-list.

**Token validation checklist** (any failure = `401`, never a silent downgrade):

- Signature via JWKS, cached with `kid` rotation handling.
- `iss` exact match, `exp`/`nbf` with ≤60s clock skew, `aud` contains the gateway URI.
- Scope claim parsed for both `scope` (string) and `scp` (array).
- No token passthrough: the gateway must **not** forward the client's token to upstreams. Use a distinct upstream credential (client credentials or a per-upstream service identity) so audience and least privilege stay correct. This is the single most common security defect in MCP deployments.

## 5. Registry Publishing and Versioning

A registry answers three questions: what exists, which exact version runs, and who published it.

### 5.1 Manifest essentials (`server.json`)

- `name`: reverse-DNS namespace plus server, e.g. `io.github.acme/github-mcp`. **Immutable.** Renames are new entries, not edits.
- `version`: strict SemVer, immutable per publish. Republishing a version is forbidden; the registry rejects it.
- `packages` / `remotes`: how to run it — `registryType` (npm, pypi, oci, nuget), identifier, version, transport, and an integrity field (`sha256` or image digest). Pin digests, not tags.
- `repository`: source URL; `description`: one line, ≤100 chars.

Rules:

1. **Git tag drives the version.** CI reads the tag, writes `server.json`, verifies tag == manifest version, publishes, and refuses dirty trees.
2. **Immutable versions + mutable `latest` pointer** only. Clients in production pin exact versions; `latest` exists for humans and for evaluation environments.
3. **Never pin by digest-less tag** (`:latest`, `main`) in a fleet manifest. A fleet rollback must be a one-line version change that is byte-identical to what ran before.
4. **Publish, then promote.** Registry publish ≠ fleet deploy. Promotion goes through the manifest, reviewed, then canaried.
5. **Private registry for internal servers**: same schema, same immutability, own signing key; mirror public servers you depend on so an upstream deletion cannot break your fleet.

```bash
# Publish flow (CI)
python3 scripts/verify_manifest.py server.json --expect-version "$GIT_TAG"
mcp-publisher publish --registry https://registry.modelcontextprotocol.io
# then, separately, promote in the private registry
```

## 6. Per-Tool Quotas and Rate Limiting

Quota the thing that costs money and the thing that breaks: **calls**, **concurrency**, and **result weight**. One bucket per `(identity, tool)` with a coarser per-identity ceiling above it.

| Dimension | Default | Rationale |
|---|---|---|
| Calls/min per tool per identity | 60 (read) / 20 (write) | Stops loops; write tools are rarer and riskier |
| Burst | 10–20% of per-minute | Absorbs legitimate spikes without raising steady rate |
| Concurrency per tool per identity | 4 | Prevents one agent monopolising a DB pool |
| Concurrency per upstream | Pool size − 2 | Leaves headroom for health probes and admin |
| Cost weight | 1 (read), 5 (write), 20 (bulk export) | Token bucket decrements by weight, not by call |
| Daily budget | configurable per identity | Catches slow bleed that never trips a per-minute limit |

Implementation notes:

- **Token bucket, not fixed window.** Fixed windows allow 2× burst at the boundary.
- **Key on the authenticated subject**, never on a client-supplied header (`X-Agent-Id`) alone; join it to the token's `sub` so a caller cannot rotate identity to evade limits.
- **Return MCP-shaped errors:** `429` with `Retry-After` seconds and a JSON-RPC error body (`code: -32000`, `data: {retry_after_s, scope, limit}`). Clients that only parse JSON-RPC must still understand it. Do not return a bare 429 HTML page.
- **Fair share:** when an upstream is saturated, queue by identity round-robin rather than FIFO, or one noisy agent starves everyone.
- **Reject early:** check quotas before dispatch so a rejected call costs no upstream work.
- **Cancellation:** honour `notifications/cancelled` and release the concurrency slot immediately; leaked slots are the usual cause of "the gateway says it is full but nothing is running".

## 7. Audit Logging and Observability

Audit logs answer compliance questions; observability answers operations questions. Emit one event per tool call containing both.

```json
{
  "ts": "2026-12-07T10:14:03.221Z",
  "event": "mcp.tool.call",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "session_id": "s_8f21",
  "subject": "user:alice@corp | agent:planner-v3",
  "client": {"name": "claude-code", "version": "0.9.2"},
  "server": "github", "tool": "github__create_pull_request",
  "args_sha256": "9f2c…", "args_bytes": 412,
  "outcome": "ok", "is_error": false,
  "duration_ms": 1843, "upstream_ms": 1790,
  "result_bytes": 2048, "quota_remaining": 41,
  "scopes": ["github:repo"], "policy_decision": "allow"
}
```

- **Log the args digest and size, not raw args**, unless a flagged tool requires full capture for compliance. If you must capture content, encrypt, restrict to a compliance role, and set retention ≤30 days.
- **Never log tokens, cookies, or `Mcp-Session-Id` values.**
- **Deny events are audit events.** `policy_decision: deny` with reason (`insufficient_scope`, `quota`, `tool_not_allowed`) is exactly what auditors ask for.
- **Metrics:** `mcp_tool_calls_total{server,tool,outcome}`, `mcp_tool_duration_seconds` histogram, `mcp_upstream_up{server}`, `mcp_quota_rejections_total{subject,scope}`, `mcp_session_active`. Alert on upstream down >2 intervals, error-rate delta, and quota rejections concentrated on one identity (a loop).
- **Traces:** one span per tool call, parented to the agent's span, with `mcp.server.name`, `mcp.tool.name`, `mcp.transport` attributes; propagate W3C `traceparent` to remote upstreams so the audit trail joins end-to-end.
- **Tamper evidence:** append-only sink (object storage with retention lock, or a write-once log stream), sequence numbers per gateway replica, and daily digest hashes for reconciliation.

## 8. Anti-Patterns and Pitfalls

| # | Anti-pattern | Why it hurts | Do instead |
|---|---|---|---|
| 1 | Flat tool names with no prefix | Collisions; agent calls the wrong server | Stable `server__tool` prefixes, collision check at load |
| 2 | Pinning `latest` in production manifests | Unreviewed code changes; unrollbackable incidents | Immutable SemVer + digest, promotion is a diff |
| 3 | Forwarding the client's bearer token upstream | Audience confusion, over-privileged upstreams, audit ambiguity | Separate upstream credential per server |
| 4 | Validating JWT signature but not `aud` | Tokens from any resource are replayable | Enforce resource indicator + `aud` check |
| 5 | Rate limiting by IP | All agents behind one egress share a bucket | Key on authenticated subject + tool |
| 6 | Fixed-window counters | 2× burst at window edges | Token bucket with burst |
| 7 | Health check = `tools/list` | Reports healthy while the DB is down | Probe endpoint or designated read-only tool |
| 8 | Round-robin over stateful sessions | Intermittent 400s, lost progress | Sticky by `Mcp-Session-Id` or shared session store |
| 9 | Buffering SSE at the proxy | Progress notifications and streaming stall | `proxy_buffering off`, long read timeout |
| 10 | One gateway exposing 200+ tools | Tool-selection accuracy collapses, prompt bloat | Virtual servers, filtered views, ≤120 tools |
| 11 | Raw tool arguments in logs | PII/secret leakage into SIEM | Digest + size; opt-in encrypted capture |
| 12 | Registries that allow version overwrite | "Same version, different behaviour" — untraceable | Immutable versions; new patch release instead |
| 13 | No concurrency cap per upstream | Pool exhaustion, cascading timeouts | Semaphores per tool and per upstream |
| 14 | Silent scope downgrade on missing scope | Caller believes it has access; tool fails late | Hard `403` with required scope in the error |
| 15 | Quotas enforced only in the client SDK | Any other client bypasses them | Enforce at the gateway, the choke point |
| 16 | No `Retry-After` on 429 | Clients hammer; retry storms | Explicit seconds + jitter guidance |

### Pitfalls specific to rollout

- Deploying a gateway in front of an existing fleet without replaying `tools/list` diffs will silently drop tools (upstream `tools_allow` typo). Diff the aggregate surface before and after every rollout.
- Client capability negotiation differs: some clients never send `notifications/initialized`, some omit `MCP-Protocol-Version`. Log the negotiated version rather than assuming.
- Session TTL shorter than the client's idle keep-alive causes mid-task `404`; align TTL with the longest observed think-time.

## 9. Worked Example: A 50-Server Fleet

**Starting state:** 50 MCP servers (28 local stdio, 22 remote HTTP), 6 client types, 4 teams, per-developer config files, production API keys in `~/.config` files. Incidents: a renamed tool broke two agents; one agent exhausted a Jira quota in 20 minutes; an auditor asked who deleted a DNS record and nobody could answer.

**Step 1 — Inventory (week 1).** Export every client config, dedupe by registry name, record owner, version, transport, credential type, and call volume for 14 days. Result: 50 unique servers, 11 abandoned, 9 duplicated forks of the same internal server, 3 running unreleased code.

**Step 2 — Consolidate and register (week 2).** Retire 11, merge 9 forks into 1, publish 33 internal servers to a private registry with immutable versions, mirror 6 public servers. Every entry carries an owner and a digest. Fleet manifest generated from the registry, not hand-written.

**Step 3 — Gateway topology (week 3).** Three gateway replicas behind an L7 LB, sticky on `Mcp-Session-Id`, shared Redis session store as a fallback. Surfaces split into four virtual servers by team: `platform` (34 tools), `data` (22), `finance` (12), `support` (18) — each under the 120-tool cap, each with its own scope set.

**Step 4 — Auth (week 4).** Keycloak as IdP; gateway serves RFC 9728 metadata; tokens are audience-bound to `https://mcp.corp.example/platform`. Scopes: `tools:read`, `tools:write`, `db:read`, `finance:approve`. Upstream credentials move to client-credentials service accounts held by the gateway; no user token leaves the gateway. Per-tool policy: `destructiveHint` tools additionally require `tools:write` and land in the approval queue.

**Step 5 — Quotas.** Defaults from Section 6; overrides for `jira__create_issue` (10/min), `db__query_readonly` (concurrency 8, cost weight 3), bulk export (cost weight 20, daily cap 50). Rejections return `429` + `Retry-After` + JSON-RPC error data. The Jira loop that caused the original incident now trips in 6 calls.

**Step 6 — Audit and alerts.** One JSON event per call to an append-only bucket (retention lock, 400 days), 30-day hot index. Nine panels: call rate by tool, error rate by upstream, p95 duration, quota rejections by subject, active sessions, upstream availability, policy denials, top-N slowest tools, registry drift (running version ≠ manifest). Alerts: upstream down 3 intervals (page), error-rate 2× 7-day baseline (ticket), one subject >50% of rejections (page — loop suspected).

**Step 7 — Rollout.** Canary: one replica with the new manifest, 5% of sessions, 24h, compare error rate and p95 per tool. Promote by flipping the manifest reference fleet-wide; rollback is one line. Measured outcome after 90 days: 50 → 39 active servers, 6 → 1 client endpoint, 0 credential files on developer laptops, mean time to answer an audit question 2 days → 8 minutes, one quota incident (caught by alert, capped automatically).

**Operating rhythm:** weekly registry drift report; monthly quota review against actual usage; quarterly scope recertification with owners; per-incident action to add the missing health check, quota, or alert — never a manual exception.

## Verification

Before declaring a fleet operational, check every item with a real command or query:

- [ ] `tools/list` on each virtual server returns the expected count; diff against the previous manifest's aggregate list.
- [ ] No duplicate tool names: `scripts/mcp-gateway-audit.py fleet.yaml` exits 0.
- [ ] Every upstream carries an exact version that exists in the registry (no `latest`, no tags).
- [ ] Unauthenticated call → `401` with `resource_metadata`; wrong-audience token → `401`; missing scope → `403` with the required scope named.
- [ ] Kill one upstream: tool calls fail fast with `isError` within the timeout, other surfaces unaffected, alert fires.
- [ ] Quota test: exceed the per-minute limit, confirm `429` + `Retry-After` and that no upstream work occurred.
- [ ] Audit query: given a `trace_id`, retrieve subject, tool, outcome, duration, and policy decision.
- [ ] Rollback rehearsal: repin one server to the previous version, confirm only that server's tools change.

## Related Skills

- `mcp-server-development` — building the servers this skill operates; SDK v2, HTTP transport, auth hooks.
- `hermes-plugin-development` — packaging a gateway or server as a Hermes plugin with an isolated worker.
- `observability-engineering` — the host/service telemetry layer: Prometheus, Grafana, SLOs, alert routing.
- `llm-observability` — agent-side traces and evaluation; MCP spans nest under them.
- `kubernetes-operations` — deploying gateway replicas, HPAs, network policies, secret management.
- `security-auditing` — threat modelling the tool surface, credential handling, and access review.
- `sre-runbooks` — turning gateway alerts into repeatable incident procedures.
