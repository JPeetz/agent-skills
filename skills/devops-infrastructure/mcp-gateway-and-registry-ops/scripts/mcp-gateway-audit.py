#!/usr/bin/env python3
"""Validate an MCP gateway fleet manifest.

Checks the things that bite at load time or during an incident:
tool-name collisions, unpinned versions, missing auth/quota policy, bad
transports, and an over-large aggregate tool surface.

Usage:
    python3 mcp-gateway-audit.py fleet.yaml [--json] [--max-tools 120]

Exit codes: 0 clean (warnings allowed), 1 errors, 2 bad input/usage.
Requires PyYAML for .yaml/.yml input; JSON manifests work with the stdlib.
"""
from __future__ import annotations

import json
import re
import sys

SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
SLUG = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
TOOL = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
UNPINNED = {"latest", "main", "master", "edge", "dev", "stable"}


def load(path: str) -> dict:
    raw = open(path, encoding="utf-8").read()
    if path.endswith((".yaml", ".yml")):
        try:
            import yaml  # type: ignore
        except ImportError:
            sys.exit("ERROR: PyYAML required for YAML input (or use JSON)")
        data = yaml.safe_load(raw)
    else:
        data = json.loads(raw)
    if not isinstance(data, dict):
        sys.exit("ERROR: manifest root must be a mapping")
    return data


def audit(doc: dict, max_tools: int) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    gw = doc.get("gateway") or {}
    if not gw:
        errors.append("gateway: missing block")
    else:
        if not gw.get("listen"):
            errors.append("gateway.listen: missing")
        if not str(gw.get("path", "")).startswith("/"):
            errors.append("gateway.path: must start with '/'")
        if not isinstance(gw.get("max_aggregate_tools", max_tools), int):
            errors.append("gateway.max_aggregate_tools: must be an integer")

    upstreams = doc.get("upstreams")
    if not isinstance(upstreams, list) or not upstreams:
        return errors + ["upstreams: missing or empty"], warnings

    names: dict[str, int] = {}
    namespaces: dict[str, int] = {}
    declared_tools = 0
    unknown_tools = 0

    for i, up in enumerate(upstreams):
        where = f"upstreams[{i}]"
        if not isinstance(up, dict):
            errors.append(f"{where}: must be a mapping")
            continue
        name = up.get("name")
        if not name:
            errors.append(f"{where}.name: missing")
            name = f"<unnamed-{i}>"
        else:
            where = f"upstreams[{i}]({name})"
            names[name] = names.get(name, 0) + 1

        ns = up.get("namespace")
        if not ns:
            errors.append(f"{where}.namespace: missing (needed for tool prefixing)")
        elif not SLUG.match(str(ns)):
            errors.append(f"{where}.namespace: '{ns}' must match ^[a-z][a-z0-9_]{{0,31}}$")
        else:
            namespaces[ns] = namespaces.get(ns, 0) + 1
            if ns == "mcp" or ns == "server":
                warnings.append(f"{where}.namespace: '{ns}' is too generic to be stable")

        version = str(up.get("version", ""))
        if not version:
            errors.append(f"{where}.version: missing — production must pin a version")
        elif version.lower() in UNPINNED:
            errors.append(f"{where}.version: '{version}' is a rolling tag; pin an exact SemVer")
        elif not SEMVER.match(version):
            errors.append(f"{where}.version: '{version}' is not SemVer")

        transport = up.get("transport")
        if transport not in ("http", "stdio"):
            errors.append(f"{where}.transport: must be 'http' or 'stdio' (got {transport!r})")
        elif transport == "http":
            url = str(up.get("url", ""))
            if not url:
                errors.append(f"{where}.url: required for http transport")
            elif not url.startswith("https://"):
                errors.append(f"{where}.url: must be https")
            if not up.get("health"):
                warnings.append(f"{where}.health: no health check; failures will be discovered by users")
        else:
            if not up.get("command"):
                errors.append(f"{where}.command: required for stdio transport")
            if up.get("url"):
                warnings.append(f"{where}.url: ignored for stdio transport")

        if not up.get("required_scopes"):
            warnings.append(f"{where}.required_scopes: empty — every upstream should declare scopes")

        quotas = up.get("quotas") or {}
        if not quotas:
            warnings.append(f"{where}.quotas: none — upstream shares the global budget")
        else:
            cpm = quotas.get("calls_per_min")
            if not isinstance(cpm, int) or cpm <= 0:
                errors.append(f"{where}.quotas.calls_per_min: must be a positive integer")
            burst = quotas.get("burst")
            if not isinstance(burst, int) or burst < 1:
                errors.append(f"{where}.quotas.burst: must be a positive integer")
            elif isinstance(cpm, int) and burst > cpm:
                warnings.append(f"{where}.quotas.burst: exceeds calls_per_min; permits a full-minute spike")
            if not isinstance(quotas.get("concurrency"), int):
                warnings.append(f"{where}.quotas.concurrency: unset — no upstream protection")

        allow = up.get("tools_allow")
        if allow is None:
            unknown_tools += 1
            warnings.append(f"{where}.tools_allow: not set — tool surface size unknown")
        elif not isinstance(allow, list) or not allow:
            errors.append(f"{where}.tools_allow: must be a non-empty list when present")
        else:
            declared_tools += len(allow)
            for t in allow:
                if not TOOL.match(str(t)):
                    errors.append(f"{where}.tools_allow: {t!r} is not a valid tool name")
                if "__" in str(t):
                    warnings.append(
                        f"{where}.tools_allow: '{t}' already contains '__'; prefix will double up"
                    )
            if len(set(allow)) != len(allow):
                errors.append(f"{where}.tools_allow: duplicate entries")

    for name, n in names.items():
        if n > 1:
            errors.append(f"duplicate upstream name: '{name}' appears {n} times")
    for ns, n in namespaces.items():
        if n > 1:
            errors.append(f"duplicate namespace: '{ns}' used by {n} upstreams (tool names will collide)")

    cap = gw.get("max_aggregate_tools", max_tools)
    if isinstance(cap, int) and declared_tools > cap:
        errors.append(
            f"aggregate surface: {declared_tools} tools declared exceeds cap {cap}; "
            "split into virtual servers or filtered views"
        )
    elif declared_tools:
        warnings.append(f"aggregate surface: {declared_tools} tools declared, cap {cap}")

    if unknown_tools:
        warnings.append(f"aggregate surface: {unknown_tools} upstream(s) without tools_allow; total may exceed cap")

    return errors, warnings


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    as_json = "--json" in argv
    max_tools = 120
    if "--max-tools" in argv:
        try:
            max_tools = int(argv[argv.index("--max-tools") + 1])
        except (IndexError, ValueError):
            print("ERROR: --max-tools needs an integer")
            return 2

    doc = load(path)
    errors, warnings = audit(doc, max_tools)

    if as_json:
        print(json.dumps({"manifest": path, "ok": not errors,
                          "errors": errors, "warnings": warnings}, indent=2))
    else:
        for w in warnings:
            print(f"WARN  {w}")
        for e in errors:
            print(f"ERROR {e}")
        print(f"\n{len(doc.get('upstreams') or [])} upstreams, "
              f"{len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
