#!/usr/bin/env python3
"""Validate an agent code-execution sandbox policy before it goes live.

Checks the guarantees this skill requires: a real isolation boundary, per-task
ephemerality, default-deny egress with metadata blocked, brokered credentials,
and bounded artifact extraction. Exits non-zero when a hard rule fails.

Usage
-----
    python3 validate_sandbox_policy.py policy.yaml
    python3 validate_sandbox_policy.py policy.json --json
    python3 validate_sandbox_policy.py policy.yaml --strict

Input format is the YAML in SKILL.md §8 (JSON also accepted). PyYAML is used when
installed; otherwise pass JSON.
"""

from __future__ import annotations

import argparse
import fnmatch
import ipaddress
import json
import re
import sys
from dataclasses import dataclass, field
from typing import Any

SEVERITY_ORDER = {"error": 2, "warn": 1, "info": 0}

# CIDRs that must appear in the deny list because they lead to the cloud control
# plane or to sibling workloads rather than the public internet.
REQUIRED_DENY_CIDRS = [
    "169.254.0.0/16",   # link-local / IMDS
    "10.0.0.0/8",       # RFC1918
    "172.16.0.0/12",
    "192.168.0.0/16",
    "127.0.0.0/8",      # host loopback services
]
REQUIRED_DENY_V6 = ["::1/128", "fd00::/8"]

WILDCARD_HOST_RE = re.compile(r"^(\*|.*\*.*|\*\.)")
HOST_PORT_RE = re.compile(r"^[A-Za-z0-9._-]+:\d{1,5}$")


@dataclass
class Finding:
    severity: str
    code: str
    message: str
    path: str = ""


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)

    def add(self, severity: str, code: str, message: str, path: str = "") -> None:
        self.findings.append(Finding(severity, code, message, path))

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "warn"]


def _split_key(text: str) -> tuple[str, str] | None:
    """Split 'key: value' outside of quotes/brackets. None if not a mapping entry."""
    depth = 0
    quote = ""
    for idx, char in enumerate(text):
        if quote:
            if char == quote:
                quote = ""
            continue
        if char in "\"'":
            quote = char
        elif char in "[{":
            depth += 1
        elif char in "]}":
            depth -= 1
        elif char == ":" and depth == 0:
            # '::' inside an unquoted scalar (IPv6) is not a key separator
            if idx + 1 < len(text) and text[idx + 1] == ":":
                continue
            return text[:idx].strip(), text[idx + 1:].strip()
    return None


def _scalar(text: str) -> Any:
    text = text.strip()
    if not text:
        return None
    if text[0] in "\"'" and text[-1] == text[0] and len(text) > 1:
        return text[1:-1]
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part) for part in _split_flow(inner)]
    if text.startswith("{") and text.endswith("}"):
        inner = text[1:-1].strip()
        result: dict[str, Any] = {}
        if inner:
            for part in _split_flow(inner):
                pair = _split_key(part)
                if pair:
                    result[pair[0]] = _scalar(pair[1])
        return result
    lowered = text.lower()
    if lowered in ("true", "yes", "on"):
        return True
    if lowered in ("false", "no", "off"):
        return False
    if lowered in ("null", "~", "none"):
        return None
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    if re.fullmatch(r"-?\d+\.\d+", text):
        return float(text)
    return text


def _split_flow(text: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    quote = ""
    current = ""
    for char in text:
        if quote:
            current += char
            if char == quote:
                quote = ""
            continue
        if char in "\"'":
            quote = char
            current += char
        elif char in "[{":
            depth += 1
            current += char
        elif char in "]}":
            depth -= 1
            current += char
        elif char == "," and depth == 0:
            parts.append(current.strip())
            current = ""
        else:
            current += char
    if current.strip():
        parts.append(current.strip())
    return parts


def mini_yaml(text: str) -> Any:
    """Parse the indentation-based YAML subset used by sandbox policies.

    Supports nested mappings, `- ` lists of scalars and of mappings, inline
    flow lists/maps, quoted strings, and the true/false/null/int/float scalars.
    It is deliberately not a general YAML parser; when PyYAML is installed the
    validator uses it instead.
    """
    lines: list[tuple[int, str]] = []
    for raw in text.splitlines():
        stripped = raw.split(" #")[0].rstrip() if not raw.lstrip().startswith("#") else ""
        if not stripped.strip() or stripped.lstrip().startswith("#"):
            continue
        lines.append((len(stripped) - len(stripped.lstrip(" ")), stripped.strip()))

    def parse_block(index: int, indent: int) -> tuple[Any, int]:
        if index >= len(lines):
            return None, index
        if lines[index][1].startswith("- "):
            return parse_list(index, indent)
        return parse_map(index, indent)

    def parse_map(index: int, indent: int) -> tuple[dict[str, Any], int]:
        result: dict[str, Any] = {}
        while index < len(lines):
            current_indent, content = lines[index]
            if current_indent < indent:
                break
            if current_indent > indent or content.startswith("- "):
                break
            pair = _split_key(content)
            if pair is None:
                index += 1
                continue
            key, rest = pair
            index += 1
            if rest:
                result[key] = _scalar(rest)
            elif index < len(lines) and lines[index][0] > current_indent:
                result[key], index = parse_block(index, lines[index][0])
            else:
                result[key] = None
        return result, index

    def parse_list(index: int, indent: int) -> tuple[list[Any], int]:
        items: list[Any] = []
        while index < len(lines):
            current_indent, content = lines[index]
            if current_indent != indent or not content.startswith("- "):
                break
            body = content[2:].strip()
            index += 1
            pair = _split_key(body)
            if pair is None:
                items.append(_scalar(body))
                continue
            item: dict[str, Any] = {}
            key, rest = pair
            if rest:
                item[key] = _scalar(rest)
            elif index < len(lines) and lines[index][0] > current_indent:
                item[key], index = parse_block(index, lines[index][0])
            else:
                item[key] = None
            # Continuation keys of this list item.
            while index < len(lines) and lines[index][0] > current_indent and not lines[index][1].startswith("- "):
                more, index = parse_map(index, lines[index][0])
                item.update(more)
            items.append(item)
        return items, index

    parsed, _ = parse_block(0, lines[0][0] if lines else 0)
    return parsed


def load_policy(path: str) -> dict[str, Any]:
    text = open(path, encoding="utf-8").read()
    if path.endswith(".json"):
        return json.loads(text)
    try:
        import yaml  # type: ignore
    except ImportError:
        data = mini_yaml(text)
    else:
        data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise SystemExit("Policy root must be a mapping.")
    return data


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def normalize_cidr(value: str) -> str | None:
    try:
        return str(ipaddress.ip_network(str(value), strict=False))
    except ValueError:
        return None


def check_task(task: dict[str, Any], report: Report, strict: bool) -> None:
    if not task:
        report.add("error", "task.missing", "No `task` block: nothing bounds the runtime.")
        return

    image = str(task.get("image", ""))
    if not image:
        report.add("error", "task.image", "No task image specified.")
    elif ":" in image.split("/")[-1] and "@sha256:" not in image:
        report.add(
            "error",
            "task.image_tag",
            f"Image '{image}' uses a mutable tag. Pin by digest (@sha256:...).",
            "task.image",
        )

    timeout = task.get("timeout_s")
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        report.add("error", "task.timeout", "timeout_s must be a positive number.", "task.timeout_s")
    elif timeout > 900:
        report.add("warn", "task.timeout_long", f"timeout_s={timeout} is long for one task.", "task.timeout_s")

    for key, maximum in (("vcpu", 8), ("memory_mb", 16384), ("disk_mb", 51200)):
        val = task.get(key)
        if val is None:
            report.add("warn", "task.limit_missing", f"{key} not set; resource exhaustion is unbounded.", f"task.{key}")
        elif not isinstance(val, (int, float)) or val <= 0:
            report.add("error", "task.limit_invalid", f"{key} must be positive.", f"task.{key}")
        elif val > maximum:
            report.add("warn", "task.limit_high", f"{key}={val} exceeds the recommended ceiling ({maximum}).", f"task.{key}")

    if task.get("read_only_root") is not True:
        report.add(
            "error" if strict else "warn",
            "task.rootfs",
            "read_only_root is not true; the task can modify its own runtime.",
            "task.read_only_root",
        )

    boundary = str(task.get("isolation", "")).lower()
    if boundary in ("container", "runc", "docker"):
        report.add(
            "warn",
            "task.boundary_weak",
            "Plain container shares the host kernel; escaping it is host root. "
            "Use a microVM or gVisor for model-authored code.",
            "task.isolation",
        )
    elif boundary in ("", "none"):
        report.add("warn", "task.boundary_unspecified", "No isolation field; cannot verify the boundary.", "task.isolation")
    elif boundary not in ("microvm", "firecracker", "kata", "gvisor", "runsc", "wasm"):
        report.add("info", "task.boundary_unknown", f"Unrecognized isolation '{boundary}'.", "task.isolation")

    if task.get("reuse") in (True, "true", "session") and boundary not in ("microvm", "gvisor", "runsc"):
        report.add(
            "error",
            "task.reuse",
            "Sandbox reuse without a real boundary leaks state across tasks.",
            "task.reuse",
        )


def check_inputs(inputs: Any, report: Report) -> None:
    for index, item in enumerate(_as_list(inputs)):
        path = f"inputs[{index}]"
        if not isinstance(item, dict):
            report.add("error", "inputs.shape", "Each input must be a mapping.", path)
            continue
        mode = str(item.get("mode", "rw")).lower()
        if mode not in ("ro", "readonly", "read-only"):
            report.add("error", "inputs.writable", "Inputs must be mounted read-only.", f"{path}.mode")
        mount = str(item.get("mount", ""))
        if not mount.startswith("/"):
            report.add("error", "inputs.mount", "Input mount must be an absolute path.", f"{path}.mount")
        if ".." in mount:
            report.add("error", "inputs.traversal", "Input mount contains '..'.", f"{path}.mount")


def check_egress(egress: dict[str, Any], report: Report) -> None:
    if not egress:
        report.add(
            "error",
            "egress.missing",
            "No `egress` block: network access is implicitly unrestricted.",
            "egress",
        )
        return

    default = str(egress.get("default", "")).lower()
    if default != "deny":
        report.add("error", "egress.default", "egress.default must be 'deny'.", "egress.default")

    deny_nets: set[str] = set()
    for value in _as_list(egress.get("deny_cidrs")) + _as_list(egress.get("deny")):
        if isinstance(value, dict):
            value = value.get("cidr") or value.get("host") or ""
        normalized = normalize_cidr(str(value))
        if normalized:
            deny_nets.add(normalized)

    for cidr in REQUIRED_DENY_CIDRS + REQUIRED_DENY_V6:
        net = ipaddress.ip_network(cidr)
        covered = False
        for deny in deny_nets:
            deny_net = ipaddress.ip_network(deny)
            if deny_net.version != net.version:
                continue
            if net.subnet_of(deny_net):  # type: ignore[arg-type]
                covered = True
                break
        if not covered:
            report.add(
                "error",
                "egress.cidr_unblocked",
                f"{cidr} is not denied; metadata, host services, or sibling workloads are reachable.",
                "egress.deny_cidrs",
            )

    # Collect every allow rule from both the flat and phased shapes.
    allow_rules: list[tuple[str, str]] = []
    for phase in ("install_phase", "run_phase", "allow_phase"):
        block = egress.get(phase)
        if isinstance(block, dict):
            for rule in _as_list(block.get("allow")):
                if isinstance(rule, dict):
                    allow_rules.append((phase, str(rule.get("host", ""))))
                else:
                    allow_rules.append((phase, str(rule)))
    for rule in _as_list(egress.get("allow")):
        if isinstance(rule, dict):
            allow_rules.append(("allow", str(rule.get("host", ""))))
        else:
            allow_rules.append(("allow", str(rule)))

    for phase, host in allow_rules:
        if not host:
            report.add("error", "egress.rule_empty", f"Empty egress rule in {phase}.", "egress")
            continue
        if WILDCARD_HOST_RE.match(host):
            report.add(
                "error",
                "egress.wildcard",
                f"Wildcard egress host '{host}' defeats the allowlist (typosquats, dependency confusion).",
                "egress",
            )
        if host.startswith(("http://", "https://")):
            report.add("warn", "egress.scheme", f"'{host}' includes a scheme; use host:port.", "egress")
        elif not HOST_PORT_RE.match(host) and host not in ("", "-"):
            report.add("warn", "egress.no_port", f"'{host}' has no port; default ports make the rule ambiguous.", "egress")

    run_phase = egress.get("run_phase")
    if isinstance(run_phase, dict) and _as_list(run_phase.get("allow")):
        report.add(
            "info",
            "egress.run_phase_open",
            "run_phase has allowed destinations; confirm the task genuinely needs network after install.",
            "egress.run_phase",
        )

    if egress.get("proxy") in (None, "", False):
        report.add(
            "warn",
            "egress.no_proxy",
            "No proxy configured; a host firewall alone has been bypassed in production (IPv6, raw sockets).",
            "egress.proxy",
        )
    if egress.get("follow_redirects") in (True, "true"):
        report.add(
            "error",
            "egress.redirects",
            "Following redirects lets an allowlisted host bounce traffic to a denied one.",
            "egress.follow_redirects",
        )


def check_credentials(creds: dict[str, Any], report: Report, strict: bool) -> None:
    if not creds:
        report.add(
            "error" if strict else "warn",
            "creds.missing",
            "No `credentials` block: the default may be ambient or static authority.",
            "credentials",
        )
        return

    mode = str(creds.get("mode", "")).lower()
    if mode in ("static", "env", "file", "instance_role", "ambient"):
        report.add(
            "error",
            "creds.static",
            f"credential mode '{mode}' puts a long-lived secret inside hostile code. Use a broker.",
            "credentials.mode",
        )
    elif mode not in ("broker", "none"):
        report.add("warn", "creds.mode_unknown", f"Unrecognized credential mode '{mode}'.", "credentials.mode")

    scopes = _as_list(creds.get("scopes"))
    for scope in scopes:
        text = str(scope)
        if text.strip() in ("*", "**") or text.endswith(":*") or text.endswith("/*") and "prefix" not in text:
            report.add("error", "creds.wildcard_scope", f"Wildcard credential scope '{text}'.", "credentials.scopes")

    ttl = creds.get("ttl_s")
    timeout = None
    if ttl is not None and (not isinstance(ttl, (int, float)) or ttl <= 0):
        report.add("error", "creds.ttl", "ttl_s must be a positive number.", "credentials.ttl_s")
    elif isinstance(ttl, (int, float)) and ttl > 3600:
        report.add("warn", "creds.ttl_long", f"ttl_s={ttl} exceeds an hour; prefer minutes.", "credentials.ttl_s")

    if creds.get("revoke_on_teardown") is not True:
        report.add(
            "error",
            "creds.revoke",
            "Credentials are not revoked on teardown; a leaked token outlives the task.",
            "credentials.revoke_on_teardown",
        )
    for banned in ("can_mint", "assume_role", "admin"):
        if creds.get(banned):
            report.add(
                "error",
                "creds.escalation",
                f"Credential carries '{banned}': a compromise becomes an escalation.",
                f"credentials.{banned}",
            )


def check_artifacts(artifacts: dict[str, Any], report: Report) -> None:
    if not artifacts:
        report.add(
            "error",
            "artifacts.missing",
            "No `artifacts` block: everything the task writes may be copied out unscanned.",
            "artifacts",
        )
        return
    globs = _as_list(artifacts.get("allow_globs"))
    if not globs:
        report.add("error", "artifacts.no_allowlist", "No allow_globs; extraction is unbounded.", "artifacts.allow_globs")
    for pattern in globs:
        pattern = str(pattern)
        if pattern in ("*", "**", "/**", "/**/*", "/*"):
            report.add("error", "artifacts.glob_wide", f"Artifact glob '{pattern}' allows arbitrary extraction.", "artifacts.allow_globs")
        elif ".." in pattern:
            report.add("error", "artifacts.traversal", f"Artifact glob '{pattern}' contains '..'.", "artifacts.allow_globs")

    max_files = artifacts.get("max_files")
    max_bytes = artifacts.get("max_bytes")
    if not isinstance(max_files, int) or max_files <= 0:
        report.add("warn", "artifacts.max_files", "max_files unset; count is unbounded.", "artifacts.max_files")
    elif max_files > 100:
        report.add("warn", "artifacts.max_files_high", f"max_files={max_files} is high.", "artifacts.max_files")
    if not isinstance(max_bytes, int) or max_bytes <= 0:
        report.add("warn", "artifacts.max_bytes", "max_bytes unset; a task can return gigabytes.", "artifacts.max_bytes")
    elif max_bytes > 100 * 1024 * 1024:
        report.add("warn", "artifacts.max_bytes_high", f"max_bytes={max_bytes} is large.", "artifacts.max_bytes")

    if artifacts.get("strip_symlinks") is not True:
        report.add(
            "error",
            "artifacts.symlinks",
            "strip_symlinks is not true; a symlink to /etc/passwd or ../../ is an escape primitive.",
            "artifacts.strip_symlinks",
        )
    if artifacts.get("scan_on_egress") is False:
        report.add("warn", "artifacts.no_scan", "scan_on_egress is false; secrets may leave in artifacts.", "artifacts.scan_on_egress")


def check_teardown(teardown: dict[str, Any], report: Report, strict: bool) -> None:
    if not teardown:
        report.add("warn", "teardown.missing", "No `teardown` block; destruction is unspecified.", "teardown")
        return
    if teardown.get("kill_at") not in ("hypervisor", "vm"):
        report.add("error" if strict else "warn", "teardown.kill", "Teardown must kill at the hypervisor/VM level, not the process tree.", "teardown.kill_at")
    if teardown.get("sweep_orphans") is not True:
        report.add("warn", "teardown.sweep", "sweep_orphans is not true; orphaned VMs/disks/creds will accumulate.", "teardown.sweep_orphans")
    if teardown.get("destroy_snapshots") is not True:
        report.add("warn", "teardown.snapshots", "Task snapshots are not destroyed with the task.", "teardown.destroy_snapshots")


def validate(policy: dict[str, Any], strict: bool = False) -> Report:
    report = Report()
    check_task(policy.get("task") or {}, report, strict)
    check_inputs(policy.get("inputs"), report)
    check_egress(policy.get("egress") or {}, report)
    check_credentials(policy.get("credentials") or {}, report, strict)
    check_artifacts(policy.get("artifacts") or {}, report)
    check_teardown(policy.get("teardown") or {}, report, strict)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate an agent sandbox policy.")
    parser.add_argument("policy", help="Path to policy YAML or JSON.")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text.")
    parser.add_argument("--strict", action="store_true", help="Treat container boundaries and missing blocks as errors.")
    args = parser.parse_args(argv)

    try:
        policy = load_policy(args.policy)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot read policy: {exc}", file=sys.stderr)
        return 2

    report = validate(policy, strict=args.strict)
    summary = {
        "ok": not report.errors,
        "errors": len(report.errors),
        "warnings": len(report.warnings),
        "findings": [f.__dict__ for f in report.findings],
    }

    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        for finding in sorted(report.findings, key=lambda f: -SEVERITY_ORDER[f.severity]):
            location = f" [{finding.path}]" if finding.path else ""
            print(f"{finding.severity.upper():5} {finding.code}{location}: {finding.message}")
        verdict = "PASS" if summary["ok"] else "FAIL"
        print(f"\n{verdict}: {summary['errors']} error(s), {summary['warnings']} warning(s)")

    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
