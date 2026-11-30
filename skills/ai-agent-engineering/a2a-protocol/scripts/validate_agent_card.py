#!/usr/bin/env python3
"""Validate an A2A Agent Card (v1.0) against the specification's data model.

Checks structure, required fields, supported interfaces, skills, and the
security-scheme objects, plus a small set of security smells (secrets in the
card, plaintext endpoints, unsatisfiable security requirements).

The validator is dependency-free on purpose: an agent card is JSON, and the
checks that catch real deployment bugs do not need a JSON-Schema engine.

Usage:
    python validate_agent_card.py path/to/agent-card.json
    python validate_agent_card.py card.json --strict --json
    python validate_agent_card.py https://agents.example.com/.well-known/agent-card.json
    python validate_agent_card.py --self-test

Exit codes:
    0  valid (warnings allowed unless --strict)
    1  invalid
    2  usage / IO error
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

CORE_BINDINGS = {"JSONRPC", "HTTP+JSON", "GRPC"}
SECURITY_SCHEME_KEYS = {
    "apiKeySecurityScheme",
    "httpAuthSecurityScheme",
    "oauth2SecurityScheme",
    "openIdConnectSecurityScheme",
    "mtlsSecurityScheme",
}
VERSION_RE = re.compile(r"^\d+\.\d+$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
SECRET_KEYS = {
    "token",
    "accesstoken",
    "apikey",
    "api_key",
    "secret",
    "clientsecret",
    "password",
    "credentials",
    "privatekey",
}
LEGACY_FIELDS = {"url", "supportsAuthenticatedExtendedCard", "examples", "kind",
                 "protocolVersion", "preferredTransport", "additionalInterfaces"}


@dataclass
class Report:
    errors: list[tuple[str, str, str]] = field(default_factory=list)
    warnings: list[tuple[str, str, str]] = field(default_factory=list)

    def error(self, code: str, path: str, msg: str) -> None:
        self.errors.append((code, path, msg))

    def warn(self, code: str, path: str, msg: str) -> None:
        self.warnings.append((code, path, msg))

    @property
    def ok(self) -> bool:
        return not self.errors


def _is_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _check_url(report: Report, path: str, url: Any, *, require_https: bool) -> None:
    if not _is_str(url):
        report.error("E020", path, "must be a non-empty absolute URL")
        return
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        report.error("E020", path, f"{url!r} is not an absolute URL")
        return
    if parsed.scheme == "https":
        return
    if parsed.scheme in {"http", "ws"}:
        (report.error if require_https else report.warn)(
            "W010" if not require_https else "E021",
            path,
            f"{url!r} is plaintext; production A2A HTTP interfaces must use TLS",
        )
    elif parsed.scheme not in {"grpc", "grpcs"}:
        report.warn("W011", path, f"unusual scheme {parsed.scheme!r} in {url!r}")


def _walk_for_secrets(report: Report, node: Any, path: str = "$") -> None:
    """Flag credential-looking keys whose values are non-empty strings."""
    if isinstance(node, dict):
        for key, value in node.items():
            child = f"{path}.{key}"
            if key.lower() in SECRET_KEYS and isinstance(value, str) and value.strip():
                report.warn(
                    "W030",
                    child,
                    "looks like an inline secret; agent cards are public and cacheable — "
                    "issue credentials out of band",
                )
            _walk_for_secrets(report, value, child)
    elif isinstance(node, list):
        for idx, item in enumerate(node):
            _walk_for_secrets(report, item, f"{path}[{idx}]")


def _validate_interfaces(report: Report, card: dict, require_https: bool) -> None:
    interfaces = card.get("supportedInterfaces")
    if interfaces is None:
        report.error("E003", "$.supportedInterfaces",
                     "required in A2A v1.0 (the v0.3 top-level 'url' field was removed)")
        return
    if not isinstance(interfaces, list) or not interfaces:
        report.error("E003", "$.supportedInterfaces", "must be a non-empty array")
        return

    seen: set[tuple[str, str]] = set()
    for idx, iface in enumerate(interfaces):
        path = f"$.supportedInterfaces[{idx}]"
        if not isinstance(iface, dict):
            report.error("E004", path, "must be an object")
            continue
        _check_url(report, f"{path}.url", iface.get("url"), require_https=require_https)

        binding = iface.get("protocolBinding")
        if not _is_str(binding):
            report.error("E005", f"{path}.protocolBinding", "required")
        elif binding not in CORE_BINDINGS and not binding.startswith(("http://", "https://")):
            report.error(
                "E005", f"{path}.protocolBinding",
                f"{binding!r} is neither a core binding {sorted(CORE_BINDINGS)} "
                "nor a URI identifying a custom binding",
            )

        version = iface.get("protocolVersion")
        if not _is_str(version):
            report.error("E006", f"{path}.protocolVersion", "required (e.g. \"1.0\")")
        elif not VERSION_RE.match(version):
            report.error("E006", f"{path}.protocolVersion",
                         f"{version!r} must be MAJOR.MINOR; patch versions are not negotiated")

        tenant = iface.get("tenant")
        if tenant is not None and not _is_str(tenant):
            report.error("E007", f"{path}.tenant", "must be a non-empty string when present")

        key = (str(binding), str(iface.get("url")))
        if key in seen:
            report.error("E008", path, "duplicate interface (same binding and url)")
        seen.add(key)

    first = interfaces[0] if isinstance(interfaces[0], dict) else {}
    if first.get("protocolBinding") not in CORE_BINDINGS and _is_str(first.get("protocolBinding")):
        report.warn("W012", "$.supportedInterfaces[0]",
                    "first interface is custom; clients without a preference use it")


def _validate_security(report: Report, card: dict) -> None:
    schemes = card.get("securitySchemes")
    requirements = card.get("securityRequirements")

    if schemes is None:
        schemes = {}
    if not isinstance(schemes, dict):
        report.error("E030", "$.securitySchemes", "must be an object map of scheme name -> scheme")
        schemes = {}

    for name, scheme in schemes.items():
        path = f"$.securitySchemes.{name}"
        if not isinstance(scheme, dict):
            report.error("E031", path, "must be an object")
            continue
        present = [k for k in scheme if k in SECURITY_SCHEME_KEYS]
        unknown = [k for k in scheme if k not in SECURITY_SCHEME_KEYS]
        if len(present) != 1:
            report.error(
                "E032", path,
                "must contain exactly one of "
                f"{sorted(SECURITY_SCHEME_KEYS)} (found {present or 'none'})",
            )
            continue
        if unknown:
            report.warn("W031", path, f"unrecognized member(s): {unknown}")
        kind = present[0]
        body = scheme[kind]
        if not isinstance(body, dict):
            report.error("E033", f"{path}.{kind}", "must be an object")
            continue

        if kind == "apiKeySecurityScheme":
            if body.get("location") not in {"query", "header", "cookie"}:
                report.error("E034", f"{path}.{kind}.location",
                             "must be one of query|header|cookie")
            if not _is_str(body.get("name")):
                report.error("E035", f"{path}.{kind}.name", "required")
            if body.get("location") == "query":
                report.warn("W032", f"{path}.{kind}.location",
                            "API keys in query strings leak into logs and referrers")

        elif kind == "httpAuthSecurityScheme":
            scheme_name = body.get("scheme")
            if not _is_str(scheme_name):
                report.error("E036", f"{path}.{kind}.scheme", "required (e.g. \"Bearer\")")
            elif scheme_name.lower() not in {"bearer", "basic", "digest"}:
                report.warn("W033", f"{path}.{kind}.scheme",
                            f"{scheme_name!r} is not an IANA-registered scheme")

        elif kind == "oauth2SecurityScheme":
            flows = body.get("flows")
            if not isinstance(flows, dict) or not flows:
                report.error("E037", f"{path}.{kind}.flows",
                             "required; declare at least one flow")
            else:
                for flow_name, flow in flows.items():
                    fpath = f"{path}.{kind}.flows.{flow_name}"
                    if flow_name == "deviceCode":
                        continue  # device-code flow is not URL-driven
                    if not isinstance(flow, dict):
                        report.error("E038", fpath, "must be an object")
                        continue
                    urls = {
                        "authorizationCode": ("authorizationUrl", "tokenUrl"),
                        "clientCredentials": ("tokenUrl",),
                        "implicit": ("authorizationUrl",),
                    }.get(flow_name)
                    if urls is None:
                        report.warn("W034", fpath, f"unknown OAuth flow {flow_name!r}")
                        continue
                    for required in urls:
                        _check_url(report, f"{fpath}.{required}", flow.get(required),
                                   require_https=False)

        elif kind == "openIdConnectSecurityScheme":
            _check_url(report, f"{path}.{kind}.openIdConnectUrl",
                       body.get("openIdConnectUrl"), require_https=False)

    if requirements is not None:
        if not isinstance(requirements, list) or not requirements:
            report.error("E039", "$.securityRequirements",
                         "when present, must be a non-empty array")
        else:
            for idx, req in enumerate(requirements):
                path = f"$.securityRequirements[{idx}]"
                if not isinstance(req, dict) or "schemes" not in req:
                    report.error("E040", path, "must be an object with a 'schemes' map")
                    continue
                refs = req.get("schemes")
                if not isinstance(refs, dict) or not refs:
                    report.error("E040", f"{path}.schemes", "must be a non-empty object")
                    continue
                for ref in refs:
                    if ref not in schemes:
                        report.error(
                            "E041", f"{path}.schemes.{ref}",
                            "references an undefined security scheme "
                            f"({ref!r}); defined: {sorted(schemes)}",
                        )

    if not schemes and not requirements:
        report.warn("W035", "$.securitySchemes",
                    "no authentication declared; only acceptable for a public, "
                    "read-only or deliberately open agent")
    elif schemes and not requirements:
        report.warn("W036", "$.securityRequirements",
                    "schemes are declared but no requirement references them; "
                    "clients cannot tell which call needs which credential")


def _validate_skills(report: Report, card: dict) -> None:
    skills = card.get("skills")
    if skills is None:
        report.error("E050", "$.skills", "required")
        return
    if not isinstance(skills, list) or not skills:
        report.error("E050", "$.skills", "must be a non-empty array")
        return
    seen: set[str] = set()
    for idx, skill in enumerate(skills):
        path = f"$.skills[{idx}]"
        if not isinstance(skill, dict):
            report.error("E051", path, "must be an object")
            continue
        for required in ("id", "name", "description"):
            if not _is_str(skill.get(required)):
                report.error("E052", f"{path}.{required}", "required non-empty string")
        tags = skill.get("tags")
        if not isinstance(tags, list) or not tags:
            report.error("E053", f"{path}.tags",
                         "required; at least one tag for discovery/routing")
        elif not all(_is_str(t) for t in tags):
            report.error("E053", f"{path}.tags", "all tags must be non-empty strings")
        sid = skill.get("id")
        if _is_str(sid):
            if sid in seen:
                report.error("E054", f"{path}.id", f"duplicate skill id {sid!r}")
            seen.add(sid)
            if not re.match(r"^[a-zA-Z0-9._-]+$", sid):
                report.warn("W050", f"{path}.id",
                            "keep skill ids URL-safe and stable across releases")
        desc = skill.get("description")
        if _is_str(desc) and len(desc) < 20:
            report.warn("W051", f"{path}.description",
                        "too short to guide an LLM planner; say when to use and when not to")
        for mode_field in ("inputModes", "outputModes"):
            modes = skill.get(mode_field)
            if modes is not None and (not isinstance(modes, list) or not modes):
                report.error("E055", f"{path}.{mode_field}",
                             "when present, must be a non-empty array of media types")


def validate_card(card: Any, *, strict_tls: bool = True) -> Report:
    report = Report()
    if not isinstance(card, dict):
        report.error("E001", "$", "agent card must be a JSON object")
        return report

    for required in ("name", "description", "version"):
        if not _is_str(card.get(required)):
            report.error("E002", f"$.{required}", "required non-empty string")
    if _is_str(card.get("version")) and not SEMVER_RE.match(card["version"]):
        report.warn("W020", "$.version", "agent version is conventionally semver (MAJOR.MINOR.PATCH)")

    for legacy in LEGACY_FIELDS & set(card):
        report.warn("W021", f"$.{legacy}",
                    "v0.3 field removed or moved in v1.0; see the migration guide")

    capabilities = card.get("capabilities")
    if not isinstance(capabilities, dict):
        report.error("E010", "$.capabilities", "required object")
    else:
        for flag in ("streaming", "pushNotifications", "extendedAgentCard"):
            if flag in capabilities and not isinstance(capabilities[flag], bool):
                report.error("E011", f"$.capabilities.{flag}", "must be a boolean")
        ext = capabilities.get("extensions")
        if ext is not None:
            if not isinstance(ext, list):
                report.error("E012", "$.capabilities.extensions", "must be an array")
            else:
                for idx, item in enumerate(ext):
                    if not isinstance(item, dict) or not _is_str(item.get("uri")):
                        report.error("E013", f"$.capabilities.extensions[{idx}].uri",
                                     "required string URI")

    for modes_field in ("defaultInputModes", "defaultOutputModes"):
        modes = card.get(modes_field)
        if not isinstance(modes, list) or not modes:
            report.error("E015", f"$.{modes_field}", "required non-empty array of media types")
        elif not all(_is_str(m) for m in modes):
            report.error("E015", f"$.{modes_field}", "media types must be non-empty strings")

    provider = card.get("provider")
    if provider is not None:
        if not isinstance(provider, dict):
            report.error("E016", "$.provider", "must be an object")
        else:
            for required in ("organization", "url"):
                if required == "url":
                    _check_url(report, "$.provider.url", provider.get(required),
                               require_https=False)
                elif not _is_str(provider.get(required)):
                    report.error("E017", f"$.provider.{required}", "required")

    for url_field in ("documentationUrl", "iconUrl"):
        if url_field in card:
            _check_url(report, f"$.{url_field}", card.get(url_field), require_https=False)

    _validate_interfaces(report, card, require_https=strict_tls)
    _validate_skills(report, card)
    _validate_security(report, card)

    signatures = card.get("signatures")
    if signatures is not None:
        if not isinstance(signatures, list):
            report.error("E060", "$.signatures", "must be an array")
        else:
            for idx, sig in enumerate(signatures):
                if not isinstance(sig, dict) or not _is_str(sig.get("protected")) \
                        or not _is_str(sig.get("signature")):
                    report.error("E061", f"$.signatures[{idx}]",
                                 "needs base64url 'protected' and 'signature'")

    _walk_for_secrets(report, card)
    return report


# --------------------------------------------------------------------------- #
# Self-test
# --------------------------------------------------------------------------- #

def _base_card() -> dict:
    return {
        "name": "Test Agent",
        "description": "A card used by the validator self-test.",
        "version": "1.0.0",
        "supportedInterfaces": [
            {
                "url": "https://agents.example.com/a2a/v1/jsonrpc/",
                "protocolBinding": "JSONRPC",
                "protocolVersion": "1.0",
            }
        ],
        "capabilities": {"streaming": True, "pushNotifications": False},
        "securitySchemes": {
            "bearer": {"httpAuthSecurityScheme": {"scheme": "Bearer", "bearerFormat": "JWT"}}
        },
        "securityRequirements": [{"schemes": {"bearer": {"list": []}}}],
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
        "skills": [
            {
                "id": "echo",
                "name": "Echo",
                "description": "Echoes the caller's text back unchanged. Use for connectivity tests.",
                "tags": ["echo", "diagnostics"],
            }
        ],
    }


def _mutate(fn) -> dict:
    card = _base_card()
    fn(card)
    return card


def run_self_test() -> int:
    cases: list[tuple[str, dict, bool, str | None]] = [
        ("valid card", _base_card(), True, None),
        ("missing name", _mutate(lambda c: c.pop("name")), False, "E002"),
        ("missing supportedInterfaces",
         _mutate(lambda c: c.pop("supportedInterfaces")), False, "E003"),
        ("legacy v0.3 url field",
         _mutate(lambda c: c.__setitem__("url", "https://x.example.com")), True, "W021"),
        ("unknown protocol binding",
         _mutate(lambda c: c["supportedInterfaces"][0].__setitem__(
             "protocolBinding", "WEBSOCKET")), False, "E005"),
        ("missing protocolVersion",
         _mutate(lambda c: c["supportedInterfaces"][0].pop("protocolVersion")), False, "E006"),
        ("patch version in protocolVersion",
         _mutate(lambda c: c["supportedInterfaces"][0].__setitem__(
             "protocolVersion", "1.0.1")), False, "E006"),
        ("http interface",
         _mutate(lambda c: c["supportedInterfaces"][0].__setitem__(
             "url", "http://agents.example.com/a2a")), False, "E021"),
        ("undefined security scheme reference",
         _mutate(lambda c: c["securityRequirements"][0]["schemes"].__setitem__(
             "oauth", {"list": []})), False, "E041"),
        ("two scheme kinds in one object",
         _mutate(lambda c: c["securitySchemes"]["bearer"].__setitem__(
             "apiKeySecurityScheme", {"location": "header", "name": "X-Key"})), False, "E032"),
        ("bad apiKey location",
         _mutate(lambda c: c["securitySchemes"].__setitem__(
             "key", {"apiKeySecurityScheme": {"location": "body", "name": "k"}})), False, "E034"),
        ("oauth2 without flows",
         _mutate(lambda c: c["securitySchemes"].__setitem__(
             "oauth", {"oauth2SecurityScheme": {}})), False, "E037"),
        ("skill without tags",
         _mutate(lambda c: c["skills"][0].pop("tags")), False, "E053"),
        ("duplicate skill ids",
         _mutate(lambda c: c["skills"].append(dict(c["skills"][0]))), False, "E054"),
        ("inline secret in card",
         _mutate(lambda c: c["securitySchemes"]["bearer"].__setitem__(
             "token", "sk-live-abc123")), True, "W030"),
        ("duplicate interface",
         _mutate(lambda c: c["supportedInterfaces"].append(
             dict(c["supportedInterfaces"][0]))), False, "E008"),
        ("no security at all",
         _mutate(lambda c: (c.pop("securitySchemes"), c.pop("securityRequirements"))), True, "W035"),
        ("not an object", [1, 2, 3], False, "E001"),
    ]

    failures = 0
    for label, card, expect_ok, expect_code in cases:
        report = validate_card(card)
        ok = report.ok == expect_ok
        codes = [c for c, _, _ in report.errors + report.warnings]
        if expect_code:
            ok = ok and expect_code in codes
        status = "PASS" if ok else "FAIL"
        if not ok:
            failures += 1
            detail = f"errors={report.errors} warnings={report.warnings}"
        else:
            detail = f"ok={report.ok} codes={sorted(set(codes))}"
        print(f"[{status}] {label}: {detail}")

    total = len(cases)
    print(f"\nSelf-test: {total - failures}/{total} passed")
    return 1 if failures else 0


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _load(source: str) -> Any:
    if source.startswith(("http://", "https://")):
        import urllib.request

        req = urllib.request.Request(source, headers={
            "Accept": "application/json",
            "User-Agent": "a2a-agent-card-validator/1.0",
        })
        with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
            return json.loads(resp.read().decode("utf-8"))
    with open(source, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate an A2A v1.0 agent card.",
        epilog="Exit 0 valid, 1 invalid, 2 usage/IO error.",
    )
    parser.add_argument("card", nargs="?", help="path or URL to agent-card.json")
    parser.add_argument("--json", action="store_true", dest="as_json",
                        help="machine-readable report")
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings as failures")
    parser.add_argument("--allow-http", action="store_true",
                        help="permit plaintext http interfaces (local development)")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        return run_self_test()
    if not args.card:
        parser.print_usage(sys.stderr)
        print("error: card path or --self-test required", file=sys.stderr)
        return 2

    try:
        card = _load(args.card)
    except (OSError, ValueError) as exc:
        print(f"error: could not load {args.card}: {exc}", file=sys.stderr)
        return 2

    report = validate_card(card, strict_tls=not args.allow_http)
    failed = not report.ok or (args.strict and bool(report.warnings))

    if args.as_json:
        print(json.dumps({
            "source": args.card,
            "valid": not failed,
            "errors": [{"code": c, "path": p, "message": m} for c, p, m in report.errors],
            "warnings": [{"code": c, "path": p, "message": m} for c, p, m in report.warnings],
        }, indent=2))
    else:
        print(f"Agent card: {args.card}")
        for code, path, msg in report.errors:
            print(f"  ERROR   {code}  {path}: {msg}")
        for code, path, msg in report.warnings:
            print(f"  WARNING {code}  {path}: {msg}")
        verdict = "INVALID" if failed else "VALID"
        print(f"\n{verdict} — {len(report.errors)} error(s), "
              f"{len(report.warnings)} warning(s)")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
