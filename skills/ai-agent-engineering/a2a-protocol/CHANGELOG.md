# Changelog

All notable changes to this skill are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-30

### Added

- Initial release: `a2a-protocol` skill under the `ai-agent-engineering` category,
  targeting A2A specification **v1.0** and `a2a-sdk>=1.2,<2`.
- **Agent Card guidance**: `/.well-known/agent-card.json`, ordered
  `supportedInterfaces` (`url`, `protocolBinding`, `protocolVersion`, `tenant`),
  capabilities, skills-as-contracts, ProtoJSON naming rules, caching/ETag,
  extended card separation, and JWS signatures.
- **Security-scheme coverage**: all five scheme objects (API key, HTTP auth,
  OAuth2 flows, OIDC, mTLS), `securityRequirements` OR-of-ANDs semantics, and
  the failure mode of referencing an undeclared scheme.
- **Python skeletons** (verified against `a2a-sdk` 1.3.1): `AgentExecutor`
  emitting `Task` first, `DefaultRequestHandler` with required `agent_card`,
  Starlette route factories, `create_client` with `StreamResponse.HasField`
  handling, and durable task store guidance.
- **Task lifecycle**: full state table with active/interrupted/terminal classes,
  immutability, `contextId` vs `taskId` semantics, `referenceTaskIds`,
  parallel follow-ups, and resumable `INPUT_REQUIRED` / `AUTH_REQUIRED`.
- **Update-delivery decision model**: synchronous, SSE, `SubscribeToTask`,
  webhook push, and polling, with a "who is waiting" rule; SSE envelope detail
  (each `data:` line is a JSON-RPC response whose `result` is the
  `StreamResponse`); push config, auth, retries, dedupe, and SSRF defenses.
- **Multi-agent fan-out**: topology table, per-agent timeout pattern that turns a
  failing vendor into a partial result, semaphore-bounded concurrency, shared
  `contextId`, merge-by-artifact-name, and cost budgeting.
- **A2A vs MCP boundary table** plus a routing section that sends tool-exposure
  work to MCP and in-process agents to plain calls.
- **Security section**: authorization scoping on every operation, existence
  disclosure, card hygiene, push surface, in-task auth, prompt-injection
  boundary, resource limits, and observability fields.
- **16 anti-patterns**, including wrapping agents as blocking function calls,
  aspirational capability flags, dropping `taskId`, in-memory stores behind a
  load balancer, global fan-out timeouts, polling as primary channel, and
  unenveloped SSE parsing.
- **Conformance checklist** (14 items) with the two bundled commands.
- **`scripts/validate_agent_card.py`**: dependency-free card validator covering
  required fields, interface ordering/bindings/versions, skills, all security
  schemes, unsatisfiable requirements, inline-secret and plaintext-endpoint
  smells; supports file or URL input, `--json`, `--strict`, `--allow-http`, and an
  18-case `--self-test`.
- **`scripts/a2a_roundtrip_test.py`**: end-to-end wire test that spins a local
  Starlette reference agent (raw JSON-RPC/ProtoJSON, no SDK dependency), then
  asserts card fetch, `SendMessage`, artifact text, terminal state, `GetTask`,
  SSE event ordering, and `-32601` on unknown methods; `--url` mode runs the same
  checks against a real agent and `--dump-card` emits the reference card. The
  self-test passes 19/19 and interoperates with a stock `a2a-sdk` 1.3.1 server.
- **`evals/evals.json`**: six cases — card migration, long-running lifecycle,
  push-vs-stream choice, five-vendor fan-out, security review, plus two routing
  negatives (MCP tool exposure, in-process agents).
- **`references/a2a-reference.md`**: deep reference on versioning, method and
  REST mappings, data model, ProtoJSON, card anatomy, lifecycle, delivery
  mechanisms, error codes (-32001…-32009), extensions, SDK 1.x layout, a full
  v0.3 → v1.x migration table with compat mode, troubleshooting matrix, and
  glossary.
- MIT `LICENSE` and this changelog.
