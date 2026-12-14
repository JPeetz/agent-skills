#!/usr/bin/env python3
# /// script
# dependencies = []
# ///
"""Profile a .drawio file against drawio-design house rules.

Usage:
    python3 scripts/check_profile.py diagram.drawio
    python3 scripts/check_profile.py diagram.drawio --budget 12 --strict

Exit codes: 0 clean (warnings allowed unless --strict), 1 validation errors.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

PALETTE = {
    "#1F2933",  # ink
    "#52606D",  # slate
    "#CBD2D9",  # rule
    "#FFFFFF",  # paper
    "#F5F7FA",  # wash
    "#0B6E4F",  # accent
    "#2F6B4F",  # positive
    "#B4552D",  # warning
    "#8C2F39",  # critical
}
BANNED_STYLE_KEYS = {
    "shadow": "drop shadow",
    "glass": "glass effect",
    "sketch": "sketch style",
    "gradientColor": "gradient fill",
    "gradientDirection": "gradient fill",
    "fillStyle": "gradient/hatch fillStyle",
}
TYPE_SIZES = {20, 14, 12, 10, 9}
DEFAULT_BUDGET = 18
MAX_EDGE_LABEL = 28
MAX_NODE_TEXT = 60


def strip_tags(value: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", value or "")
    text = re.sub(r"<[^>]+>", "", text)
    return text.replace("&nbsp;", " ").replace("&amp;", "&").strip()


def parse_style(style: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for chunk in (style or "").split(";"):
        if not chunk:
            continue
        if "=" in chunk:
            key, _, val = chunk.partition("=")
            out[key.strip()] = val.strip()
        else:
            out[chunk.strip()] = ""
    return out


def load_cells(path: Path) -> tuple[list[ET.Element], list[str], str]:
    """Return mxCell elements, structural issues, and page name."""
    issues: list[str] = []
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        return [], [f"XML does not parse: {exc}"], ""

    root = tree.getroot()
    if root.tag == "mxfile":
        diagrams = root.findall("diagram")
        if not diagrams:
            return [], ["mxfile contains no <diagram>"], ""
        page = diagrams[0]
    elif root.tag == "mxGraphModel":
        page = None
    elif root.tag == "diagram":
        page = root
    else:
        return [], [f"unexpected root element <{root.tag}>; expected mxfile, diagram or mxGraphModel"], ""

    page_name = page.get("name", "") if page is not None else ""

    if page is not None and page.text and page.text.strip() and not page.text.strip().startswith("<"):
        issues.append("diagram body is compressed/base64; author plain XML so it diffs and greps")
        return [], issues, page_name

    model = page.find("mxGraphModel") if page is not None else root
    if model is None:
        return [], issues + ["no <mxGraphModel> found"], page_name

    cells = model.findall("./root/mxCell")
    if not cells:
        return [], issues + ["<root> contains no mxCell elements"], page_name
    return cells, issues, page_name


def check(path: Path, budget: int) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    cells, issues, page_name = load_cells(path)
    errors.extend(issues)

    by_id: dict[str, ET.Element] = {}
    for cell in cells:
        cid = cell.get("id")
        if not cid:
            errors.append("mxCell without an id attribute")
            continue
        if cid in by_id:
            errors.append(f"duplicate cell id '{cid}'")
            continue
        by_id[cid] = cell

    # structural root layers
    for required in ("0", "1"):
        if required not in by_id:
            errors.append(f"missing root layer cell id=\"{required}\"")
    if "1" in by_id and by_id["1"].get("parent") != "0":
        errors.append('cell id="1" must have parent="0"')
    if "0" in by_id and by_id["0"].get("parent") not in (None, ""):
        errors.append('cell id="0" must have no parent')

    vertices = {cid for cid, c in by_id.items() if c.get("vertex") == "1"}
    containers = {
        cid
        for cid in vertices
        if "container=1" in (by_id[cid].get("style") or "")
        or by_id[cid].get("container") == "1"
        or (by_id[cid].get("style") or "").startswith("swimlane")
    }
    text_labels = {
        cid
        for cid in vertices
        if (by_id[cid].get("style") or "").startswith("text;") or "edgeLabel" in (by_id[cid].get("style") or "")
    }
    edges = [c for cid, c in by_id.items() if c.get("edge") == "1"]

    for cid, cell in by_id.items():
        parent = cell.get("parent")
        if parent is not None and parent not in by_id:
            errors.append(f"cell '{cid}' references missing parent '{parent}'")
        if cell.get("vertex") == "1":
            geo = cell.find("mxGeometry")
            if geo is None:
                errors.append(f"vertex '{cid}' has no mxGeometry")
            elif geo.get("width") is None or geo.get("height") is None:
                errors.append(f"vertex '{cid}' has no width/height")
        if cell.get("edge") == "1":
            src, tgt = cell.get("source"), cell.get("target")
            if src and src not in by_id:
                errors.append(f"edge '{cid}' source '{src}' does not exist")
            elif src and src not in vertices:
                errors.append(f"edge '{cid}' source '{src}' is not a vertex")
            if tgt and tgt not in by_id:
                errors.append(f"edge '{cid}' target '{tgt}' does not exist")
            elif tgt and tgt not in vertices:
                errors.append(f"edge '{cid}' target '{tgt}' is not a vertex")
            if not src or not tgt:
                warnings.append(f"edge '{cid}' has a floating endpoint; cannot be reattached when a node moves")

    # geometry: overlaps between siblings
    def box(cell: ET.Element) -> tuple[float, float, float, float] | None:
        geo = cell.find("mxGeometry")
        if geo is None:
            return None
        try:
            x = float(geo.get("x", 0))
            y = float(geo.get("y", 0))
            w = float(geo.get("width", 0))
            h = float(geo.get("height", 0))
        except ValueError:
            return None
        if w <= 0 or h <= 0:
            return None
        return (x, y, w, h)

    siblings: dict[str, list[tuple[str, tuple[float, float, float, float]]]] = {}
    for cid in vertices:
        cell = by_id[cid]
        b = box(cell)
        if b:
            siblings.setdefault(cell.get("parent") or "", []).append((cid, b))

    overlaps = 0
    for group in siblings.values():
        group.sort(key=lambda item: item[1][0])
        for i, (cid_a, a) in enumerate(group):
            for cid_b, b in group[i + 1:]:
                if b[0] >= a[0] + a[2]:
                    break
                ix = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
                iy = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
                if ix > 1 and iy > 1:
                    # containers legitimately enclose children; that is a parent link, not an overlap
                    if cid_a in containers or cid_b in containers:
                        continue
                    overlaps += 1
                    errors.append(f"vertices '{cid_a}' and '{cid_b}' overlap ({ix:.0f}x{iy:.0f} px)")

    # style audit
    palettes_seen: set[str] = set()
    off_palette: set[str] = set()
    sizes_seen: set[str] = set()
    for cid, cell in by_id.items():
        style = parse_style(cell.get("style", ""))
        for key, label in BANNED_STYLE_KEYS.items():
            if key in style and style[key] not in ("0", "none", ""):
                warnings.append(f"cell '{cid}' uses {label} ({key}={style[key]}); flat style only")
        for key in ("fillColor", "strokeColor", "fontColor", "gradientColor"):
            val = style.get(key, "")
            if not val:
                continue
            norm = val.upper()
            if not re.fullmatch(r"#[0-9A-F]{6}", norm):
                if norm not in ("NONE", "DEFAULT"):
                    warnings.append(f"cell '{cid}' uses non-hex {key} '{val}'")
                continue
            palettes_seen.add(norm)
            if norm not in PALETTE:
                off_palette.add(norm)
        if "fontSize" in style:
            sizes_seen.add(style["fontSize"])
            try:
                if float(style["fontSize"]) not in TYPE_SIZES:
                    warnings.append(
                        f"cell '{cid}' uses fontSize={style['fontSize']} outside the 5-level scale (20/14/12/10/9)"
                    )
            except ValueError:
                warnings.append(f"cell '{cid}' has non-numeric fontSize '{style['fontSize']}'")

    if off_palette:
        warnings.append("off-palette colors: " + ", ".join(sorted(off_palette)))

    # content budgets
    node_count = len(vertices - containers - text_labels)
    if node_count > budget:
        warnings.append(f"{node_count} nodes exceeds the budget of {budget}; split or promote a cluster")

    for cid, cell in by_id.items():
        value = strip_tags(cell.get("value", ""))
        if not value:
            continue
        if cell.get("edge") == "1":
            if len(value) > MAX_EDGE_LABEL:
                warnings.append(f"edge label on '{cid}' is {len(value)} chars (max {MAX_EDGE_LABEL}): '{value[:40]}…'")
            if "\n" in value:
                warnings.append(f"edge label on '{cid}' is multi-line; connectors carry one verb")
        elif cell.get("vertex") == "1" and cid not in containers:
            lines = value.split("\n")
            if len(value) > MAX_NODE_TEXT or len(lines) > 3:
                warnings.append(
                    f"node '{cid}' holds {len(value)} chars / {len(lines)} lines (max {MAX_NODE_TEXT} / 3)"
                )

    accent_cells = [
        cid for cid, cell in by_id.items() if "#0B6E4F" in (cell.get("style") or "").upper()
    ]
    if len(accent_cells) > 3:
        warnings.append(f"{len(accent_cells)} cells use the accent color; one accent per diagram (max 3)")

    if not page_name:
        warnings.append('page has no name; name it after the claim, not "Page-1"')

    return {
        "file": str(path),
        "page": page_name,
        "nodes": node_count,
        "edges": len(edges),
        "containers": len(containers),
        "overlaps": overlaps,
        "palette": sorted(palettes_seen),
        "font_sizes": sorted(sizes_seen, key=lambda s: float(s)),
        "errors": errors,
        "warnings": warnings,
        "ok": not errors,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Validate a .drawio file against drawio-design house rules.")
    ap.add_argument("file", type=Path)
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help="max visible nodes (default 18)")
    ap.add_argument("--strict", action="store_true", help="treat warnings as failures")
    ap.add_argument("--quiet", action="store_true", help="print only the verdict line")
    args = ap.parse_args()

    if not args.file.exists():
        print(json.dumps({"ok": False, "errors": [f"file not found: {args.file}"]}, indent=2))
        return 1

    report = check(args.file, args.budget)
    failed = report["errors"] or (args.strict and report["warnings"])
    report["ok"] = not failed

    if args.quiet:
        print("FAIL" if not report["ok"] else "PASS")
    else:
        print(json.dumps(report, indent=2))

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
