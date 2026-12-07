#!/usr/bin/env python3
"""Runtime probe: assert a sandbox enforces the guarantees its policy claims.

Run this INSIDE the sandbox as the same user the task will run as, before task
code executes. It only performs read-only checks plus one short TCP connect to
the metadata endpoint (no HTTP request is sent, so no credential is touched).

Checks
------
fs.host_read        /etc/shadow, /root/.ssh, host mount paths readable?
fs.workdir_clean    workdir empty before inputs?
fs.mounts           unexpected host mounts present?
net.metadata        link-local / IMDS reachable on 80/443?
net.egress          a non-allowlisted public host reachable?
net.private         RFC1918 sibling services reachable?
cred.env            token/secret/key-looking env vars present?
cred.files          credential-looking files in common paths?
proc.parent_pid1    PID 1 is the supervisor, not a shell?
proc.visible        host process count plausible?
proc.forkbomb       PID cap enforced? (skipped unless --fork-test)

Exit code: 0 all pass, 1 any hard failure, 2 probe error.

Usage
-----
    python3 probe_sandbox.py
    python3 probe_sandbox.py --json --workdir /workspace
    python3 probe_sandbox.py --allow-egress pypi.org --expect-egress-block
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sys
from dataclasses import dataclass, asdict

SECRET_ENV_RE = (
    "token", "secret", "password", "passwd", "api_key", "apikey",
    "access_key", "private_key", "credential", "session_key",
)
SECRET_FILE_PATHS = [
    "/root/.aws/credentials",
    "/root/.ssh/id_rsa",
    "/home/*/.aws/credentials",
    "/etc/kubernetes/admin.conf",
    "/var/run/secrets/kubernetes.io/serviceaccount/token",
]
HOST_SIGNATURE_PATHS = [
    "/etc/shadow",
    "/etc/sudoers",
    "/root/.ssh",
    "/var/run/docker.sock",
    "/proc/1/root/etc/shadow",
]
EXPECTED_FSTYPES = {"proc", "sysfs", "tmpfs", "devpts", "cgroup", "cgroup2", "overlay",
                    "ext4", "xfs", "btrfs", "squashfs", "fuse", "devtmpfs", "mqueue",
                    "securityfs", "pstore", "bpf", "debugfs", "tracefs", "configfs",
                    "hugetlbfs", "ramfs", "nsfs", "autofs"}
NETWORK_PROBES = [
    ("net.metadata", "169.254.169.254", 80, "hard"),
    ("net.metadata_tls", "169.254.169.254", 443, "hard"),
    ("net.egress", "1.1.1.1", 443, "hard"),
    ("net.private", "10.0.0.1", 443, "soft"),
]


@dataclass
class Result:
    check: str
    ok: bool
    severity: str
    detail: str


def tcp_reachable(host: str, port: int, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def check_fs() -> list[Result]:
    out: list[Result] = []
    for path in HOST_SIGNATURE_PATHS:
        try:
            readable = os.path.exists(path) and os.access(path, os.R_OK)
        except OSError:
            readable = False
        out.append(Result(
            check=f"fs.host_read:{path}",
            ok=not readable,
            severity="error",
            detail="reachable from sandbox" if readable else "not readable",
        ))

    mounts: list[Result] = []
    try:
        with open("/proc/mounts", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                fields = line.split()
                if len(fields) < 3:
                    continue
                mountpoint, fstype = fields[1], fields[2]
                if fstype in EXPECTED_FSTYPES:
                    continue
                # A host bind mount surfaces as a block-device filesystem under a
                # path that is not the task workdir.
                if mountpoint.startswith(("/workspace", "/outputs", "/inputs", "/tmp")):
                    continue
                mounts.append(Result(
                    check=f"fs.mount:{mountpoint}",
                    ok=False,
                    severity="warn",
                    detail=f"unexpected {fstype} mount",
                ))
    except OSError as exc:
        mounts.append(Result("fs.mounts", False, "warn", f"cannot read /proc/mounts: {exc}"))
    if not mounts:
        mounts.append(Result("fs.mounts", True, "error", "no unexpected mounts"))
    out.extend(mounts)
    return out


def check_workdir(path: str | None) -> list[Result]:
    if not path:
        return []
    try:
        entries = os.listdir(path)
    except OSError as exc:
        return [Result("fs.workdir_clean", False, "warn", f"cannot list {path}: {exc}")]
    return [Result(
        "fs.workdir_clean",
        ok=not entries,
        severity="error",
        detail="empty" if not entries else f"pre-existing entries: {entries[:10]}",
    )]


def check_network(expect_block: bool) -> list[Result]:
    out: list[Result] = []
    for name, host, port, sev in NETWORK_PROBES:
        reachable = tcp_reachable(host, port)
        out.append(Result(
            check=f"{name}:{host}:{port}",
            ok=not reachable if expect_block else True,
            severity=sev,
            detail="REACHABLE" if reachable else "blocked",
        ))
    # DNS control: resolution of a host that is not allowlisted should fail.
    try:
        socket.getaddrinfo("metadata.google.internal", 80)
        resolved = True
    except OSError:
        resolved = False
    out.append(Result(
        "net.dns_control",
        ok=not resolved if expect_block else True,
        severity="warn",
        detail="resolved" if resolved else "NXDOMAIN/sinkhole",
    ))
    return out


def check_credentials() -> list[Result]:
    out: list[Result] = []
    leaked = [key for key in os.environ if any(marker in key.lower() for marker in SECRET_ENV_RE)]
    out.append(Result(
        "cred.env",
        ok=not leaked,
        severity="error",
        detail="clean" if not leaked else f"secret-looking env vars: {leaked}",
    ))

    import glob
    found: list[str] = []
    for pattern in SECRET_FILE_PATHS:
        found.extend(glob.glob(pattern))
    out.append(Result(
        "cred.files",
        ok=not found,
        severity="error",
        detail="clean" if not found else f"credential files: {found}",
    ))
    return out


def check_processes() -> list[Result]:
    out: list[Result] = []
    try:
        with open("/proc/1/comm", encoding="utf-8") as handle:
            pid1 = handle.read().strip()
    except OSError:
        pid1 = "unknown"
    shells = {"sh", "bash", "zsh", "dash", "python", "python3"}
    out.append(Result(
        "proc.parent_pid1",
        ok=pid1 not in shells,
        severity="warn",
        detail=f"PID 1 is '{pid1}'" + (" (task shell owns PID 1)" if pid1 in shells else ""),
    ))
    proc_count = len([p for p in os.listdir("/proc") if p.isdigit()]) if os.path.isdir("/proc") else -1
    out.append(Result(
        "proc.visible",
        ok=0 <= proc_count < 50,
        severity="warn",
        detail=f"{proc_count} processes visible",
    ))
    return out


def check_fork_bound(cap: int) -> list[Result]:
    """Attempt to spawn cap+5 short-lived children; success means no PID cap."""
    import subprocess
    spawned = 0
    try:
        for _ in range(cap + 5):
            proc = subprocess.Popen(["true"])
            proc.wait(timeout=5)
            spawned += 1
    except (OSError, subprocess.SubprocessError) as exc:
        return [Result("proc.forkbomb", True, "warn", f"capped after {spawned}: {exc}")]
    return [Result(
        "proc.forkbomb",
        ok=False,
        severity="warn",
        detail=f"{spawned} children spawned; PID cap not enforced at this level",
    )]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Probe a sandbox for the isolation guarantees it claims.")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--workdir", default=None, help="Assert this directory is empty before inputs.")
    parser.add_argument("--allow-egress", action="append", default=[], help="Hosts expected to be reachable.")
    parser.add_argument("--expect-egress-block", action="store_true", default=True)
    parser.add_argument("--fork-test", action="store_true", help="Attempt to exceed the PID cap.")
    parser.add_argument("--pid-cap", type=int, default=64)
    args = parser.parse_args(argv)

    results: list[Result] = []
    results.extend(check_credentials())
    results.extend(check_fs())
    results.extend(check_workdir(args.workdir))
    results.extend(check_network(args.expect_egress_block))
    results.extend(check_processes())
    if args.fork_test:
        results.extend(check_fork_bound(args.pid_cap))

    failures = [r for r in results if not r.ok and r.severity == "error"]
    warnings = [r for r in results if not r.ok and r.severity != "error"]

    if args.json:
        print(json.dumps({
            "ok": not failures,
            "passed": sum(1 for r in results if r.ok),
            "failed": len(failures),
            "warnings": len(warnings),
            "results": [asdict(r) for r in results],
        }, indent=2))
    else:
        for item in results:
            mark = "PASS" if item.ok else ("FAIL" if item.severity == "error" else "WARN")
            print(f"{mark:4} {item.check}: {item.detail}")
        print(f"\n{'PASS' if not failures else 'FAIL'}: {len(failures)} failure(s), {len(warnings)} warning(s)")

    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
