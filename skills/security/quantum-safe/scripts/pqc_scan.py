#!/usr/bin/env python3
"""Heuristic post-quantum readiness scanner (inventory skeleton).

Walks a repository and reports places that use classical asymmetric crypto,
weak symmetric/hash primitives, classical TLS/SSH configuration, and classical
JWT algorithms. This is an INVENTORY AID, not a proof of runtime posture: it
does not follow data flow, resolve dependency versions, or observe what is
actually negotiated on the wire. Confirm every high finding by reading the code.

Usage:
    python3 pqc_scan.py .                     # text summary
    python3 pqc_scan.py . --format json       # machine-readable findings
    python3 pqc_scan.py . --format json --out inventory.json
    python3 pqc_scan.py . --fail-on high      # CI gate: exit 1 if any >= high
    python3 pqc_scan.py . --include '\\.(py|go|java)$'
    python3 pqc_scan.py . --exclude node_modules,dist

Finding shape:
    {file, line, column, algorithm, purpose, severity, rule, snippet}

Severities: critical | high | medium | low
Exit codes: 0 ok, 1 findings at/above --fail-on threshold, 2 usage/IO error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "dist", "build", "target",
    ".venv", "venv", "__pycache__", ".mypy_cache", ".pytest_cache", ".idea",
    ".gradle", ".next", "coverage", ".terraform", "bower_components",
}

TEXT_SUFFIXES = {
    ".py", ".pyi", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs",
    ".java", ".kt", ".kts", ".scala", ".rb", ".php", ".cs", ".c", ".h", ".cc",
    ".cpp", ".hpp", ".m", ".mm", ".swift", ".sh", ".bash", ".zsh", ".ps1",
    ".yaml", ".yml", ".toml", ".json", ".conf", ".config", ".ini", ".cnf",
    ".tf", ".tfvars", ".xml", ".properties", ".env", ".gradle", ".sbt",
    ".dockerfile",
}

# Files whose names carry no useful suffix but are still configuration/code.
NAMED_FILES = {
    "dockerfile", "makefile", "sshd_config", "ssh_config", "nginx.conf",
    "httpd.conf", "apache2.conf", "my.cnf", "redis.conf", "pg_hba.conf",
    "config", "crontab", "procfile", "gemfile", "rakefile", "jenkinsfile",
}

CONFIG_SUFFIXES = {
    ".yaml", ".yml", ".toml", ".ini", ".conf", ".config", ".cnf", ".properties",
    ".env", ".xml", ".tf", ".tfvars", ".gradle", ".sbt",
}
CONFIG_NAMES = {
    "sshd_config", "ssh_config", "nginx.conf", "httpd.conf", "apache2.conf",
    "my.cnf", "redis.conf", "pg_hba.conf", ".env", "config",
}

SEVERITY_ORDER = {"low": 1, "medium": 2, "high": 3, "critical": 4}

# A line that already names a PQC/hybrid primitive is not a classical-crypto
# finding; only the "already configured" rule should fire on it.
PQC_MARKER = re.compile(r"(mlkem|ml-kem|ml_dsa|ml-dsa|slh-dsa|slh_dsa)", re.I)


@dataclass
class Rule:
    id: str
    pattern: re.Pattern
    algorithm: str
    purpose: str
    severity: str
    note: str = ""
    kinds: tuple[str, ...] = ("code", "config")   # where the rule is meaningful


# Ordered roughly by how sure we are that the match is real security-relevant crypto.
RULES: list[Rule] = [
    # --- Asymmetric: key exchange -------------------------------------------------
    Rule("kex-x25519", re.compile(r"\b(x25519|X25519|curve25519|Curve25519)\b"),
         "X25519", "key_exchange", "high",
         "Classical ECDH; migrate to hybrid X25519MLKEM768"),
    Rule("kex-ecdh", re.compile(r"\b(ecdh|ECDH|ECDHE|Ecdh|KeyAgreement)\b"),
         "ECDH", "key_exchange", "high"),
    Rule("kex-dh", re.compile(r"\b(DiffieHellman|DHParameterSpec|dhparam|DH_generate|"
                              r"diffie[-_]hellman|DiffieHellman)\b"),
         "DH", "key_exchange", "high"),
    Rule("kex-rsa", re.compile(r"\b(RSA_generate_key|RSA_generate_key_ex|rsa\.generate_private_key|"
                               r"RSACryptoServiceProvider|RsaKeyGenParameterSpec|RSAKeyPairGenerator|"
                               r"GenerateKeyPair\(.*RSA|RSA\.generate)\b"),
         "RSA", "key_exchange", "high",
         "RSA key exchange is deprecated; use hybrid ML-KEM"),

    # --- Asymmetric: signatures ---------------------------------------------------
    Rule("sig-rsa-keygen", re.compile(r"\b(RSA|rsa)\b\s*[\.\(\)]?\s*[\(\[]?\s*(1024|2048|3072|4096)"),
         "RSA", "signature", "high"),
    Rule("sig-ecdsa", re.compile(r"\b(ecdsa|ECDSA|ECDSASignature|ECDsa|secp256r1|secp384r1|"
                                 r"prime256v1)\b"),
         "ECDSA", "signature", "high",
         kinds=("code",)),
    Rule("sig-ed25519", re.compile(r"\b(ed25519|Ed25519|ED25519)\b"),
         "Ed25519", "signature", "medium",
         "Classical signature; migrate to ML-DSA (hybrid during transition)"),
    Rule("sig-dsa", re.compile(r"\b(DSA|dsa|DSAKeyPairGenerator|DsaKeyGenParameterSpec)\b"),
         "DSA", "signature", "critical", "DSA is deprecated outright"),
    Rule("sig-sha1", re.compile(r"\b(sha1|SHA1|SHA-1|sha1WithRSA|SHA1withRSA|sha1WithECDSA)\b"),
         "SHA-1", "hashing", "high"),
    Rule("sig-md5", re.compile(r"\b(md5|MD5|MD5withRSA|md5sum)\b"),
         "MD5", "hashing", "high"),
    Rule("sig-md5-password", re.compile(r"\b(password|passwd|pwd).{0,40}(md5|MD5)\b", re.I),
         "MD5", "password_storage", "critical", "Password storage must use Argon2id/bcrypt/PBKDF2"),

    # --- Symmetric ----------------------------------------------------------------
    Rule("sym-aes128", re.compile(r"\b(aes[-_]?128|AES-128|aes128|Aes128|MODE_AES_128)\b", re.I),
         "AES-128", "encryption", "medium",
         "Prefer AES-256 for new data"),
    Rule("sym-des", re.compile(r"\b(des|DES|tripledes|3des|3DES|DESede|des-ede3|blowfish|Blowfish|rc4|RC4|ARC4)\b"),
         "3DES/RC4", "encryption", "critical"),
    Rule("sym-ecb", re.compile(r"\b(MODE_ECB|ECB|AES/ECB|aes-256-ecb|aes-128-ecb)\b"),
         "AES-ECB", "encryption", "critical", "ECB leaks structure; use AEAD (GCM/Poly1305)"),
    Rule("sym-gcm", re.compile(r"\b(aes[-_]?256[-_]gcm|AES-256-GCM|AES/GCM|aes256gcm)\b", re.I),
         "AES-256-GCM", "encryption", "low", "QT-safe when keys are wrapped with ML-KEM"),

    # --- Insecure helpers ---------------------------------------------------------
    Rule("rand-weak", re.compile(r"\b(Math\.random|random\.random\(\)|random\.randint|rand\(\))"),
         "non-CSPRNG", "randomness", "high", "Use a CSPRNG for anything security-relevant"),
    Rule("tls-verify-off", re.compile(r"(InsecureSkipVerify\s*[:=]\s*true|verify\s*=\s*False|"
                                      r"rejectUnauthorized\s*:\s*false|CERT_NONE|check_hostname\s*=\s*False)"),
         "TLS-verification-disabled", "transport", "critical"),

    # --- Configuration: TLS -------------------------------------------------------
    Rule("cfg-tls10", re.compile(r"(TLSv1\.0|TLSv1_0|TLSv1(?!\.?[23])|SSLv3|sslv3)"),
         "TLS 1.0/1.1", "configuration", "high", "Require TLS 1.3",
         kinds=("config", "code")),
    Rule("cfg-ecdh-curve", re.compile(r"^\s*(ssl_ecdh_curve|ssl_ecdh_curve\s*=)\s*.+", re.I),
         "ECDH curve list", "configuration", "medium",
         "Put X25519MLKEM768 first in the curve list"),
    Rule("cfg-ciphers", re.compile(r"^\s*(ssl_ciphers|ciphers?)\s+.*"
                                   r"(CBC|3DES|RC4|NULL|EXPORT|SHA1|AES128|aes-128)", re.I),
         "weak cipher suite list", "configuration", "medium",
         "Remove CBC/3DES/RC4/AES-128 suites; keep AEAD TLS 1.3 suites only",
         kinds=("config",)),

    # --- Configuration: SSH -------------------------------------------------------
    Rule("cfg-ssh-kex", re.compile(r"^\s*KexAlgorithms\s+(.+)$", re.I),
         "SSH KEX list", "configuration", "medium",
         "Add mlkem768x25519-sha256 ahead of curve25519-sha256",
         kinds=("config",)),
    Rule("cfg-ssh-hostkey", re.compile(r"^\s*HostKeyAlgorithms\s+(.+)$", re.I),
         "SSH host key list", "configuration", "medium",
         kinds=("config",)),
    Rule("cfg-pqc-ok", re.compile(r"(mlkem768x25519-sha256|X25519MLKEM768|ML-DSA|ML-KEM)",
                                 re.I),
         "PQC already configured", "configuration", "low",
         "Post-quantum/hybrid primitive present — verify it is actually negotiated"),

    # --- Tokens -------------------------------------------------------------------
    Rule("jwt-rs", re.compile(r"""["']?alg(?:orithm)?["']?\s*[:=]\s*["'](RS256|RS384|RS512|PS256|ES256|ES384|HS256)["']"""),
         "JWT classical alg", "token", "high", "Move to ML-DSA-65; allowlist alg server-side"),
    Rule("jwt-none", re.compile(r"""["']?alg(?:orithm)?["']?\s*[:=]\s*["']none["']"""),
         "JWT alg=none", "token", "critical"),
    Rule("jwt-lib", re.compile(r"\b(jsonwebtoken|jose|jwt\.encode|jwt\.decode|pyjwt|nimbus)\b"),
         "JWT library", "token", "low", "Check whether the version can emit ML-DSA"),
]


@dataclass
class Finding:
    file: str
    line: int
    column: int
    algorithm: str
    purpose: str
    severity: str
    rule: str
    snippet: str


def _suffix_ok(path: Path, include: re.Pattern | None) -> bool:
    name = path.name.lower()
    if include is not None:
        return bool(include.search(str(path)))
    return (
        path.suffix.lower() in TEXT_SUFFIXES
        or name in NAMED_FILES
        or name.startswith("dockerfile")
    )


def file_kind(path: Path) -> str:
    """Classify a file as configuration or source code (drives rule applicability)."""
    name = path.name.lower()
    if path.suffix.lower() in CONFIG_SUFFIXES or name in CONFIG_NAMES:
        return "config"
    return "code"


def iter_files(root: Path, include: re.Pattern | None, exclude: set[str]):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and d not in exclude
            and (not d.startswith(".") or d == ".github")
        )
        for fname in sorted(filenames):
            path = Path(dirpath) / fname
            if not _suffix_ok(path, include):
                continue
            try:
                if path.stat().st_size > 2_000_000:
                    continue
            except OSError:
                continue
            yield path


def scan_file(path: Path, root: Path, max_line: int = 400) -> list[Finding]:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    findings: list[Finding] = []
    rel = str(path.relative_to(root))
    kind = file_kind(path)
    applicable = [r for r in RULES if kind in r.kinds]
    for lineno, line in enumerate(text.splitlines(), start=1):
        if len(line) > max_line:
            line = line[:max_line]
        stripped = line.strip()
        if not stripped:
            continue
        has_pqc = bool(PQC_MARKER.search(line))
        for rule in applicable:
            if has_pqc and rule.id != "cfg-pqc-ok":
                continue
            m = rule.pattern.search(line)
            if not m:
                continue
            findings.append(Finding(
                file=rel,
                line=lineno,
                column=m.start() + 1,
                algorithm=rule.algorithm,
                purpose=rule.purpose,
                severity=rule.severity,
                rule=rule.id,
                snippet=stripped[:160],
            ))
    return findings


def dedupe(findings: list[Finding]) -> list[Finding]:
    """Collapse duplicate rule hits on the same line, keep the highest severity."""
    best: dict[tuple[str, int, str], Finding] = {}
    for f in findings:
        key = (f.file, f.line, f.rule)
        cur = best.get(key)
        if cur is None or SEVERITY_ORDER[f.severity] > SEVERITY_ORDER[cur.severity]:
            best[key] = f
    return sorted(best.values(), key=lambda f: (f.file, f.line, f.rule))


def summarize(findings: list[Finding]) -> dict:
    by_sev = {s: 0 for s in SEVERITY_ORDER}
    by_purpose: dict[str, int] = {}
    by_alg: dict[str, int] = {}
    for f in findings:
        by_sev[f.severity] += 1
        by_purpose[f.purpose] = by_purpose.get(f.purpose, 0) + 1
        by_alg[f.algorithm] = by_alg.get(f.algorithm, 0) + 1
    return {
        "total": len(findings),
        "by_severity": by_sev,
        "by_purpose": dict(sorted(by_purpose.items(), key=lambda kv: -kv[1])),
        "by_algorithm": dict(sorted(by_alg.items(), key=lambda kv: -kv[1])),
    }


RULE_NOTES = {r.id: r.note for r in RULES if r.note}

PURPOSE_HINT = {
    "key_exchange": "Migrate to hybrid ML-KEM (X25519MLKEM768).",
    "signature": "Migrate to ML-DSA-65 / SLH-DSA; co-sign during transition.",
    "hashing": "Replace with SHA-256/384/512 or SHA-3.",
    "password_storage": "Use Argon2id (or bcrypt/scrypt); never MD5/SHA-1.",
    "encryption": "Use AES-256-GCM or ChaCha20-Poly1305; wrap keys with ML-KEM.",
    "token": "Move JWT to ML-DSA-65 and allowlist alg server-side.",
    "configuration": "Update the service config and verify with the negotiation command.",
    "transport": "Never disable verification; fix the trust store instead.",
    "randomness": "Use the platform CSPRNG.",
}


def render_text(findings: list[Finding], summary: dict, root: Path) -> str:
    lines = [f"PQC inventory: {root}", ""]
    lines.append(
        "Findings: {total}  (critical {critical}, high {high}, medium {medium}, low {low})".format(
            **summary["by_severity"], total=summary["total"]
        )
    )
    lines.append("")
    if summary["by_algorithm"]:
        lines.append("By algorithm: " + ", ".join(
            f"{k}={v}" for k, v in summary["by_algorithm"].items()
        ))
        lines.append("")
    if not findings:
        lines.append("No classical-crypto patterns detected. Still verify runtime negotiation,")
        lines.append("dependency versions, certificates, and stored data by hand.")
        return "\n".join(lines)

    current = None
    for f in findings:
        if f.file != current:
            current = f.file
            lines.append(f"\n{f.file}")
        lines.append(
            f"  {f.line:>5}:{f.column:<3} [{f.severity.upper():<8}] {f.algorithm} "
            f"({f.purpose}) — {f.snippet}"
        )
        hint = RULE_NOTES.get(f.rule) or PURPOSE_HINT.get(f.purpose)
        if hint:
            lines.append(f"          → {hint}")
    lines.append("")
    lines.append("Next: confirm every critical/high item by reading the code, then plan")
    lines.append("migration waves by exposure × data lifetime (see SKILL.md, Step 2).")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Heuristic post-quantum readiness scanner (inventory skeleton)."
    )
    ap.add_argument("path", nargs="?", default=".", help="repo or directory to scan")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--out", help="write findings to this file instead of stdout")
    ap.add_argument("--include", help="regex; only scan files whose path matches")
    ap.add_argument("--exclude", default="", help="comma-separated dir names to skip")
    ap.add_argument("--fail-on", choices=("low", "medium", "high", "critical"),
                    help="exit 1 if any finding at or above this severity exists")
    args = ap.parse_args(argv)

    root = Path(args.path).expanduser()
    if not root.exists():
        print(f"error: no such path: {root}", file=sys.stderr)
        return 2
    root = root.resolve()

    include = re.compile(args.include) if args.include else None
    exclude = {e.strip() for e in args.exclude.split(",") if e.strip()}

    findings: list[Finding] = []
    for path in iter_files(root, include, exclude):
        findings.extend(scan_file(path, root))
    findings = dedupe(findings)
    summary = summarize(findings)

    if args.format == "json":
        payload = json.dumps(
            {
                "tool": "pqc_scan",
                "version": "1.0.0",
                "root": str(root),
                "summary": summary,
                "findings": [asdict(f) for f in findings],
                "notes": [
                    "Heuristic inventory only.",
                    "Confirm findings by reading code; verify runtime negotiation separately.",
                ],
            },
            indent=2,
        )
    else:
        payload = render_text(findings, summary, root)

    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
        print(f"wrote {len(findings)} finding(s) to {args.out}")
    else:
        print(payload)

    if args.fail_on:
        threshold = SEVERITY_ORDER[args.fail_on]
        worst = max((SEVERITY_ORDER[f.severity] for f in findings), default=0)
        if worst >= threshold:
            print(
                f"gate: {summary['total']} finding(s) at or above '{args.fail_on}'",
                file=sys.stderr,
            )
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
