#!/usr/bin/env python3
"""Offline llms.txt structure and link lint.

Checks the file against the published proposal format (llmstxt.org): a single
H1, a blockquote summary directly under it, H2 sections, one markdown link per
line with a note, absolute URLs, no HTML, no frontmatter, optional section last.

No network access — links are checked for *shape*, not reachability.

Usage:
    python3 llms_txt_lint.py llms.txt
    python3 llms_txt_lint.py llms.txt --json
    python3 llms_txt_lint.py llms.txt --max-links 60

Exit codes: 0 = no errors (warnings allowed), 1 = errors found, 2 = unreadable.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LINK_RE = re.compile(r"^\s*-\s*\[(?P<name>[^\]]+)\]\((?P<url>[^)\s]+)\)\s*(?::\s*(?P<note>.+))?$")
HTML_RE = re.compile(r"<(?!https?://)[a-zA-Z/!][^>]*>")
BULLET_RE = re.compile(r"^\s*[-*+]\s+")
ABS_URL_RE = re.compile(r"^https?://[^\s]+$")


def lint(text: str, max_links: int = 100) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    info: dict = {}

    if not text.strip():
        return {"errors": ["file is empty"], "warnings": [], "info": info,
                "valid": False, "links": 0}

    raw_lines = text.splitlines()
    # BOM is a real-world generator artifact; strip it but report it.
    if raw_lines and raw_lines[0].startswith("\ufeff"):
        warnings.append("file starts with a UTF-8 BOM (validators may mis-read the title)")
        raw_lines[0] = raw_lines[0].lstrip("\ufeff")

    lines = [ln.rstrip() for ln in raw_lines]
    nonempty = [(i, ln) for i, ln in enumerate(lines) if ln.strip()]
    if not nonempty:
        return {"errors": ["file contains no content"], "warnings": [], "info": info,
                "valid": False, "links": 0}

    first_idx, first = nonempty[0]
    if not first.startswith("# "):
        errors.append("first non-empty line must be an H1 title ('# Name')")
    else:
        info["title"] = first[2:].strip()
        if len(info["title"]) > 80:
            warnings.append(f"H1 title is {len(info['title'])} chars — keep it under 80")

    if lines and re.match(r"^---\s*$", lines[0].strip()):
        errors.append("YAML frontmatter is not allowed; start with the H1")

    # Blockquote summary directly under the title (allow one blank line).
    j = first_idx + 1
    while j < len(lines) and not lines[j].strip():
        j += 1
    if j < len(lines) and lines[j].lstrip().startswith(">"):
        summary = " ".join(ln.lstrip("> ").strip() for ln in lines[j:j + 6]
                           if ln.lstrip().startswith(">"))
        info["summary"] = summary.strip()
        words = len(summary.split())
        if words < 5:
            warnings.append("blockquote summary is very short (<5 words)")
        if words > 60:
            warnings.append(f"blockquote summary is {words} words — aim for 10-40")
    else:
        errors.append("missing blockquote summary directly under the H1 ('> one line')")

    sections = [ln[3:].strip() for ln in lines if ln.startswith("## ")]
    info["sections"] = sections
    if not sections:
        errors.append("no H2 sections — group links under '## Section' headings")
    if sections and "optional" in [s.lower() for s in sections[:-1]]:
        warnings.append("'## Optional' should be the last section")

    links = 0
    seen_urls: dict[str, int] = {}
    bad_bullets: list[int] = []
    for i, ln in enumerate(lines, start=1):
        if not BULLET_RE.match(ln):
            continue
        m = LINK_RE.match(ln)
        if not m:
            bad_bullets.append(i)
            continue
        links += 1
        url = m.group("url")
        if not ABS_URL_RE.match(url):
            errors.append(f"line {i}: link is not an absolute http(s) URL: {url}")
        seen_urls[url] = seen_urls.get(url, 0) + 1
        if not (m.group("note") or "").strip():
            warnings.append(f"line {i}: link has no note after ':' — notes are what make the file useful")
        if not m.group("name").strip():
            errors.append(f"line {i}: empty link text")

    for ln in bad_bullets[:8]:
        errors.append(f"line {ln}: bullet is not in '- [name](url): note' form")
    dupes = [u for u, n in seen_urls.items() if n > 1]
    for d in dupes:
        warnings.append(f"duplicate link: {d}")
    if links > max_links:
        warnings.append(f"{links} links exceeds the {max_links} guidance — curate, do not dump the sitemap")
    if links == 0:
        errors.append("no markdown links found")

    body = "\n".join(lines)
    if HTML_RE.search(body):
        errors.append("raw HTML tags found — llms.txt must be plain markdown")

    info["links"] = links
    return {"errors": errors, "warnings": warnings, "info": info,
            "valid": not errors, "links": links}


def main() -> int:
    ap = argparse.ArgumentParser(description="Offline llms.txt linter")
    ap.add_argument("path", help="path to llms.txt")
    ap.add_argument("--json", action="store_true", help="emit JSON")
    ap.add_argument("--max-links", type=int, default=100)
    args = ap.parse_args()

    p = Path(args.path)
    if not p.is_file():
        print(f"error: no such file: {p}", file=sys.stderr)
        return 2
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    res = lint(text, args.max_links)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"llms.txt lint — {p}")
        print("=" * 60)
        info = res["info"]
        print(f"  title:    {info.get('title', '—')}")
        print(f"  summary:  {(info.get('summary') or '—')[:70]}")
        print(f"  sections: {', '.join(info.get('sections') or []) or '—'}")
        print(f"  links:    {res['links']}")
        print("-" * 60)
        if res["errors"]:
            print("  ERRORS")
            for e in res["errors"]:
                print(f"    ! {e}")
        if res["warnings"]:
            print("  WARNINGS")
            for w in res["warnings"]:
                print(f"    ~ {w}")
        print("-" * 60)
        print(f"  {'VALID' if res['valid'] else 'INVALID'}"
              f"  ({len(res['errors'])} error(s), {len(res['warnings'])} warning(s))")
    return 0 if res["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
