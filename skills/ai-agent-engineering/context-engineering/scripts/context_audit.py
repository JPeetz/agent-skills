#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""context_audit.py -- audit a skills / CLAUDE.md tree for context-engineering rot.

Walks a directory and reports:

  1. DUPLICATE INSTRUCTIONS  - the same (or near-same) instruction line living in
     more than one file. Every fact should have one canonical home; copies drift.
  2. VOLATILE PREFIX         - volatile text (dates, model names, prices, token
     counts, timestamps) in the cacheable prefix of a prompt or project
     instruction file. Volatile-first ordering turns every request into a
     prompt-cache miss.
  3. BODY TOO LARGE          - a SKILL.md rendered body over the token threshold
     (default 5000). Reference docs have no standing cap: they are L2, loaded
     on demand.
  4. CLAUDE.md TOO FAT       - project instruction file over its budget (default
     1500 rendered tokens); loaded on every turn, so size is standing cost.

Stdlib only. Read-only. Exit code: 0 clean, 1 findings (or --strict), 2 usage.

Usage:
  python3 context_audit.py --root ./skills
  python3 context_audit.py --root . --json
  python3 context_audit.py --root . --body-tokens 4000 --claude-tokens 1200
  python3 context_audit.py --self-test
"""

from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "1.0.0"

DEFAULT_BODY_TOKENS = 5000
DEFAULT_CLAUDE_TOKENS = 1500
# Instruction-file names checked for the "gotchas-only, small" rule.
PROJECT_INSTRUCTION_NAMES = {
    "claude.md",
    "agents.md",
    ".cursorrules",
    "copilot-instructions.md",
    ".windsurfrules",
    "gemini.md",
}

# Prompt-like files get the volatile-prefix check (their head is a cacheable
# prefix). Skills and reference docs are loaded instructions/docs, not cached
# prompt prefixes, so a year or token count in their prose is not a cache bug.
PROMPT_FILE_NAMES = {
    "prompt.md", "system.md", "system_prompt.md", "instructions.md",
    "persona.md", "developer.md",
}
PROMPT_DIR_NAMES = {"prompt", "prompts"}


# ---------------------------------------------------------------------------
# Token estimation
# ---------------------------------------------------------------------------
# Rendered-token estimate: ~4 characters per token for English prose. We strip
# YAML frontmatter (not rendered as instructions) and code fences are counted at
# a slightly denser ratio because code tokenizes heavier. The estimate is a
# budget heuristic, not a tokenizer; it is intentionally monotonic and cheap.

FRONTMATTER_RE = re.compile(r"\A---\s*\n.*?\n---\s*\n", re.S)
CODE_FENCE_RE = re.compile(r"```.*?```", re.S)


def estimate_tokens(text: str) -> int:
    """Approximate rendered tokens for prose + code mixed text."""
    if not text:
        return 0
    code_chars = sum(len(m.group(0)) for m in CODE_FENCE_RE.finditer(text))
    prose_chars = len(text) - code_chars
    # ~4 chars/token prose, ~3.2 chars/token code.
    return int(math.ceil(prose_chars / 4.0 + code_chars / 3.2))


def split_frontmatter(text: str) -> Tuple[str, str]:
    """Return (frontmatter_block, body)."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        return "", text
    return m.group(0), text[m.end():]


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist",
             "build", ".next", "target", ".mypy_cache", ".pytest_cache"}


def discover_files(root: str) -> List[str]:
    """Markdown instruction files under root, excluding vendored/build dirs."""
    out: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if not fn.lower().endswith((".md", ".mdc")):
                continue
            if fn.lower() in PROJECT_INSTRUCTION_NAMES or fn.lower().endswith(".md"):
                out.append(os.path.join(dirpath, fn))
    out.sort()
    return out


def is_project_instruction(path: str) -> bool:
    return os.path.basename(path).lower() in PROJECT_INSTRUCTION_NAMES


def is_prompt_file(path: str) -> bool:
    base = os.path.basename(path).lower()
    if base in PROMPT_FILE_NAMES:
        return True
    parts = {p.lower() for p in os.path.dirname(path).split(os.sep)}
    return bool(parts & PROMPT_DIR_NAMES)


def is_skill_body(path: str) -> bool:
    return os.path.basename(path).lower() == "skill.md"


# ---------------------------------------------------------------------------
# Instruction-line extraction (for duplicate detection)
# ---------------------------------------------------------------------------

# Lines that are structural rather than instructions: headings, table rows,
# bullets that are just links, code fences, rules, HTML comments.
_NON_PROSE_PREFIXES = ("#", "|", "```", "---", "===", ">", "<", "![", "[!", ":::")
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s")


def _normalize_line(line: str) -> str:
    s = line.strip().lower()
    s = re.sub(r"[`*_]", "", s)          # strip inline markdown emphasis/code
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[.,;:!?)\]}]+$", "", s)  # trailing punctuation
    return s


def extract_instructions(text: str) -> List[str]:
    """Prose lines long enough to be an instruction, normalized."""
    _, body = split_frontmatter(text)
    # Drop fenced code blocks: code is not a duplicated 'instruction'.
    body = CODE_FENCE_RE.sub("\n", body)
    lines: List[str] = []
    for raw in body.splitlines():
        s = raw.strip()
        if not s or _HEADING_RE.match(s):
            continue
        if s.startswith(_NON_PROSE_PREFIXES):
            continue
        norm = _normalize_line(s)
        words = norm.split()
        # Only substantive prose sentences count as instructions.
        if len(words) < 10 or len(norm) < 55:
            continue
        lines.append(norm)
    return lines


def _fingerprint(norm: str, n: int = 12) -> str:
    return " ".join(norm.split()[:n])


# ---------------------------------------------------------------------------
# Volatile-prefix detection
# ---------------------------------------------------------------------------

VOLATILE_PATTERNS: List[Tuple[str, re.Pattern]] = [
    ("iso_date", re.compile(r"\b20\d{2}-\d{2}-\d{2}\b")),
    ("calendar_year", re.compile(r"\b(?:19|20)\d{2}\b")),
    ("today_phrase", re.compile(r"\b(today|current date|as of|right now|this week|this month)\b", re.I)),
    ("model_name", re.compile(r"\b(?:gpt-[0-9][\w.-]*|claude-[0-9][\w.-]*|gemini-[0-9][\w.-]*|llama-[0-9][\w.-]*|o[34](?:-mini)?|deepseek-[\w.-]+)\b", re.I)),
    ("price", re.compile(r"\$\s?\d+(?:[.,]\d+)?(?:\s?/\s?\d+\s?[mk])?")),
    ("token_count", re.compile(r"\b\d{2,3}\s?[kK]\s?(?:token|context|window)s?\b|\b\d{3,}\s?tok", re.I)),
    ("clock_time", re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\s?(?:am|pm|utc|gmt)?\b", re.I)),
    ("version_pin", re.compile(r"\bv\d+\.\d+(?:\.\d+)?\b")),
    ("uuid_or_hash", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|\b[0-9a-f]{40,64}\b", re.I)),
]

CACHE_BREAK_RE = re.compile(r"(cache[\s_-]?break|cache_control|end[\s_-]?prefix|stable[\s_-]?prefix[\s_-]?end)", re.I)


def find_volatile_prefix(text: str, prefix_lines: int = 50) -> List[Dict[str, Any]]:
    """Scan the cacheable prefix for volatile tokens.

    The prefix ends at an explicit cache-break marker if present, else at
    `prefix_lines` non-frontmatter lines or the whole body if shorter.
    """
    fm, body = split_frontmatter(text)
    lines = body.splitlines()
    limit = len(lines)
    for i, ln in enumerate(lines):
        if CACHE_BREAK_RE.search(ln):
            limit = i
            break
    else:
        limit = min(limit, prefix_lines)

    hits: List[Dict[str, Any]] = []
    for i in range(limit):
        line = lines[i]
        if not line.strip():
            continue
        for name, pat in VOLATILE_PATTERNS:
            for m in pat.finditer(line):
                hit = {
                    "kind": name,
                    "match": m.group(0),
                    "line": i + 1,
                    "text": line.strip()[:120],
                }
                # Skip the skill's own semantic version head noise only if it is
                # in frontmatter (not in body) -- frontmatter is stripped anyway.
                hits.append(hit)
    return hits


# ---------------------------------------------------------------------------
# Audit model
# ---------------------------------------------------------------------------

@dataclass
class FileReport:
    path: str
    rel: str
    rendered_tokens: int
    body_tokens: int
    lines: int
    is_project_instruction: bool
    findings: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class AuditResult:
    root: str
    files: List[FileReport] = field(default_factory=list)
    duplicates: List[Dict[str, Any]] = field(default_factory=list)
    counts: Dict[str, int] = field(default_factory=dict)

    @property
    def total_findings(self) -> int:
        return len(self.duplicates) + sum(len(f.findings) for f in self.files)


def audit_tree(root: str, body_tokens: int = DEFAULT_BODY_TOKENS,
               claude_tokens: int = DEFAULT_CLAUDE_TOKENS,
               prefix_lines: int = 50) -> AuditResult:
    if not os.path.isdir(root):
        raise NotADirectoryError(root)

    paths = discover_files(root)
    result = AuditResult(root=os.path.abspath(root))

    # --- per-file checks -------------------------------------------------
    # norm_line -> list[(rel, lineno)]
    occurrences: Dict[str, List[Tuple[str, int]]] = {}
    fingerprints: Dict[str, List[Tuple[str, int, str]]] = {}

    for path in paths:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as e:  # pragma: no cover - unreadable file
            continue

        fm, body = split_frontmatter(text)
        body_tok = estimate_tokens(body)
        rendered_tok = estimate_tokens(text)  # frontmatter counted lightly
        rel = os.path.relpath(path, root)
        pi = is_project_instruction(path)
        report = FileReport(
            path=path, rel=rel,
            rendered_tokens=rendered_tok, body_tokens=body_tok,
            lines=len(text.splitlines()), is_project_instruction=pi,
        )

        # 3/4: size thresholds (skill bodies and project instruction files only;
        # reference docs are L2 on-demand and have no standing size cap)
        if pi:
            if body_tok > claude_tokens:
                report.findings.append({
                    "code": "CLAUDE_TOO_FAT",
                    "detail": f"{body_tok} rendered tokens > {claude_tokens} "
                              f"limit ({body_tok - claude_tokens} over)",
                    "tokens": body_tok, "limit": claude_tokens,
                })
        elif is_skill_body(path) and body_tok > body_tokens:
            report.findings.append({
                "code": "BODY_TOO_LARGE",
                "detail": f"{body_tok} rendered tokens > {body_tokens} limit "
                          f"({body_tok - body_tokens} over)",
                "tokens": body_tok, "limit": body_tokens,
            })

        # 2: volatile prefix (prompt-like heads only)
        vol = find_volatile_prefix(text, prefix_lines=prefix_lines) \
            if (pi or is_prompt_file(path)) else []
        if vol:
            kinds = sorted({h["kind"] for h in vol})
            report.findings.append({
                "code": "VOLATILE_PREFIX",
                "detail": f"{len(vol)} volatile token(s) in cacheable prefix: "
                          f"{', '.join(kinds)}",
                "hits": vol[:8],
            })

        # collect instruction lines for duplicate pass
        for ln_no, ln in enumerate(body.splitlines(), start=1):
            norm = _normalize_line(ln)
            words = norm.split()
            if (not norm or _HEADING_RE.match(ln.strip())
                    or ln.strip().startswith(_NON_PROSE_PREFIXES)
                    or len(words) < 10 or len(norm) < 55):
                continue
            # ignore the file's own repeated identical line? no: duplicates
            # within a file are still drift.
            occurrences.setdefault(norm, []).append((rel, ln_no))
            fp = _fingerprint(norm)
            fingerprints.setdefault(fp, []).append((rel, ln_no, norm))

        result.files.append(report)

    # --- 1: duplicate instructions --------------------------------------
    seen_pairs = set()
    for norm, locs in occurrences.items():
        files_involved = sorted({r for r, _ in locs})
        if len(files_involved) < 2 and len(locs) < 2:
            continue
        # exact duplicates across >=2 files, or repeated within one file
        if len(files_involved) >= 2:
            key = ("exact", norm)
            if key in seen_pairs:
                continue
            seen_pairs.add(key)
            result.duplicates.append({
                "kind": "exact",
                "text": norm[:160],
                "locations": [{"file": r, "line": l} for r, l in locs][:10],
                "files": files_involved,
            })

    # near-duplicates: same 12-word leading fingerprint in >=2 files, but not
    # already exact-duplicated.
    exact_texts = {d["text"] for d in result.duplicates}
    for fp, entries in fingerprints.items():
        files_involved = sorted({r for r, _, _ in entries})
        if len(files_involved) < 2:
            continue
        texts = {n[:160] for _, _, n in entries}
        if len(texts) == 1 and next(iter(texts)) in exact_texts:
            continue  # already reported as exact
        result.duplicates.append({
            "kind": "near",
            "text": fp + " ...",
            "locations": [{"file": r, "line": l} for r, l, _ in entries][:10],
            "files": files_involved,
        })

    # sort stable + deterministic
    result.duplicates.sort(key=lambda d: (d["kind"], d["text"]))
    result.files.sort(key=lambda f: f.rel)

    result.counts = {
        "files": len(result.files),
        "duplicate_groups": len(result.duplicates),
        "body_too_large": sum(1 for f in result.files for x in f.findings if x["code"] == "BODY_TOO_LARGE"),
        "claude_too_fat": sum(1 for f in result.files for x in f.findings if x["code"] == "CLAUDE_TOO_FAT"),
        "volatile_prefix": sum(1 for f in result.files for x in f.findings if x["code"] == "VOLATILE_PREFIX"),
    }
    result.counts["total_findings"] = result.total_findings
    return result


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------

def render_text(result: AuditResult) -> str:
    out: List[str] = []
    out.append(f"context_audit v{VERSION}")
    out.append(f"root: {result.root}")
    c = result.counts
    out.append(f"files: {c['files']}  findings: {c['total_findings']}  "
               f"(duplicates={c['duplicate_groups']}, "
               f"body>limit={c['body_too_large']}, "
               f"claude>limit={c['claude_too_fat']}, "
               f"volatile={c['volatile_prefix']})")
    out.append("")

    if result.duplicates:
        out.append("== DUPLICATE INSTRUCTIONS ==")
        for d in result.duplicates:
            out.append(f"[{d['kind']}] {d['text']}")
            for loc in d["locations"]:
                out.append(f"    {loc['file']}:{loc['line']}")
            out.append("")
    else:
        out.append("== DUPLICATE INSTRUCTIONS == none")
        out.append("")

    file_findings = [(f, x) for f in result.files for x in f.findings]
    if file_findings:
        out.append("== FILE FINDINGS ==")
        for f, x in file_findings:
            out.append(f"[{x['code']}] {f.rel}: {x['detail']}")
            for h in x.get("hits", []):
                out.append(f"    line {h['line']}: {h['kind']} -> {h['match']!r}")
            out.append("")
    else:
        out.append("== FILE FINDINGS == none")
        out.append("")

    out.append("== SIZE TABLE (top 15 by rendered tokens) ==")
    out.append(f"{'rendered':>9} {'body':>8} {'lines':>6}  file")
    for f in sorted(result.files, key=lambda x: -x.rendered_tokens)[:15]:
        out.append(f"{f.rendered_tokens:>9} {f.body_tokens:>8} {f.lines:>6}  {f.rel}")
    out.append("")

    if result.total_findings == 0:
        out.append("RESULT: clean")
    else:
        out.append(f"RESULT: {result.total_findings} finding(s) -- fix before ship")
    return "\n".join(out)


def to_json(result: AuditResult) -> Dict[str, Any]:
    return {
        "tool": "context_audit",
        "version": VERSION,
        "root": result.root,
        "counts": result.counts,
        "duplicates": result.duplicates,
        "files": [asdict(f) for f in result.files],
    }


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------

def _selftest() -> int:
    tmp = tempfile.mkdtemp(prefix="ctxaudit-")
    checks: List[Tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        checks.append((name, bool(cond), detail))

    try:
        skills = os.path.join(tmp, "skills")
        os.makedirs(os.path.join(skills, "a", "prompts"))
        os.makedirs(os.path.join(skills, "b"))

        dup = ("When editing the parser module always run the golden fixture "
               "suite before you commit any change to the repository.")
        # a/SKILL.md: duplicate line + big body
        big_body = "\n".join(
            f"Filler sentence number {i} that exists only to inflate the body "
            f"well past the configured rendered token threshold." for i in range(400)
        )
        with open(os.path.join(skills, "a", "SKILL.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nname: a\n---\n# A\n\n"
                     f"{dup}\n\n{big_body}\n")
        # a/prompts/system.md: volatile prefix
        with open(os.path.join(skills, "a", "prompts", "system.md"), "w", encoding="utf-8") as fh:
            fh.write("Today is 2026-11-30 and the model is gpt-4o at $3/1M tokens.\n\n"
                     "Always answer in the user's language and cite sources.\n")
        # a/references/big.md: large reference must NOT be flagged
        os.makedirs(os.path.join(skills, "a", "references"))
        with open(os.path.join(skills, "a", "references", "big.md"), "w", encoding="utf-8") as fh:
            fh.write("# Big\n\n" + "\n".join(
                f"Reference paragraph {i} with enough words to be a real prose "
                f"line that would count as an instruction if it were duplicated."
                for i in range(300)))
        # b/SKILL.md: same instruction, small body
        with open(os.path.join(skills, "b", "SKILL.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nname: b\n---\n# B\n\n" + dup + "\n\nA short clean body.\n")
        # CLAUDE.md: over the claude limit, volatile date
        with open(os.path.join(tmp, "CLAUDE.md"), "w", encoding="utf-8") as fh:
            fh.write("# Rules\n\nUpdated 2026-11-30.\n\n"
                     + "\n".join(f"Rule {i}: this project always prefers the "
                                 f"documented convention over clever alternatives."
                                 for i in range(120)))
        # a clean file: should produce nothing
        with open(os.path.join(skills, "b", "clean.md"), "w", encoding="utf-8") as fh:
            fh.write("# Clean\n\nThis file states one unique principle about "
                     "reviewing generated migrations before merging them.\n")

        res = audit_tree(tmp, body_tokens=500, claude_tokens=300, prefix_lines=50)

        codes = sorted({x["code"] for f in res.files for x in f.findings})
        check("detects BODY_TOO_LARGE", "BODY_TOO_LARGE" in codes, str(codes))
        check("detects CLAUDE_TOO_FAT", "CLAUDE_TOO_FAT" in codes, str(codes))
        check("detects VOLATILE_PREFIX", "VOLATILE_PREFIX" in codes, str(codes))
        check("detects duplicate instruction", len(res.duplicates) >= 1,
              str(res.counts))
        dup_files = {tuple(d["files"]) for d in res.duplicates}
        check("duplicate spans a & b",
              any(any("a/SKILL.md" in r for r in f) and
                  any("b/SKILL.md" in r for r in f) for f in dup_files),
              str(dup_files))
        clean = next((f for f in res.files if f.rel.endswith("clean.md")), None)
        check("clean file has no findings", clean is not None and not clean.findings,
              str(clean.findings if clean else "missing"))
        big = next((f for f in res.files if f.rel.endswith("big.md")), None)
        check("large reference not size-flagged",
              big is not None and not big.findings, str(big.findings if big else "missing"))
        # volatile kinds include the expected names
        vol_hits = [h for f in res.files for x in f.findings
                    if x["code"] == "VOLATILE_PREFIX" for h in x.get("hits", [])]
        kinds = {h["kind"] for h in vol_hits}
        check("volatile kinds date/model/price",
              {"iso_date", "model_name", "price"} <= kinds, str(kinds))
        # deterministic
        res2 = audit_tree(tmp, body_tokens=500, claude_tokens=300, prefix_lines=50)
        check("deterministic json", json.dumps(to_json(res), sort_keys=True) ==
              json.dumps(to_json(res2), sort_keys=True))
        # empty dir clean
        empty = os.path.join(tmp, "empty")
        os.makedirs(empty)
        check("empty dir clean", audit_tree(empty).total_findings == 0)
        # cache-break marker limits prefix: volatile text after marker ignored
        cb = os.path.join(tmp, "cb")
        os.makedirs(os.path.join(cb, "prompts"))
        with open(os.path.join(cb, "prompts", "system.md"), "w", encoding="utf-8") as fh:
            fh.write("# X\n\nStable instructions go here first for caching.\n\n"
                     "<!-- cache-break -->\n\nToday is 2026-11-30 and gpt-4o.\n")
        cb_res = audit_tree(cb, body_tokens=5000, claude_tokens=1500)
        check("cache-break marker suppresses volatile",
              cb_res.counts["volatile_prefix"] == 0, str(cb_res.counts))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        status = "PASS" if ok else "FAIL"
        line = f"  [{status}] {name}"
        if not ok and detail:
            line += f"  ({detail})"
        print(line)
    print(f"\n{passed}/{len(checks)} checks passed")
    return 0 if passed == len(checks) else 1


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(
        prog="context_audit.py",
        description="Audit a skills/CLAUDE.md tree for context rot.",
    )
    p.add_argument("--root", default=".", help="directory to walk (default: .)")
    p.add_argument("--body-tokens", type=int, default=DEFAULT_BODY_TOKENS,
                   help=f"max rendered body tokens for a skill md (default {DEFAULT_BODY_TOKENS})")
    p.add_argument("--claude-tokens", type=int, default=DEFAULT_CLAUDE_TOKENS,
                   help=f"max rendered tokens for CLAUDE.md/AGENTS.md (default {DEFAULT_CLAUDE_TOKENS})")
    p.add_argument("--prefix-lines", type=int, default=50,
                   help="cacheable-prefix length when no cache-break marker (default 50)")
    p.add_argument("--json", action="store_true", help="emit JSON")
    p.add_argument("--out", help="write report to this file instead of stdout")
    p.add_argument("--strict", action="store_true",
                   help="exit 1 on any finding (default: exit 1 only if findings)")
    p.add_argument("--self-test", action="store_true", help="run built-in fixtures")
    p.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = p.parse_args(argv)

    if args.self_test:
        return _selftest()

    try:
        result = audit_tree(args.root, body_tokens=args.body_tokens,
                           claude_tokens=args.claude_tokens,
                           prefix_lines=args.prefix_lines)
    except NotADirectoryError as e:
        print(f"error: not a directory: {e}", file=sys.stderr)
        return 2

    payload = json.dumps(to_json(result), indent=2, sort_keys=False) if args.json \
        else render_text(result)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(payload + "\n")
        print(f"wrote {args.out} ({result.total_findings} finding(s))")
    else:
        print(payload)

    if result.total_findings == 0:
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
