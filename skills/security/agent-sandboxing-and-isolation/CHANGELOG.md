# Changelog

## [1.0.0] — 2026-12-07

- Initial release
- Isolation boundary design: container vs gVisor vs microVM vs WASM comparison
  with start times, density, escape surface, and selection rules; 12-point
  boundary checklist; failure modes (kernel exploit, mount escape, device
  exposure, cross-tenant side channels, snapshot poisoning)
- Per-task ephemerality: lifecycle, residue table for reused containers,
  session-sandbox constraints, and boot-time freshness assertions
- Egress allowlisting: four enforcement layers, policy schema with deny of
  link-local/RFC1918/metadata, DNS pinning, redirect handling, install-phase vs
  run-phase separation, bypass catalogue, audit event shape
- Credential brokering: broker-performs-action and short-lived-token patterns,
  grant/scope model, revocation on teardown, escalation bans, preference ordering
- Filesystem snapshots and teardown: input mounts, artifact allowlists, symlink
  stripping, clean-boot-only warm pools, ordered teardown checklist, orphan sweep
- 15-row anti-pattern table
- Worked example: sandboxing a code-generation agent with a complete policy file
  and per-control CI verification
- `scripts/validate_sandbox_policy.py` — stdlib policy linter (bundled YAML-subset
  parser, PyYAML used when available) checking boundary, limits, egress, credentials,
  artifacts, and teardown
- `scripts/probe_sandbox.py` — runtime isolation probe for host filesystem access,
  metadata reachability, default-deny egress, credential leakage in env/files,
  PID 1 ownership, process visibility, and optional PID-cap check
- `references/sandbox-architecture.md` — boundary matrix, reference topology,
  hardened container/gVisor/Firecracker/Kubernetes configs, proxy design, broker
  protocol, teardown state machine, threat→control matrix, sizing, acceptance tests
