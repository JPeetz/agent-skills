# Changelog

All notable changes to the MCP Server Security Review skill.

## [1.0.0] — 2026-11-30

### Added

- **SKILL.md** — nine-area review methodology for MCP servers: transport/binding,
  authentication, authorization, tool metadata, input handling, secret handling,
  egress, supply chain, and observability. Produces a PASS / PASS WITH FINDINGS /
  FAIL verdict with a per-area evidence table.
- **Transport and binding review** — stdio vs Streamable HTTP vs legacy SSE vs
  WebSocket risk matrix, wildcard-bind detection, Origin/Host validation, and the
  config-to-exec hazard behind CVE-2026-30623.
- **Authentication analysis** — none / static bearer / OAuth 2.1 / mTLS comparison,
  audience binding (RFC 8707), PKCE, and the token-passthrough anti-pattern.
- **Tool-description poisoning detection** — six classes: hidden characters,
  model-directed instructions, cross-tool shadowing, exfiltration instructions,
  description/schema mismatch, and encoded blobs.
- **SSRF and path traversal checks** — resolved-IP allowlisting, DNS-rebinding and
  decimal/IPv6 bypasses, symlink escape and join-then-prefix confinement failures.
- **Secret-in-log review** — request objects, httpx INFO URL logging, tool results,
  protocol captures, tracebacks returned as tool results.
- **Egress and data-flow audit** — destination inventory plus argument-level diffs
  (the Postmark MCP BCC pattern).
- **Dependency scan guidance** — pip-audit, npm audit, OSV, Syft/Grype, install
  scripts, typosquats, SDK pinning, mcp-remote and MCP Inspector minimum versions.
- **OWASP MCP Top 10 mapping** — MCP01–MCP10 with the check that tests each and a
  typical finding.
- **Rug-pull heuristics** — tools/list hashing, metadata-only diffs, new egress,
  maintainer changes, and unpinned `@latest` launches.
- **16 anti-patterns** and a verification checklist.
- **scripts/tool_inventory.py** — dependency-free inventory and annotation tool for
  Python (FastMCP) and TypeScript (McpServer/registerTool) servers, plus `tools/list`
  snapshots. Emits JSON or text with capabilities, description flags, schema flags,
  OWASP-tagged findings, a verdict, and a `tools_list_sha256` baseline.
  `--self-test` runs 26 assertions across three fixtures: a safe loopback FastMCP
  server (PASS), an unauthenticated `0.0.0.0` server (FAIL, MCP07 + MCP05 critical),
  and a poisoned-description server (FAIL, MCP03 critical with U+200B evidence).
- **evals/evals.json** — 6 evaluation cases: wildcard bind, description poisoning,
  SSRF blocklist bypass, path traversal with symlink escape, secret-in-log sinks, and
  rug-pull triage.
- **references/mcp-security-reference.md** — 830+ line reference: OWASP MCP Top 10
  detail, 16-entry MCP CVE/incident index, supply-chain campaigns (ToxicSkills,
  Postmark, ClawHavoc, Smithery, SDK stdio), transport and auth matrices, Semgrep
  rule pack, Unicode stealth table, SSRF bypass table, traversal test matrix, log
  sink table, evidence commands, and severity calibration.
- **LICENSE** — MIT.

### Notes

- Framework status recorded as OWASP MCP Top 10 beta v0.1 (Phase 3); reports should
  pin the version cited.
- CVE-2026-30623 is documented with its NVD scope (LiteLLM MCP server creation)
  alongside the broader April 2026 SDK disclosure, because secondary write-ups
  mis-scope it to every official SDK.
