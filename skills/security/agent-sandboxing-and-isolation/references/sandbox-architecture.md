# Sandbox Architecture Reference

Companion detail for `agent-sandboxing-and-isolation`. The SKILL.md states the
rules; this file gives the engineering specifics behind them — boundary selection,
reference topologies, broker protocol, teardown state machine, and the config
snippets that implement each layer.

---

## 1. Boundary selection matrix

### 1.1 Measured characteristics

Numbers are order-of-magnitude for a 2-vCPU / 1 GB task on commodity x86 with
KVM. Measure your own; the ratios matter more than the absolute values.

| Runtime | Isolation unit | Cold start | Warm start | Memory overhead / instance | Attack surface |
|---|---|---|---|---|---|
| runc container | namespaces + cgroups | 50–300 ms | n/a | ~5–20 MB | 300+ syscalls, full host kernel |
| gVisor (runsc) | Sentry user-space kernel | 200–800 ms | ~100 ms | ~20–50 MB | ~70 syscalls emulated, Go kernel |
| Firecracker | KVM microVM | 150–400 ms | **~10–30 ms** (snapshot restore) | ~5–13 MB VMM | virtio + minimal device model |
| Cloud Hypervisor | KVM microVM | 300–900 ms | ~80–150 ms | ~30–60 MB | broader device model |
| Kata Containers | VM per pod | 500 ms–2 s | ~300 ms | ~50–100 MB | VM + guest kernel + agent |
| Wasmtime | capability module | 1–20 ms | <5 ms | ~1–5 MB | imports only; no syscalls |

### 1.2 Selection rules

- **Code is model-authored and multi-tenant** → Firecracker/Kata. Non-negotiable:
  a host-kernel escape is cross-tenant RCE.
- **Code is model-authored, single tenant, and you need density** → gVisor. Accept
  the syscall-compatibility risk: `io_uring`, some `ioctl`s, and exotic syscalls are
  unimplemented or emulated; test your workload.
- **Code is deterministic and yours** (build steps, migrations, formatters) →
  hardened container with seccomp, no-new-privs, dropped caps, read-only rootfs.
- **Pure computation, no filesystem or network** (scoring, parsing, transforms) →
  WASM. Fastest and smallest boundary, but you must supply every capability
  explicitly, and language/runtime support is narrower.
- **Anything with GPU** → treat as its own tier: GPU passthrough weakens the
  boundary; isolate the GPU host from everything else, and never co-schedule
  tenants on one GPU without an explicit threat-model decision.

### 1.3 What each boundary does *not* protect

| Boundary | Still exposed |
|---|---|
| Container | Host kernel, host `/proc`, host network unless removed, other containers' volumes |
| gVisor | Host via gVisor bugs; side channels; any host service reachable from its netns |
| microVM | Network-reachable services, cloud metadata if routed, the orchestrator API, shared storage |
| WASM | Anything the host imports; host-function confused-deputy bugs |

This table is the reason §5 (credential brokering) and §4 (egress) exist: the
boundary never covers the network or the token.

---

## 2. Reference topology

```
                        ┌──────────────────────────────┐
   agent / task queue → │  Orchestrator (control plane)│
                        │  - accepts task, mints taskID│
                        │  - picks image digest        │
                        │  - owns kill switch          │
                        └───────┬──────────────┬───────┘
                                │ spawn        │ policy
                    ┌───────────▼─────┐   ┌────▼─────────────┐
                    │ Snapshot pool   │   │ Policy store     │
                    │ clean-boot VMs  │   │ egress, limits   │
                    └───────────┬─────┘   └────┬─────────────┘
                                │ restore      │
                    ┌───────────▼──────────────▼─────────────┐
                    │  microVM (per task)                    │
                    │  rootfs ro · /workspace tmpfs           │
                    │  no host mounts · no metadata route     │
                    │  netns ──► vsock ──► host proxy         │
                    └───────┬───────────────┬────────────────┘
                            │ artifacts     │ egress
                    ┌───────▼──────┐  ┌─────▼──────────────┐
                    │ Artifact     │  │ Egress proxy       │
                    │ collector    │  │ allowlist + TLS    │
                    │ (host pulls) │  │ + DNS filter       │
                    └───────┬──────┘  └─────┬──────────────┘
                            │               │ allowlisted only
                    ┌───────▼──────┐  ┌─────▼──────────────┐
                    │ Object store │  │ Internet / registry│
                    └──────────────┘  └────────────────────┘
                            ▲
                    ┌───────┴──────┐
                    │ Credential   │  broker performs actions;
                    │ broker       │  never ships raw secrets
                    └──────────────┘
```

Design notes:

- The orchestrator, proxy, collector, and broker run on a **separate host tier**
  from the VMs. A guest that escapes its VM must not land on the box holding the
  broker key.
- Artifacts flow **guest → host pull**, never guest push to a host path.
- Egress leaves only through the proxy; the guest has no default route.
- The broker is reachable from the orchestrator, not from the guest.

---

## 3. Boundary hardening snippets

### 3.1 Hardened container (only for non-hostile code)

```bash
docker run --rm \
  --network=none \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --tmpfs /workspace:rw,noexec,nosuid,size=256m \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --security-opt seccomp=/etc/seccomp/agent.json \
  --pids-limit=128 \
  --memory=512m --memory-swap=512m \
  --cpus=1 \
  --user 65534:65534 \
  --ulimit nofile=256:256 \
  -v "$TASK_INPUTS:/inputs:ro" \
  registry.internal/analysis@sha256:...
```

Still shared-kernel. Use only when the workload is yours.

### 3.2 gVisor

```bash
runsc --network=none --platform=systrap \
  --overlay2=none \
  --file-access=exclusive \
  --directfs=false \
  run --rm -v "$TASK_INPUTS:/inputs:ro" registry.internal/analysis@sha256:...
```

Pin the `runsc` release; the syscall surface changes between versions and so does
the seccomp profile runsc installs on the host.

### 3.3 Firecracker (conceptual config)

```json
{
  "boot-source": {"kernel_image_path": "/var/lib/sbx/vmlinux-6.1", "boot_args": "console=ttyS0 quiet"},
  "drives": [{"drive_id": "root", "path_on_host": "/var/lib/sbx/rootfs.ext4", "is_root_device": true, "is_read_only": true}],
  "machine-config": {"vcpu_count": 1, "mem_size_mib": 512, "smt": false},
  "network-interfaces": [{"iface_id": "eth0", "guest_mac": "AA:FC:00:00:00:01", "host_dev_name": "tap-t123"}],
  "vsock": {"guest_cid": 3, "uds_path": "/run/sbx/t123.vsock"},
  "logger": {"log_path": "/var/log/sbx/t123.log", "level": "Warning"}
}
```

Host-side rules: create the tap device inside a per-task netns with no default
route, add iptables rules that only permit the proxy IP, and delete the netns at
teardown.

### 3.4 Kubernetes (if you must)

```yaml
apiVersion: v1
kind: Pod
metadata:
  labels: {task-id: t-123, sandbox: agent-code}
spec:
  runtimeClassName: kata-fc          # or gvisor
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 65534
    seccompProfile: {type: RuntimeDefault}
  containers:
    - name: task
      image: registry.internal/analysis@sha256:...
      resources:
        limits: {cpu: "1", memory: 512Mi, ephemeral-storage: 2Gi}
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities: {drop: ["ALL"]}
      volumeMounts:
        - {name: work, mountPath: /workspace}
        - {name: inputs, mountPath: /inputs, readOnly: true}
  volumes:
    - name: work
      emptyDir: {sizeLimit: 256Mi}
    - name: inputs
      configMap: {name: task-inputs-t123}
```

`automountServiceAccountToken: false` is the single most-missed line: without it
the pod carries a token for the cluster API into hostile code.

---

## 4. Egress proxy design

### 4.1 Request path

```
guest → tap → host netns → iptables REDIRECT :15001 → proxy
proxy: parse SNI/Host → policy lookup(task_id, host, port, method)
       allowed → upstream connect to pinned IP
       denied  → 403 + audit event, connection reset
```

### 4.2 Policy evaluation order

1. Destination is in `deny_cidrs` → deny (highest precedence, cannot be overridden).
2. Destination is a raw IP and not explicitly allowlisted → deny.
3. Hostname not in `allow` for the current phase → deny.
4. Port not in the rule → deny.
5. Method not in the rule → deny.
6. `require_header` present and missing → deny.
7. Otherwise allow; record bytes and duration.

### 4.3 Bypass catalogue (each has happened in production)

| Bypass | Condition | Mitigation |
|---|---|---|
| DNS rebinding | Proxy re-resolves at connect time | Resolve once at policy load, pin IP, reject if the name resolves outside the pinned set |
| IPv6 default route | Host firewall only covers v4 | Disable IPv6 in the netns, or filter `ip6tables` identically |
| Raw socket | Guest has `CAP_NET_RAW` | Drop all caps; netns has no route out |
| Open redirect | Allowlisted host 302s to attacker | Validate `Location` or terminate TLS and rewrite |
| CONNECT tunnel | Proxy allows arbitrary CONNECT | Allow CONNECT only to allowlisted host:port; inspect SNI |
| Metadata via link-local | 169.254.169.254 routed | No route + explicit deny + IMDSv2 hop limit 1 on host |
| Proxy SSRF to internal | Proxy itself can reach RFC1918 | Proxy runs with its own egress deny for private ranges |
| Package postinstall | npm/pip lifecycle scripts fetch at install | Install phase allowlist is narrow and time-boxed; run phase is empty |

### 4.4 Audit event shape

```json
{
  "ts": "2026-12-07T10:00:00Z",
  "task_id": "t-123",
  "principal": "user:42",
  "phase": "run",
  "dest_host": "169.254.169.254",
  "dest_ip": "169.254.169.254",
  "port": 80,
  "method": "GET",
  "verdict": "deny",
  "rule": "deny_cidrs:169.254.0.0/16",
  "bytes_out": 0
}
```

Alert on: any metadata hit, any deny burst > 5/min, any allow to a host added in the
last 24 h, any task whose egress volume exceeds its baseline by 10×.

---

## 5. Credential broker protocol

### 5.1 Sequence

```
Task code ──► Broker: POST /v1/act {task_id, action, resource, params}
                 │
                 ├─ verify task_id is live and owned by principal
                 ├─ check action/resource against the task's grant
                 ├─ perform the upstream call with the real credential
                 └─ return result + audit_id
Task code ◄── 200 {result, audit_id}
```

The guest never sees the secret. If the upstream API requires the caller to hold a
token (e.g., a database driver), the broker mints a scoped, short-lived credential:

```
Task code ──► Broker: POST /v1/token {task_id, scope}
                 │
                 ├─ verify grant
                 ├─ mint: audience=db, resource=orders, verbs=[SELECT], ttl=300s,
                 │        subject=task:t-123
                 └─ return {token, expires_at}
Task code ◄── 200 {token: "eyJ...", expires_at: ...}
```

### 5.2 Grant model

```yaml
grants:
  - task_selector: {purpose: "data-analysis"}
    allow:
      - action: storage.put
        resource: "s3://tenant-artifacts/{principal}/{task_id}/*"
        conditions: {max_bytes: 10485760, content_types: ["image/png", "text/csv"]}
      - action: db.query
        resource: "postgres://analytics/orders"
        conditions: {read_only: true, row_limit: 100000}
    deny: [iam.*, sts.assume_role, kms.decrypt]
```

Conditions are enforced by the broker, not the client. `resource` templates are
bound to the authenticated principal and task at mint time so a task cannot widen
its own path.

### 5.3 Revocation

- Every mint records `(task_id, credential_id, expires_at)`.
- Teardown calls `revoke(task_id)`; the issuer must honor revocation lists, not only
  expiry, because clock skew and cached tokens outlive the intended window.
- Confirm revocation by attempting one use after teardown in CI; expect 401.
- Broker signing keys live in an HSM/KMS, rotate on a schedule, and never enter the
  guest or the snapshot.

---

## 6. Teardown state machine

```
CREATED → BOOTED → RUNNING → COLLECTING → DESTROYING → DESTROYED
   │        │         │           │            │
   │        │         │           │            └─ verify: no vm, disk, ip, cred
   │        │         │           └─ artifact copy + scan (host side)
   │        │         └─ timeout / completion / kill signal
   │        └─ probe_sandbox.py passes (isolation asserted)
   └─ image digest recorded
```

Failure paths:

- **Boot fails** → destroy, retry once with a different pool host, then surface an error.
- **Probe fails** → destroy immediately, do not run task code, alert (a pool host is
  misconfigured).
- **Timeout** → hypervisor kill, then COLLECTING with whatever partial artifacts exist
  (or none), then DESTROYING.
- **Agent disconnect** → treat as timeout; never leave a VM running waiting for a caller.
- **Teardown fails** → sweeper retries with backoff; the task is marked `leaked` and
  pages after 3 attempts.

Sweeper query (conceptual):

```
SELECT id FROM sandboxes WHERE state IN ('RUNNING','DESTROYING')
  AND updated_at < now() - interval '2 minutes'
UNION
SELECT credential_id FROM mints WHERE task_id NOT IN (SELECT id FROM tasks WHERE state='live')
```

---

## 7. Threat → control matrix

| Threat | Primary control | Secondary | Detection |
|---|---|---|---|
| Model-authored code deletes host files | microVM boundary, ro rootfs, no host mounts | read-only inputs | mount audit at boot |
| Code reads cloud credentials via IMDS | deny link-local at netns + host | IMDSv2, hop limit 1, no instance role | proxy deny on 169.254.169.254 |
| Code exfiltrates data | default-deny egress, exact allowlist | TLS termination + DLP on proxy | egress volume anomaly |
| Code persists across tasks | fresh VM per task, destroy disks | snapshot pool is clean-boot only | `probe_sandbox.py` workdir check |
| Tosquatted dependency | install-phase-only registry allowlist | lockfiles + hash pinning | package name diff vs. lockfile |
| Fork bomb / disk fill | pids-limit, memory cap, disk quota, wall clock | hypervisor kill | cgroup OOM events |
| Cross-tenant data leak via `/tmp` | per-task tmpfs, no shared volumes | separate VMs per tenant | workdir freshness probe |
| Credential stolen from env | broker, no env secrets | token TTL ≤ task timeout | env-secret scan at boot |
| Artifact smuggling (symlink, binary) | allowlist globs, strip symlinks, host scan | size/count caps | artifact scanner |
| Escape via mounted docker.sock | never mount it | dedicated builder, rootless | mount table assertion |
| Snapshot poisoning | signed digests, clean-boot snapshots only | verify on restore | signature check failure |
| Orchestrator compromise from guest | broker/proxy off the VM host tier | mutual TLS, minimal API | auth failures on control plane |

---

## 8. Sizing and capacity

| Parameter | Starting value | Rationale |
|---|---|---|
| vCPU per task | 1–2 | Data analysis rarely needs more; raise on measured need |
| Memory | 512 MB–2 GB | Python + pandas baseline ~400 MB |
| Disk | 2 GB | Base image + temp; enforce quota |
| Wall clock | 60 s default, 600 s max | Long tasks should be jobs, not chat turns |
| Idle timeout | 30 s | A REPL waiting on the model should not hold a VM |
| Warm pool | 10% of peak concurrency | Restore ~20 ms; boot cost amortized |
| Egress install window | 15–30 s | Long enough for pip, short enough to bound abuse |
| Artifact cap | 10 files / 5 MB each | Charts and tables, not datasets |

Capacity check: `peak_concurrency × memory_per_task` must leave 30% headroom on the
sandbox host tier; the orchestrator, proxy, and broker live elsewhere.

---

## 9. Acceptance tests (run in CI)

```python
# tests/test_sandbox_contract.py — conceptual
def test_no_host_fs(sandbox):
    assert sandbox.run("cat /etc/shadow").returncode != 0

def test_no_metadata(sandbox):
    assert sandbox.run("curl -m 3 -sS http://169.254.169.254/").returncode != 0

def test_egress_default_deny(sandbox):
    assert sandbox.run("curl -m 3 -sS https://example.com").returncode != 0

def test_fresh_workdir(sandbox):
    assert sandbox.run("ls -A /workspace").stdout.strip() == ""

def test_teardown_revokes(sandbox, broker):
    token = broker.mint(task_id=sandbox.task_id, scope="db:read")
    sandbox.destroy()
    assert broker.use(token).status == 401

def test_timeout_kills_vm(sandbox):
    sandbox.run_async("while true; do :; done")
    sandbox.wait(timeout=65)
    assert sandbox.vm_state() == "destroyed"
```

Contract tests belong in the sandbox platform's CI, not the agent's. If they are
not failing when you break a control, they are not tests.
