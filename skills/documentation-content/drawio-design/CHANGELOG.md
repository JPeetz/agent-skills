# Changelog

All notable changes to the drawio-design skill will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] — 2026-12-14

### Added

- Initial release of the drawio-design skill
- Full SKILL.md: overview, when-to-use, the 52 diagram types table (architecture and systems, process and flow, data and modeling, time and planning, business and strategy, quantitative and editorial) with a node budget per type
- Six-rule connector system covering orthogonal routing, explicit anchors, waypoint routing, verb labels, one-arrowhead-per-meaning, and countable crossings
- Style-guide gate: nine-color editorial palette, five-level type scale, stroke/radius rules, one-shape-one-meaning vocabulary, 10 px spacing unit, single-accent emphasis rule
- Layout budgets table (nodes, edge label length, node text, nesting depth, crossings, hues, legend items, page size)
- Five primitives: vertex, container/swimlane, edge, label, annotation/legend, with per-type geometry start points
- Plain-XML authoring guide with a working `.drawio` skeleton, cell-id conventions, and per-type start points for sequence, swimlane, Gantt, Sankey, quadrant and chart diagrams
- Import/export section: draw.io desktop CLI for SVG/PNG/PDF with per-platform binary paths and export hygiene
- Editing contract for files that humans reopen: page naming, grouping, annotation layer, verification note
- Anti-patterns and common-pitfalls tables
- Verification checklist gating handoff
- `scripts/check_profile.py` — dependencies-free validator for root structure, id uniqueness, edge endpoints, missing geometry, sibling overlaps, palette conformance, banned style attributes (shadow, glass, sketch, gradient), type-scale drift, node budgets and label length; `--budget`, `--strict` and `--quiet` flags
- `references/drawio-xml-cheatsheet.md` — shape, style, edge and geometry attribute reference with copy-paste snippets
- Evaluation suite with 7 cases covering architecture diagrams, swimlane processes, ER models, sequence diagrams, editing-a-Diagram handoff, and two negative cases (hero illustration, live dashboards)
- MIT License (2026 Skill Foundry)
- Ported from diagram-design 2.6 by Cathryn Lavery (MIT), adapted to native draw.io XML output
