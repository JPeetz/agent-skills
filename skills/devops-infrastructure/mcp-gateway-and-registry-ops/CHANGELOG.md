# Changelog

All notable changes to the mcp-gateway-and-registry-ops skill.

## v1.0.0 — 2026-12-07

### Initial Release

Operating a large MCP estate: aggregation, remote transport, authorization,
registry versioning, quotas, and audit.

### What's Included

**Core Capabilities**

- Fleet failure-mode table mapping each scaling symptom to the control that
  fixes it, with the single-endpoint/single-IdP invariant
- Gateway architecture: four aggregation styles (merge, virtual servers,
  filtered view, passthrough), stable tool namespacing rules, load-time
  collision rejection, aggregate surface cap
- Declarative fleet manifest (YAML) covering pins, health checks, scopes,
  quotas, and tool allow-lists
- Resilience: sticky sessions vs shared session store, least-outstanding
  balancing, circuit breaking, per-upstream timeouts, real health checks,
  bounded backpressure
- Remote MCP over Streamable HTTP: Accept negotiation, `Mcp-Session-Id`
  lifecycle, `Last-Event-ID` resumability, protocol-version header, stateless
  mode, edge/proxy settings including an nginx example
- OAuth/OIDC as a resource server: RFC 9728 metadata, RFC 8414 discovery,
  RFC 8707 audience binding, DCR caveats, scope mapping, token-validation
  checklist, and the no-token-passthrough rule
- Registry publishing: `server.json` essentials, reverse-DNS immutability,
  Git-tag-driven SemVer, promote-after-publish flow, private registry mirroring
- Per-tool quotas: token buckets keyed on subject and tool, cost weights,
  concurrency semaphores, MCP-shaped 429 responses, fair queueing, cancellation
- Audit and observability: per-call JSON event schema, args-digest logging,
  deny-event auditing, metric and alert set, trace propagation, tamper evidence
- 16-row anti-pattern table plus rollout-specific pitfalls
- Worked example: consolidating and operating a 50-server fleet across six
  weeks with measured outcomes and a recurring operating rhythm

**References**

- `references/mcp-gateway-guide.md` — implementation survey, protocol details,
  auth flows, registry schema, quota algorithms, audit pipeline options, sizing
- `references/fleet-manifest.example.yaml` — a valid three-upstream manifest
  (HTTP, stdio, quota overrides) that passes the audit script

**Scripts**

- `scripts/mcp-gateway-audit.py` — validate a fleet manifest: tool-name
  collisions, unpinned versions, missing scopes/quotas, unknown transports,
  aggregate tool cap; `--json` for CI
- `scripts/verify_manifest.py` — pre-publish gate for `server.json`: reverse-DNS
  name, SemVer matching the Git tag, digest-pinned OCI packages, https remotes

**Evals**

- 6 cases: 4 trigger cases (50-server consolidation, remote OAuth rollout,
  registry versioning incident, agent burning a shared quota) and 2 near-miss
  negatives (writing a single MCP server, generic REST API gateway)

### Licence

MIT.
