---
name: agent-sandboxing-and-isolation
description: >-
  Use this skill when designing code-execution sandboxes for agents — microVM/VM
  isolation boundaries, per-task ephemerality, egress allowlists, credential
  brokering, filesystem snapshots and teardown.
version: 1.0.0
author: Skill Foundry
license: MIT
category: security
tags: [sandbox, isolation, microvm, container-security, code-execution, agent-security, supply-chain]
platforms: [claude-code, codex, cursor, gemini-cli, openclaw, copilot, windsurf]
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags: [sandbox, isolation, agent-security]
---

# Agent Sandboxing and Isolation

An agent that runs code is a confused deputy with a shell. The model decides what to execute based
on text it may not control, and the kernel executes it with whatever authority the process
inherited. Prompt-level instructions do not constrain that. **Only the isolation boundary constrains
it**, and only if the boundary assumes the code inside is hostile.

Three questions decide every design:

1. **What can the code reach?** — kernel surface, host filesystem, network, cloud
   metadata, other tenants. This is the *isolation boundary*.
2. **How long does it live?** — one task, one call, one conversation, forever. This
   is *ephemerality*, and it decides whether a compromise is an incident or a
   permanent foothold.
3. **What authority does it carry?** — credentials, tokens, mounted secrets, ambient
   instance roles. This is *credential brokering*, and it decides the blast radius
   when the boundary leaks.

> **Design rule:** assume the code is attacker-authored. Every control below is
> justified by that assumption, and none of them is "the model will be careful."

## When to use this skill

Use when:
- Building or reviewing a service that executes model-generated code (Python, shell,
  Node, SQL, notebooks, IaC) on behalf of users or other agents
- An agent has `shell.execute`, a code-interpreter tool, a package installer, or a
  "run this to check" loop
- Choosing between containers, gVisor, Firecracker/microVMs, or WASM for a code tool
- Wiring credentials into a sandbox and asking "how much can this token do?"
- Designing teardown, artifact return, and snapshot/resume for a code-execution task
- Responding to an incident where generated code reached the host, the network, or a
  cloud metadata endpoint

Do **not** use when:
- The threat is instructions arriving in content the agent reads → `prompt-injection-defense`
- You need to attack your own agent to find weaknesses → `agent-red-teaming`
- You are vetting a third-party skill or package before install → `agentic-security-scanner`,
  `supply-chain-security-scanner`
- You are modeling the system's trust boundaries at design time → `threat-modeling`

## 1. Overview

A code-execution sandbox is a **capability fence** around untrusted code. It is not a VM you happen
to have and not a `docker run` with a friendly name. It is a set of guarantees you can state in one
sentence each and test in CI:

| Guarantee | How you prove it |
|---|---|
| Host filesystem unreachable outside the workdir | `open("/etc/shadow")` fails; mount table shows no host paths |
| No egress except allowlisted destinations | `curl https://example.com` times out; non-allowlisted DNS fails |
| Cloud metadata unreachable | `curl 169.254.169.254` refused, including IMDSv2 PUT |
| No credential usable outside the task | Token exchange scoped to task ID; replay after teardown fails |
| State does not survive the task | Second task cannot see first task's files, processes, or env |
| Resource exhaustion is bounded | Fork bomb / memory balloon / disk fill killed, host unaffected |

If you cannot fill that table for your current setup, you have a code runner, not a sandbox.
The trust stack explains why: host kernel → runtime (container / gVisor / microVM / WASM) →
guest init → task process (model-authored, assume hostile) → tools and network client. Each
layer down is a chance to lose. A container with a kernel CVE is a host compromise; a microVM
with the same CVE is a guest compromise. That difference is the whole product.

## 2. Isolation Boundary Design

### 2.1 The four realistic options

| Boundary | Kernel shared? | Cold start | Density | Escape = | Use when |
|---|---|---|---|---|---|
| **Plain container** (runc) | Yes, host kernel | 50–300 ms | Very high | Host root | Trusted code, single tenant, defense in depth only |
| **Userspace kernel** (gVisor) | No, syscall intercept | 200–800 ms | High | gVisor sandbox | Multi-tenant code when VMs are unaffordable |
| **microVM** (Firecracker, Kata) | No, hardware virt | 125 ms–1 s | Medium | Guest VM only | Default for untrusted, multi-tenant, model-authored code |
| **WASM** (Wasmtime) | No, capability sandbox | 1–20 ms | Very high | Nothing outside imports | Pure compute, language-restricted, low latency |

**Default for agent code execution: microVM.** Firecracker-class isolation gives a hardware
boundary, a tiny device model, and a per-task boot you can afford (~150 ms cold, ~20 ms from
snapshot). Containers are acceptable only for non-attacker-controlled code or under a userspace
kernel.

### 2.2 What "isolated" must include

A boundary that only isolates the filesystem is not a boundary. Enumerate:

- **Kernel surface** — separate kernel (microVM) or a userspace kernel (gVisor).
  Seccomp alone is a mitigation: allowlists are wide and bugs are common.
- **Devices** — no `/dev/kvm`, no PCI passthrough, virtio only, no USB, no GPU unless granted.
- **Host mounts** — one writable workdir mounted `nosuid,nodev`, nothing else. No
  `docker.sock`, ever. No host `/proc`.
- **Namespaces** — new PID, mount, network, IPC, UTS, user namespaces; no host IPC.
- **Resource limits** — vCPU, memory, disk quota, PID cap, wall clock. Enforced by
  the hypervisor or cgroup, not by the guest.

### 2.3 The 12-point boundary checklist

1. Fresh guest per task (or per session with an explicit threat-model justification).
2. Root filesystem read-only except the workdir and a size-capped `/tmp` tmpfs.
3. No host bind mounts other than the workdir; verified by mount inspection.
4. Private network namespace; egress only through a proxy you control (§4).
5. Metadata blocked at the network layer *and* the hypervisor (169.254.169.254, fd00:ec2::254).
6. No ambient cloud instance role; if unavoidable, IMDSv2-only with hop limit 1.
7. Seccomp default-deny profile with an explicit allowlist, updated per runtime version.
8. Capabilities dropped (`--cap-drop ALL`); add back only `NET_BIND_SERVICE` if needed.
9. `no_new_privs` set; no setuid binaries in the image.
10. PID 1 is a supervisor that reaps and enforces the timeout — not the user's shell.
11. Wall-clock and idle timeouts, plus a kill path that survives a wedged process.
12. Audit log: task ID, image digest, command hash, egress attempts, and exit.

### 2.4 Failure modes to design against

- **Kernel exploit** → microVM contains it; container does not. This is the reason for the default.
- **Mount escape** → deny all mounts at the runtime config, then assert the mount table at boot.
- **Device exposure** → block `/dev/kvm` so nested virtualization is not an escape hatch.
- **Cross-tenant side channel** → separate VMs, not namespaces; disable SMT when cache timing is
  in scope.
- **Snapshot poisoning** → snapshots are code. Sign them, pin digests, never restore one written
  by a task with write access to its own rootfs.

## 3. Per-Task Ephemerality

Ephemerality converts "compromise" into "compromise that ended."

> **One task, one sandbox. The sandbox is destroyed after the task, and nothing the
> task wrote is trusted on the way out.**

### 3.1 The lifecycle

`allocate → boot → inject inputs → run → collect artifacts → destroy` — with no reuse
across tasks.

- **Allocate** from a pool of pre-booted microVMs keyed by image digest; a warm VM must never have
  run a previous task.
- **Boot** with a deterministic image digest; record it with the task.
- **Inject** inputs as read-only mounts or a one-time vsock channel — not env vars
  (env leaks in crash dumps, `/proc/self/environ`, and child processes).
- **Run** under a supervisor that owns the timeout and the kill switch.
- **Collect** only declared artifacts: allowlisted globs, size-capped, copied by the host.
- **Destroy** the VM, its disk, its network namespace, and any credential minted for it.

### 3.2 What "fresh" means, precisely

Reusing a container between tasks fails on all of these:

| Residue | Why it matters |
|---|---|
| Files in `/tmp`, caches, shell history, env leftovers | Second task reads first task's data and credentials |
| Installed packages | A task pre-installs a backdoored dependency for the next task |
| Background processes, cron, units | Persistence that outlives the "session" |
| Modified binaries in PATH | Next task executes a trojaned `python3` |
| Network state, iptables rules | Egress policy silently loosened by task 1 |
| Kernel modules / sysctls | Global host state if the kernel is shared |

A container that is *restarted* is not fresh; one *recreated from the image digest* is. If your
runtime cannot recreate in under a second, use a microVM snapshot pool, not a dirty container.

### 3.3 Session-scoped sandboxes

Some workflows need state across calls (a REPL, a notebook, iterative builds). If you allow a
session sandbox: cap its lifetime (30–60 min) and compute; bind it to one authenticated principal;
reset it on any credential refresh, image update, or suspicious egress event; never mount a
persistent volume another session can see. A session is still destroyed at the end.

### 3.4 Boot-time freshness assertions

Run these as a probe and fail the task if they regress:

```bash
[ -z "$(ls -A /workspace)" ]                    # no prior workdir content
[ "$(ps -e --no-headers | wc -l)" -lt 20 ]      # no host processes visible
env | grep -Ei 'token|secret|key|password' && exit 1   # no inherited secrets
mount | grep -Ev '^(proc|sysfs|tmpfs|devpts|cgroup|overlay|/dev/(vda|root))' && exit 1
```

`scripts/probe_sandbox.py` implements these checks plus network and credential probes.

## 4. Egress Allowlisting

Default-deny egress. An agent sandbox with unrestricted network is an SSRF pivot, an exfiltration
channel, and a package-supply-chain entry point simultaneously.

### 4.1 Enforcement layers (use at least two)

1. **Network namespace with no default route** — traffic cannot leave without the proxy.
2. **Proxy** — the only route out; enforces allowlist by hostname, port, method.
3. **DNS control** — non-allowlisted names return NXDOMAIN or a sinkhole; ignore `/etc/hosts`.
4. **Host firewall** — deny egress from the sandbox bridge except to the proxy IP.

Belt and suspenders because each layer has failed in production: a raw socket, a DNS rebind,
an IPv6 path nobody filtered.

### 4.2 Allowlist design

Allowlist by **destination + purpose**, never by wildcard domain:

```yaml
egress:
  default: deny
  rules:
    - {host: pypi.org, ports: [443], methods: [GET], purpose: "index metadata"}
    - {host: files.pythonhosted.org, ports: [443], methods: [GET], purpose: "downloads"}
    - {host: api.internal.example.com, ports: [443], methods: [POST], require_header: "x-task-id"}
  deny: [169.254.0.0/16, 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 127.0.0.0/8,
         "::1/128", fd00::/8, tcp/25, tcp/6379]
```

The `deny` list covers metadata, private ranges, host loopback, IPv6 equivalents, SMTP, and
unauthenticated Redis. Rules that prevent the common bypasses:

- **Resolve once, pin the IP.** Re-resolving per request enables DNS rebinding.
- **Reject non-443/80 unless justified.** Arbitrary ports are not package mirrors.
- **Block redirects to non-allowlisted hosts**, or terminate TLS at the proxy and rewrite.
- **Block CONNECT to arbitrary hosts**; otherwise CONNECT is a universal tunnel.
- **No raw sockets, no UDP except DNS to your resolver**; block ICMP to the internet.
- **Separate install from run.** Drop egress to nothing after install.

### 4.3 Metadata and internal services

The most valuable target inside a sandbox is often the cloud control plane: `169.254.169.254`
(AWS/GCP/Azure IMDS), `fd00:ec2::254`, `100.100.100.200` (Alibaba), `192.0.0.192` (Oracle), the
Kubernetes API and its service-account token, internal admin panels on RFC1918, and the orchestrator
itself. Block these in the deny list **and** remove the routes; never rely on the guest's firewall.

### 4.4 Telemetry

Log every egress attempt with task ID, destination, resolved IP, bytes, and verdict. Denied attempts
are your best injection/exfil signal — a task hitting `169.254.169.254` is not debugging its Python.

## 5. Credential Brokering

Never put a long-lived credential in a sandbox. The sandbox is where hostile code lives; a static
key there is a key you have already leaked.

### 5.1 The brokering pattern

`task asks broker (task-scoped identity) → broker validates (task live? action allowed?
resource owned?) → broker performs the call or mints a short-lived narrow credential → credential
expires in minutes and is revocable by task ID.`

Properties: **task-scoped** (replay after teardown fails at the issuer), **narrow** (one resource,
one verb — never `*`), **short-lived** (minutes), **non-exportable where possible** (the broker
performs the action so the secret never enters the guest), and **auditable** (every mint logged
with task, principal, scope, TTL).

### 5.2 Preferred to least preferred

| Pattern | Secret in sandbox? | Notes |
|---|---|---|
| Broker performs the call | No | Best; the sandbox only sees a response |
| Network-layer injection (proxy adds auth) | No | Good; hostname-pinned, prevents copy-out |
| Short-lived token minted per task | Yes, briefly | TTL ≤ task timeout; down-scope, log everything |
| Ambient instance role | Yes, implicitly | Avoid; if forced, IMDSv2 + hop limit 1 |
| Long-lived key in env/file | Yes, forever | Never |

### 5.3 Rules that survive review

1. No credentials in the image, snapshot, env, or workdir.
2. Prefer a broker call over a token; prefer a short token over a long one.
3. Bind every credential to a task ID and revoke on teardown, even if TTL would expire it — teardown
   must not depend on clock skew.
4. Never give the sandbox a credential that can mint more credentials (no IAM write, no
   `sts:AssumeRole`, no token exchange for other principals).
5. Never co-locate two tenants' credentials in one broker instance.
6. Rotate broker signing keys on a schedule; a leaked broker key is a root key.
7. Log the *scope* of every mint and alert on scope widening or resource mismatch.

### 5.4 What the credential must not reach

Cloud metadata (§4.3), the orchestrator control plane, other tasks' brokers, artifacts or logs, and
any persistent storage the next task will read.

## 6. Filesystem Snapshots & Teardown

### 6.1 Inputs in

Mount inputs **read-only** at a fixed path (`/inputs`), host-owned, one mount per artifact. Use
content-addressed paths so the task cannot target a specific user's filename. Never mount a directory
with other tasks' inputs or a live repo containing `.git/config` credentials.

### 6.2 Outputs out

- **Declared artifacts only.** The task writes to `/outputs`; the supervisor copies
  files matching an allowlist (`*.json`, `*.csv`, `report.*`) with size and count caps.
- **Never trust guest-written metadata.** Re-derive MIME type, size, and hash on the
  host. Scan for secrets and known-bad content before the artifact leaves the boundary.
- **Strip executables and symlinks** unless required; a symlink to `/etc/passwd` or `../../` is an
  escape primitive. The guest never writes to a host path — the host pulls.

### 6.3 Snapshots

Snapshots speed cold start and enable resume; they are also a persistence vector.

- **Base images** built in CI, signed, pinned by digest. Never pull `:latest`.
- **Warm pools** snapshot a *clean booted* guest before any task input. Never snapshot
  after task code ran and reuse it.
- **Task snapshots** (resume) encrypted at rest, keyed per task, destroyed with the
  task. A snapshot that outlives its task is a data-retention incident.
- **Verify on restore**: image digest matches policy, signature valid, no task-owned
  writable layer merged into a base.

### 6.4 Teardown checklist

Teardown is a security control, not cleanup. In order:

1. Stop accepting connections to the task's network namespace.
2. Kill the VM at the hypervisor — a wedged or `SIGKILL`-immune process must die with its kernel.
3. Destroy writable disks and tmpfs; zero or discard (TRIM) block devices.
4. Revoke every credential minted for the task and confirm revocation at the issuer.
5. Delete task snapshots and any artifact staging area not copied out.
6. Remove network policy objects and DNS entries for the task.
7. Emit a teardown record: task ID, image digest, duration, egress violations, mints, artifacts,
   destruction confirmation.
8. Reconcile: no VM, disk, IP, or credential with this task ID may remain.

### 6.5 Leak checks

Sweep for orphaned VMs/containers by label `task_id`, orphaned block devices and snapshots,
still-valid credentials with the task's scope, DNS records and reserved IPs, and logs holding
secret material the broker injected. Run it as a sweeper job, not a hope.

## 7. Anti-Patterns

| # | Anti-pattern | Why it fails | Do instead |
|---|---|---|---|
| 1 | `docker run` on the default bridge with no egress control | Unrestricted network; SSRF and exfil by default | Private netns + proxy allowlist (§4) |
| 2 | Reusing one container for all tasks ("it's faster") | Cross-task data leak, trojaned binaries, persistence | Fresh VM/container per task from digest (§3) |
| 3 | Mounting `/var/run/docker.sock` "so it can build" | Instant host root via a privileged container | Dedicated builder with no socket, or rootless BuildKit |
| 4 | Passing cloud keys as env vars | Leak via `/proc`, crash dumps, children, logs | Broker + short-lived task-scoped tokens (§5) |
| 5 | Trusting `--read-only` alone | `/tmp`, `/dev/shm`, writable volumes remain; kernel shared | Read-only rootfs **and** tmpfs caps **and** a real boundary |
| 6 | Treating seccomp as a sandbox | Allowlists are wide; one bug is host code exec | microVM or gVisor as boundary; seccomp as defense in depth |
| 7 | Egress "only to package registries" with wildcards | Typosquats, dependency confusion, arbitrary hosts | Exact host allowlist, install phase only (§4.2) |
| 8 | Following redirects inside the sandbox | Open redirect → allowlist bypass → exfil | Validate `Location`, or terminate TLS at the proxy |
| 9 | Snapshotting a dirty guest into the warm pool | Backdoors and secrets baked into every future task | Snapshot only pre-input clean boots (§6.3) |
| 10 | Copying the whole workdir out as the result | Exfil of injected secrets; symlink escapes | Allowlist artifacts, size caps, host-side scan (§6.2) |
| 11 | Timeout via `kill -9` on the process only | Fork bombs and re-parented children survive | Kill at the hypervisor/VM level (§6.4) |
| 12 | One long-lived sandbox per user, never reset | Accumulated state; compromise is permanent | Session cap, reset on credential/image change (§3.3) |

## 8. Worked Example: Sandboxing a Code-Generation Agent

**Scenario.** An internal agent writes Python data-analysis code and runs it against customer CSVs,
returning a chart and a table. Code is model-authored from prompts and CSV headers: treat it as
hostile.

**Threats.** (a) A CSV header induces `os.system("curl attacker")`; (b) code reads `/etc/passwd` or
the metadata role; (c) one user's CSV leaks to the next task; (d) a fork bomb; (e) a typosquat.

**Design.**

1. **Boundary** — Firecracker microVM per task: 1 vCPU, 512 MB, 2 GB disk, 60 s; signed rootfs
   digest, `/workspace` tmpfs, no host mounts.
2. **Ephemerality** — warm pool of clean-booted snapshots; own VM per task, destroyed after.
3. **Inputs** — CSV mounted read-only at `/inputs/data.csv`, content-addressed.
4. **Egress** — private netns; the only route is a proxy allowing `pypi.org:443` and
   `files.pythonhosted.org:443` for 20 s, then denied; metadata and RFC1918 denied at the host.
5. **Credentials** — none in the sandbox; the broker validates `task_id` + principal and performs
   the upload. The sandbox gets a URL, never a token.
6. **Artifacts** — only `/outputs/*.png` and `/outputs/*.csv`, ≤5 MB each, ≤10 files; host
   re-hashes, strips symlinks, scans for secrets.
7. **Teardown** — hypervisor kill, disks discarded, mints revoked, sweeper confirms.

**Policy** (`references/policy-example.yaml`, checked by `scripts/validate_sandbox_policy.py`):

```yaml
task: {image: "registry.internal/analysis@sha256:...", isolation: microvm, timeout_s: 60,
       vcpu: 1, memory_mb: 512, disk_mb: 2048, read_only_root: true, reuse: false}
inputs: [{source: "s3://tenant-inputs/{task_id}/data.csv", mount: /inputs/data.csv, mode: ro}]
egress: {default: deny, proxy: "http://proxy.sandbox.internal:3128", follow_redirects: false,
         install_phase: {duration_s: 20, allow: [pypi.org:443, files.pythonhosted.org:443]},
         run_phase: {allow: []},
         deny_cidrs: [169.254.0.0/16, 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16,
                      127.0.0.0/8, "::1/128", fd00::/8]}
credentials: {mode: broker, scopes: [], ttl_s: 300, revoke_on_teardown: true, can_mint: false}
artifacts: {allow_globs: ["/outputs/*.png", "/outputs/*.csv"], max_files: 10, max_bytes: 5242880,
            strip_symlinks: true, scan_on_egress: true}
teardown: {kill_at: hypervisor, destroy_snapshots: true, sweep_orphans: true}
```

**Verification in CI:** `/etc/passwd` → `PermissionError`; `169.254.169.254` → timeout;
post-install `curl https://example.com` → blocked and logged; task A's `/workspace/leak` absent
for task B; a 60 s infinite loop → VM gone, host load flat; broker replay → 401.

**Non-model-authored code** (your own migrations): a hardened container may replace the microVM, but
keep ephemerality, egress default-deny, and brokered credentials.

## 9. Related Skills

- **prompt-injection-defense** — the input-side problem; this skill contains a successful injection's
  execution impact.
- **agent-red-teaming** — validates these controls adversarially (escape attempts, egress probes,
  credential replay) instead of trusting the design.
- **agentic-security-scanner** — static vetting of skills/packages that run in the sandbox.
- **supply-chain-security-scanner** — image, dependency, and artifact provenance.
- **threat-modeling** — enumerates the assets and boundaries this skill enforces.

## Quick reference

- **Boundary**: microVM by default; container only for non-hostile code; seccomp is not a boundary.
- **Ephemerality**: one task, one sandbox, fresh from digest, destroyed after.
- **Egress**: default deny, exact hosts, proxy + DNS + host firewall, no metadata.
- **Credentials**: broker over token, task-scoped, short-lived, revocable, never in env.
- **Artifacts**: allowlisted, size-capped, host-scanned, pulled not pushed.
- **Teardown**: kill the VM, destroy disks, revoke creds, sweep for orphans, log it — then test that
  the six guarantees in §1 are CI assertions, not intentions.