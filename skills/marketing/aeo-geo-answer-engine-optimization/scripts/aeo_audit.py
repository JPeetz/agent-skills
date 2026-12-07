#!/usr/bin/env python3
"""Offline AEO/GEO answer-readiness audit.

Scores a markdown or HTML draft on the levers that decide whether an answer
engine can retrieve, extract and cite it. No network access.

Usage:
    python3 aeo_audit.py draft.md
    python3 aeo_audit.py page.html --json
    python3 aeo_audit.py draft.md --threshold 75

Exit codes: 0 = score >= threshold, 1 = below threshold, 2 = unreadable input.

The score is a floor, not a grade. A 90 on a page nobody asks about is worth
nothing; pair this with the prompt panel in Section 8 of the skill.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PRONOUNS = {
    "it", "its", "this", "these", "those", "they", "them", "their", "theirs",
    "he", "him", "his", "she", "her", "hers", "we", "us", "our", "ours",
    "you", "your", "yours", "i", "me", "my", "mine",
}
HEDGES = [
    "might", "could", "maybe", "possibly", "potentially", "perhaps",
    "arguably", "seems", "appears", "somewhat", "fairly", "relatively",
    "it is important to note", "needless to say",
]
SOURCE_MARKERS = [
    "according to", "reported by", "published by", "study by", "survey of",
    "per ", "source:", "research from", "data from", "analysis by",
]
WORD_RE = re.compile(r"[A-Za-z0-9$%][A-Za-z0-9$%.,'’\-/]*")


def strip_html(text: str) -> str:
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text)
    # Preserve heading levels as markdown so one parser handles both formats.
    text = re.sub(r"(?is)<h([1-6])[^>]*>(.*?)</h\1>",
                  lambda m: "\n\n" + "#" * int(m.group(1)) + " " + re.sub(r"(?s)<[^>]+>", " ", m.group(2)).strip() + "\n\n",
                  text)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</(p|div|li|tr|blockquote)>", "\n\n", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&[a-z]+;", " ", text)
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def load(path: Path) -> tuple[str, str]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    fmt = "html" if path.suffix.lower() in {".html", ".htm"} else "md"
    return (strip_html(raw) if fmt == "html" else raw), raw


def words(text: str) -> list[str]:
    return WORD_RE.findall(text)


def split_blocks(text: str, fmt: str) -> list[str]:
    """Paragraph-sized blocks, code fences and tables removed."""
    text = re.sub(r"(?ms)^```.*?^```", "", text)
    text = re.sub(r"(?m)^\s*\|.*\|\s*$", "", text)
    blocks = re.split(r"\n\s*\n", text)
    out = []
    for b in blocks:
        b = b.strip()
        if not b or b.startswith("#") or len(words(b)) < 12:
            continue
        out.append(b)
    return out


def parse_headings(text: str, fmt: str) -> list[tuple[int, str]]:
    if fmt == "html":
        return [(len(m.group(1)), strip_html(m.group(2)).strip())
                for m in re.finditer(r"(?is)<h([1-6])[^>]*>(.*?)</h\1>", text)]
    heads = []
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*$", line)
        if m:
            heads.append((len(m.group(1)), m.group(2).strip()))
    return heads


def jsonld_blocks(raw: str) -> list[dict]:
    found: list[dict] = []
    for m in re.finditer(r'(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>', raw):
        payload = m.group(1).strip()
        try:
            found.append(json.loads(payload))
        except json.JSONDecodeError as exc:
            found.append({"__error__": str(exc)})
    for m in re.finditer(r"(?ms)^```(?:json)?\s*(\{.*?\"@context\".*?\})\s*^```", raw):
        try:
            found.append(json.loads(m.group(1)))
        except json.JSONDecodeError as exc:
            found.append({"__error__": str(exc)})
    return found


def schema_types(blocks: list[dict]) -> set[str]:
    types: set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            t = node.get("@type")
            if isinstance(t, str):
                types.add(t)
            elif isinstance(t, list):
                types.update(x for x in t if isinstance(x, str))
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for b in blocks:
        walk(b)
    return types


def faq_questions(blocks: list[dict]) -> list[str]:
    names: list[str] = []

    def walk(node):
        if isinstance(node, dict):
            if node.get("@type") == "Question" and isinstance(node.get("name"), str):
                names.append(node["name"].strip())
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    for b in blocks:
        walk(b)
    return names


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def is_question(heading: str) -> bool:
    return heading.rstrip().endswith("?") or bool(
        re.match(r"(?i)^(what|why|how|when|where|which|who|is|are|can|do|does|should|will)\b", heading)
    )


def block_report(block: str) -> dict:
    w = words(block)
    n = len(w)
    low = block.lower()
    pronoun_hits = sum(1 for t in w if t.lower() in PRONOUNS)
    digits = sum(1 for t in w if any(c.isdigit() for c in t))
    sources = sum(1 for m in SOURCE_MARKERS if m in low)
    hedges = sum(1 for h in HEDGES if re.search(rf"\b{re.escape(h)}\b", low))
    starts_weak = bool(re.match(r"(?i)^(this|it|these|those|they|it's|that)\b", block))
    density = pronoun_hits / n if n else 0.0
    in_range = 110 <= n <= 200
    ideal = 134 <= n <= 167
    self_contained = (density < 0.035) and not starts_weak
    has_evidence = digits >= 1 or sources >= 1
    length_q = 1.0 if ideal else 0.75 if in_range else 0.5 if 70 <= n <= 260 else 0.2
    quality = (length_q
               * (1.0 if self_contained else 0.2)
               * (1.0 if has_evidence else 0.5)
               * (1.0 if hedges == 0 else 0.6))
    return {
        "words": n, "digits": digits, "sources": sources, "hedges": hedges,
        "pronoun_density": round(density, 3), "ideal_length": ideal,
        "self_contained": self_contained, "quality": round(quality, 2),
        "citable": quality >= 0.7,
        "first_60w_answer": n > 0,
    }


def answer_first_ratio(blocks: list[str]) -> float:
    """Share of blocks that state a number or source inside the first 60 words."""
    if not blocks:
        return 0.0
    good = 0
    for b in blocks:
        head = " ".join(words(b)[:60]).lower()
        if any(ch.isdigit() for ch in head) or any(m in head for m in SOURCE_MARKERS):
            good += 1
    return good / len(blocks)


def audit(text: str, raw: str, fmt: str) -> dict:
    # strip_html() converts headings to markdown, so one heading parser serves both.
    heads = parse_headings(text, "md") if fmt == "html" else parse_headings(text, fmt)
    blocks = split_blocks(text, fmt)
    low = text.lower()
    wc = len(words(text))

    h1 = [h for lvl, h in heads if lvl == 1]
    h2 = [h for lvl, h in heads if lvl == 2]
    q_h2 = [h for h in h2 if is_question(h)]
    reports = [block_report(b) for b in blocks]
    citable = [r for r in reports if r["citable"]]
    ideal = [r for r in reports if r["ideal_length"]]

    ld = jsonld_blocks(raw)
    broken = [b for b in ld if "__error__" in b]
    types = schema_types(ld)
    faq_names = faq_questions(ld)
    heading_text = norm(" ".join(h for _, h in heads))
    unmatched = [q for q in faq_names if norm(q) and norm(q)[:40] not in heading_text]

    hedges = [h for h in HEDGES if re.search(rf"\b{re.escape(h)}\b", low)]
    source_count = sum(low.count(m) for m in SOURCE_MARKERS)
    digit_count = sum(1 for w in words(text) if any(c.isdigit() for c in w))
    has_tldr = bool(re.search(r"(?i)(^#{1,3}\s*(tl;?dr|key takeaways|summary|in short))|(^\*\*tl;?dr)", text, re.M))
    has_faq_section = bool(re.search(r"(?i)^#{1,4}\s*(faq|frequently asked)", text, re.M))
    has_table = bool(re.search(r"(?m)^\s*\|.*\|\s*$", text))
    has_updated = bool(re.search(r"(?i)(updated|last modified|published)\s*[:\-]?\s*\w", text))
    has_definition = any(12 <= r["words"] <= 45 for r in reports[:3])
    answer_ratio = answer_first_ratio(blocks)

    checks: list[tuple[str, int, int, str]] = []
    def add(name, weight, earned, note):
        checks.append((name, weight, earned, note))

    add("H1 present", 4, 4 if h1 else 0, f"{len(h1)} H1")
    q_ratio = len(q_h2) / len(h2) if h2 else 0.0
    add("Question-shaped H2s", 12, round(12 * min(1.0, q_ratio / 0.6)),
        f"{len(q_h2)}/{len(h2)} questions ({q_ratio:.0%})")
    add("Answer-first blocks", 12, round(12 * min(1.0, answer_ratio / 0.8)),
        f"{answer_ratio:.0%} of blocks open with a number or source")
    cit_ratio = len(citable) / len(blocks) if blocks else 0.0
    top_q = sorted((b["quality"] for b in reports), reverse=True)[:3]
    best_q = sum(top_q) / len(top_q) if top_q else 0.0
    add("Citable passages", 20, round(20 * min(1.0, best_q / 0.85)),
        f"{len(citable)}/{len(blocks)} strong, {len(ideal)} in 134-167w band, "
        f"top-3 quality {best_q:.2f}")
    add("Evidence density", 12, min(12, round(digit_count / max(1, wc) * 600)),
        f"{digit_count} numeric tokens, {source_count} source markers")
    add("No hedging", 6, 0 if len(hedges) > 3 else (3 if hedges else 6),
        f"{len(hedges)} hedge terms {hedges[:4] if hedges else ''}")
    add("TL;DR / summary block", 5, 5 if has_tldr else 0, "present" if has_tldr else "missing")
    add("FAQ section", 6, 6 if has_faq_section else 0, "present" if has_faq_section else "missing")
    add("Comparison table", 4, 4 if has_table else 0, "present" if has_table else "missing")
    add("Definition box near top", 4, 4 if has_definition else 0,
        "present" if has_definition else "no short definition block in first 3")
    add("Visible date", 3, 3 if has_updated else 0, "present" if has_updated else "missing")
    schema_pts = 0
    if types:
        schema_pts += 4
    if "FAQPage" in types and len(faq_names) >= 3:
        schema_pts += 4
    if "Article" in types or "BlogPosting" in types or "NewsArticle" in types:
        schema_pts += 3
    if "Organization" in types:
        schema_pts += 2
    if broken:
        schema_pts = max(0, schema_pts - 5)
    add("Schema markup", 13, schema_pts,
        f"types={sorted(types) or 'none'}, {len(broken)} broken block(s)")
    if faq_names:
        add("FAQ names match headings", 3, 0 if unmatched else 3,
            f"{len(unmatched)} unmatched of {len(faq_names)}")

    score = sum(c[2] for c in checks)
    max_score = sum(c[1] for c in checks)
    score = round(score / max_score * 100)

    flags = []
    for i, r in enumerate(reports):
        if r["words"] >= 35 and not r["self_contained"]:
            flags.append({"block": i + 1, "issue": "not self-contained",
                          "detail": f"pronoun density {r['pronoun_density']}, "
                                    f"starts with a bare reference"})
        elif r["words"] >= 35 and r["hedges"]:
            flags.append({"block": i + 1, "issue": "hedging",
                          "detail": f"{r['hedges']} hedge term(s)"})
        elif r["words"] >= 35 and r["digits"] == 0 and r["sources"] == 0:
            flags.append({"block": i + 1, "issue": "no evidence",
                          "detail": "no number or named source in the block"})

    grade = "A" if score >= 85 else "B" if score >= 75 else "C" if score >= 60 else "D"
    return {
        "file": None, "words": wc, "score": score, "grade": grade,
        "checks": [{"check": c[0], "earned": c[2], "max": c[1], "detail": c[3]} for c in checks],
        "blocks": reports, "flags": flags,
        "schema_types": sorted(types), "faq_questions": faq_names,
    }


def print_report(res: dict, path: Path, threshold: int) -> None:
    print(f"AEO audit — {path}  ({res['words']} words)")
    print("=" * 68)
    for c in res["checks"]:
        bar = "#" * int(round(10 * c["earned"] / c["max"])) if c["max"] else ""
        print(f"  {c['earned']:>2}/{c['max']:<2} {c['check']:<28} {bar:<10} {c['detail']}")
    print("-" * 68)
    print(f"  SCORE {res['score']}/100  grade {res['grade']}  (threshold {threshold})")
    if res["flags"]:
        print("\n  Block flags (fix highest-word-count first):")
        for f in res["flags"][:12]:
            print(f"    block {f['block']:>2}: {f['issue']} — {f['detail']}")
    else:
        print("\n  No block-level flags.")
    print("\n  Next: rewrite flagged blocks to 134-167 self-contained words with")
    print("  one number, one named source, one caveat. Re-run after each pass.")


def main() -> int:
    ap = argparse.ArgumentParser(description="Offline AEO/GEO answer-readiness audit")
    ap.add_argument("path", help="markdown or html file")
    ap.add_argument("--threshold", type=int, default=60, help="pass score (default 60, target 75+)")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = ap.parse_args()

    p = Path(args.path)
    if not p.is_file():
        print(f"error: no such file: {p}", file=sys.stderr)
        return 2
    try:
        text, raw = load(p)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    res = audit(text, raw, "html" if p.suffix.lower() in {".html", ".htm"} else "md")
    res["file"] = str(p)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print_report(res, p, args.threshold)
    return 0 if res["score"] >= args.threshold else 1


if __name__ == "__main__":
    sys.exit(main())
