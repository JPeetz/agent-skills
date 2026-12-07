#!/usr/bin/env python3
"""Verify an MCP registry server.json before publishing.

Fails closed on the things that make a registry entry untrustworthy:
mutable names, non-SemVer or mismatched versions, missing repository/transport
details, and OCI packages without an integrity pin.

Usage:
    python3 verify_manifest.py server.json --expect-version 2.4.1

Exit codes: 0 ok, 1 problems, 2 bad usage/input.
"""
from __future__ import annotations

import argparse
import json
import re
import sys

NAME = re.compile(r"^[a-z0-9.-]+/[a-z0-9][a-z0-9._-]{0,62}$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
REGISTRY_TYPES = {"npm", "pypi", "oci", "nuget", "mcpb"}
TRANSPORTS = {"stdio", "streamable-http", "sse"}


def check(doc: dict, expect_version: str | None) -> list[str]:
    errors: list[str] = []

    name = doc.get("name", "")
    if not NAME.match(name):
        errors.append(f"name: {name!r} must be reverse-DNS with a lowercase slug, e.g. 'io.github.acme/server'")

    version = str(doc.get("version", ""))
    if not SEMVER.match(version):
        errors.append(f"version: {version!r} is not SemVer")
    if expect_version and version != expect_version.lstrip("v"):
        errors.append(f"version: manifest has {version!r}, tag expects {expect_version!r}")

    desc = doc.get("description", "")
    if not desc:
        errors.append("description: required")
    elif len(desc) > 100:
        errors.append(f"description: {len(desc)} chars, max 100")
    elif re.search(r"\b(robust|seamless|powerful|cutting-edge|best-in-class|revolutionary)\b", desc, re.I):
        errors.append("description: contains marketing adjectives")

    repo = doc.get("repository") or {}
    if not repo.get("url"):
        errors.append("repository.url: required")

    packages = doc.get("packages") or []
    remotes = doc.get("remotes") or []
    if not packages and not remotes:
        errors.append("packages/remotes: at least one distribution required")

    for i, pkg in enumerate(packages):
        w = f"packages[{i}]"
        if pkg.get("registryType") not in REGISTRY_TYPES:
            errors.append(f"{w}.registryType: must be one of {sorted(REGISTRY_TYPES)}")
        if not pkg.get("identifier"):
            errors.append(f"{w}.identifier: required")
        pkg_version = str(pkg.get("version", ""))
        if pkg_version and pkg_version != version:
            errors.append(f"{w}.version: {pkg_version!r} != manifest version {version!r}")
        transport = (pkg.get("transport") or {}).get("type")
        if transport not in TRANSPORTS:
            errors.append(f"{w}.transport.type: must be one of {sorted(TRANSPORTS)}")
        if pkg.get("registryType") == "oci" and not pkg.get("fileSha256") and not pkg.get("imageDigest"):
            errors.append(f"{w}: OCI package needs imageDigest or fileSha256 (no digest-less tags)")

    for i, rem in enumerate(remotes):
        w = f"remotes[{i}]"
        if rem.get("type") not in TRANSPORTS:
            errors.append(f"{w}.type: must be one of {sorted(TRANSPORTS)}")
        if not str(rem.get("url", "")).startswith("https://"):
            errors.append(f"{w}.url: must be https")

    return errors


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify server.json before registry publish")
    ap.add_argument("manifest")
    ap.add_argument("--expect-version", default=None, help="version from the Git tag (e.g. v2.4.1)")
    args = ap.parse_args()

    try:
        doc = json.load(open(args.manifest, encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read {args.manifest}: {exc}")
        return 2
    if not isinstance(doc, dict):
        print("ERROR: manifest root must be an object")
        return 2

    errors = check(doc, args.expect_version)
    for e in errors:
        print(f"ERROR {e}")
    print(f"\n{doc.get('name', '<unnamed>')}@{doc.get('version', '?')}: "
          f"{len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
