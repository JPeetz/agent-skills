---
name: drawio-design
description: Use this skill when output must be an editable .drawio file.
version: 1.0.0
author: Skill Foundry
license: MIT
compatibility: >
  Cross-platform: Claude Code, OpenAI Codex, GitHub Copilot, Cursor, Windsurf,
  Gemini CLI, OpenClaw, Hermes Agent, OpenCode, and any SKILL.md-compatible
  agent. Python 3.10+ for authoring and validation. PNG, SVG and PDF export
  requires draw.io desktop (GUI or CLI).
tags:
  - drawio
  - diagrams
  - diagrams-net
  - architecture-diagram
  - flowchart
  - sequence-diagram
  - er-diagram
  - swimlane
  - timeline
  - gantt
  - sankey
  - data-visualization
  - diagram-as-code
  - documentation
platforms:
  - claude-code
  - codex
  - opencode
  - cursor
  - gemini-cli
  - openclaw
  - hermes-agent
  - windsurf
  - copilot
---

# Draw.io Design

Produces editorial-quality diagrams as native, editable `.drawio` files — 52 diagram types, one locked style system, and a validation gate before anything is exported.

---

## Overview

A diagram has two audiences. The person reading it needs to understand the idea in under ten seconds. The person editing it six months from now needs every box, label and arrow to be a real object they can move — not a flattened image.

Screenshots and generated PNGs fail the second audience. Raw auto-layout tools fail the first: they emit correct topology with no hierarchy, no restraint, and no point of view. This skill closes both gaps by writing **draw.io XML directly**, against a style guide that is decided *before* the first shape is placed.

Three commitments define the output:

1. **Native, not rendered.** Every node is a `mxCell` vertex, every connection a `mxCell` edge with source/target references. Nothing is a bitmap, nothing is a group flattened into an image.
2. **Editorial, not decorative.** One accent color, one type scale, generous whitespace. Emphasis comes from size, position and weight — never from gradients, shadows or a twelve-color categorical palette.
3. **Budgeted, not exhaustive.** A diagram that shows everything explains nothing. Every type below has a node budget; exceeding it means splitting into two diagrams or promoting detail to an appendix.

---

## When to Use

- The deliverable must be a `.drawio` or `.xml` file that opens in draw.io / diagrams.net
- A diagram will be edited by humans later — docs pipelines, runbooks, onboarding material, ADR attachments
- The diagram feeds a documentation system (Confluence, Notion, MkDocs, Docusaurus, Sphinx) that embeds or links `.drawio` sources
- You need a diagram type draw.io has first-class support for: swimlanes, sequence lifelines, Gantt bars, Sankey flows, quadrant charts
- A diagram has to be versioned in git next to the prose it explains

### Do NOT Use For

- **Illustrations or hero art** — use an SVG/vector design skill; draw.io is for structured information
- **Photo-realistic or freeform artwork** — the grid and connector model fights you
- **Charts over real datasets with hundreds of points** — use a charting library; draw.io charts are for a handful of illustrative values
- **Throwaway sketches** that no one will reopen — ASCII or a whiteboard photo is faster
- **Executives who need a single image** — export the `.drawio` to PNG/SVG, but keep the source as the deliverable
- **Anything requiring live data binding** — draw.io is static; regenerate instead of binding

---

## The 52 Diagram Types

Pick the type first. Half of all bad diagrams are the right content in the wrong form.

### Architecture and systems (10)

| # | Type | Use when | Node budget |
|---|------|----------|-------------|
| 1 | System architecture | Components + their contracts, one system | 12 |
| 2 | Cloud infrastructure | VPCs, regions, managed services, boundaries | 18 |
| 3 | Microservice topology | Service-to-service calls, sync vs async | 15 |
| 4 | Network topology | Subnets, gateways, ingress, trust zones | 15 |
| 5 | Deployment / environment | dev → staging → prod, artifacts, promotion | 12 |
| 6 | Data pipeline | Sources → transform → warehouse → consumers | 14 |
| 7 | Security / trust boundary | Zones, controls, threat paths | 12 |
| 8 | C4 container | Apps, stores, external systems at one level | 12 |
| 9 | C4 component | Internals of a single container | 10 |
| 10 | Integration / API map | Who calls whom, protocol and direction | 15 |

### Process and flow (12)

| # | Type | Use when | Node budget |
|---|------|----------|-------------|
| 11 | Flowchart | Branching logic, terminal outcomes | 14 |
| 12 | Swimlane process | Handoffs between roles or systems | 18 |
| 13 | BPMN-lite | Events, tasks, gateways without BPMN notation overload | 16 |
| 14 | Decision tree | Ordered yes/no narrowing to a recommendation | 15 |
| 15 | State machine | States, transitions, guards, terminal states | 12 |
| 16 | Sequence | Time-ordered messages between actors | 8 actors / 14 messages |
| 17 | User journey | Stages, actions, friction points | 7 stages |
| 18 | Onboarding funnel | Stage drop-off with counts | 6 stages |
| 19 | Support escalation | Tiers, SLAs, escalation triggers | 10 |
| 20 | Approval workflow | Gates, reviewers, rejection paths | 12 |
| 21 | Incident response | Detect → triage → mitigate → review | 12 |
| 22 | Value stream | Steps with wait time vs work time | 12 |

### Data and modeling (8)

| # | Type | Use when | Node budget |
|---|------|----------|-------------|
| 23 | ER diagram | Entities, keys, cardinality | 10 entities |
| 24 | Class diagram | Types, inheritance, composition | 10 classes |
| 25 | Schema / table map | Physical tables and FK columns | 12 tables |
| 26 | Graph / node-link | Relationships without hierarchy | 20 |
| 27 | Mind map | Radial decomposition of one idea | 3 levels |
| 28 | Concept map | Labeled relationships between ideas | 14 |
| 29 | Ontology / taxonomy | Is-a / part-of hierarchy | 20 |
| 30 | Data lineage | Origin, transformation, destination of a field | 14 |

### Time and planning (8)

| # | Type | Use when | Node budget |
|---|------|----------|-------------|
| 31 | Timeline | Dated events on one axis | 9 events |
| 32 | Roadmap | Now / next / later by theme | 12 items |
| 33 | Gantt | Overlapping work with durations | 12 rows |
| 34 | Milestone chart | Deliverables against calendar quarters | 10 |
| 35 | Release train | Fixed cadence, scope per train | 8 trains |
| 36 | Sprint board | Backlog → doing → done snapshot | 12 cards |
| 37 | Dependency map | What blocks what, critical chain | 15 |
| 38 | Critical path | Longest path through scheduled work | 12 |

### Business and strategy (8)

| # | Type | Use when | Node budget |
|---|------|----------|-------------|
| 39 | Org chart | Reporting lines, spans of control | 20 |
| 40 | Capability map | Business capabilities and maturity | 16 |
| 41 | Quadrant / 2x2 | Two-axis positioning of options | 9 items |
| 42 | SWOT | Four-quadrant situation summary | 3 per quadrant |
| 43 | RACI matrix | Responsibility per task and role | 8 × 6 |
| 44 | Pyramid / hierarchy | Layered priority or abstraction | 4 layers |
| 45 | Stakeholder map | Influence vs interest | 10 |
| 46 | Business model canvas | Nine-block model summary | 9 blocks |

### Quantitative and editorial (6)

| # | Type | Use when | Node budget |
|---|------|----------|-------------|
| 47 | Bar / column chart | Comparing a few categories | 8 bars |
| 48 | Line / trend chart | Direction over periods | 12 points |
| 49 | Area / stacked chart | Composition over time | 4 series |
| 50 | Sankey | Volume moving between stages | 12 flows |
| 51 | Heatmap | Intensity across two dimensions | 8 × 8 |
| 52 | Scatter / bubble | Correlation, outlier, third variable as size | 20 points |

If a request fits two types, choose the one whose **reading order** matches the argument. If it fits none, the content is prose — say so instead of forcing a diagram.

---

## Workflow

### Step 1 — Classify and state the claim

Name the type from the table. Then write, in one sentence, what the reader should conclude: "Payments fail because retries hit the same unhealthy replica." A diagram without a claim is a screenshot of a data model.

Derive the title from the claim, not from the noun: *"Retry storm collapses onto one replica"*, not *"Architecture"*.

### Step 2 — Pass the style-guide gate

Before drafting, lock the six style decisions in the [Style Guide Gate](#style-guide-gate): palette, type scale, stroke and radius, node shape vocabulary, spacing unit, and emphasis rule. Write them down — in the file header comment or in the plan — then do not revisit them while drawing. Style drift mid-drawing is the single most common cause of an amateur-looking result.

### Step 3 — Budget the layout

Apply the [Layout Budgets](#layout-budgets). Count nodes before placing them. If the count exceeds the budget for the type, do one of: split into two diagrams (overview + detail), promote a cluster into a single labeled container, or cut the least load-bearing node. Do not shrink type to fit.

### Step 4 — Author the XML

Write the `.drawio` file directly — see [Authoring the File](#authoring-the-file). Lay out on the 10 px grid, left-to-right or top-to-bottom in reading order, one dominant axis. Keep the primary flow on one horizontal band so the eye does not zigzag.

### Step 5 — Validate

Run the validator before exporting:

```bash
python3 scripts/check_profile.py path/to/diagram.drawio
```

It fails on broken edges, duplicate ids, missing geometry, overlapping siblings, and banned style attributes; it warns on off-palette colors, over-budget node counts, and overlong labels. Fix errors, justify warnings, then move on.

### Step 6 — Export only what is needed

`draw.io` desktop CLI handles PNG/SVG/PDF:

```bash
drawio --export --format svg --embed-svg-fonts --output out/diagram.svg diagram.drawio
drawio --export --format png --scale 2 --output out/diagram.png diagram.drawio
```

Export SVG for docs (crisp at any zoom, text stays selectable), PNG at 2× for slide decks, PDF only when a print artifact is requested. The `.drawio` file remains the source of truth.

### Step 7 — Hand off with edit instructions

Ship the source, the export, and one line on how to change it: page name, what is grouped, which layer holds annotations. An editable file nobody can navigate is only marginally better than a PNG.

---

## Connector Rules

Six rules. They are not preferences; each prevents a specific misreading.

1. **Orthogonal by default.** Use `edgeStyle=orthogonalEdgeStyle;rounded=1;arcSize=8` for structural diagrams. Straight edges are allowed only in sequence diagrams, mind maps and scatter plots, where angle carries meaning. Curves and splines are never allowed — they hide the route.
2. **Anchor explicitly.** Set `exitX/exitY/entryX/entryY` on every edge that matters. Default centers produce edges that leave from a corner and enter through a side, which reads as noise. Flow enters left/top, exits right/bottom.
3. **Never route through a node.** If a path must bend around a shape, add `<mxPoint>` waypoints or `Array as="points"`. An edge crossing a box is indistinguishable from an edge terminating at it.
4. **Label the verb, not the noun.** Edge labels answer "what happens": `retries`, `emits event`, `reads`, `404`. A bare `API` on an arrow says nothing. Keep edge labels under 28 characters; anything longer belongs in the node.
5. **One arrowhead per meaning.** Solid arrowhead = data/control flow. Hollow/open arrowhead = dependency or reference. No arrowhead + dashed = async or optional. Never mix two of these on the same edge to imply "both".
6. **Crossings must be countable.** If two edges cross, they cross at 90° and at most a handful of times. More than ~5 crossings on one diagram means the layout is wrong — reorder nodes, do not add jump arcs.

---

## Style Guide Gate

Lock these six before drawing. The palette is deliberately narrow: two neutrals, one accent, three semantic colors.

### Palette

| Role | Hex | Use |
|------|-----|-----|
| Ink | `#1F2933` | Primary text, borders of emphasis nodes |
| Slate | `#52606D` | Secondary text, default borders |
| Rule | `#CBD2D9` | Dividers, container borders, grid-adjacent lines |
| Paper | `#FFFFFF` | Node fill |
| Wash | `#F5F7FA` | Container / band fill |
| Accent | `#0B6E4F` | The one thing the diagram is about |
| Positive | `#2F6B4F` | Success terminals, healthy path |
| Warning | `#B4552D` | Degraded, at-risk |
| Critical | `#8C2F39` | Failure terminals, incident path |

Rules: at most **one** accent-colored element per diagram unless the accent marks a category (max 3 uses). Gray is the default state — color is an argument, not decoration. Never fill adjacent nodes with different hues to distinguish them; use position, labels and grouping.

### Type scale

| Level | Size | Weight | Where |
|-------|------|--------|-------|
| Title | 20 | 600 | Diagram title, top-left |
| Section | 14 | 600 | Container and lane labels |
| Node | 12 | 400 | Shape text |
| Edge | 10 | 400 | Connector labels |
| Caption | 9 | 400 | Source, legend, footnote |

`fontFamily=Helvetica`, `fontColor=#1F2933`, line height 1.25. No bold inside nodes; emphasis is size and color, never weight-plus-color-plus-box.

### Stroke and radius

- Node: `strokeWidth=1`, `strokeColor=#52606D`, `fillColor=#FFFFFF`, `rounded=1`, `arcSize=6`
- Container: `strokeWidth=1`, `dashed=1`, `strokeColor=#CBD2D9`, `fillColor=#F5F7FA`
- Emphasized node: `strokeWidth=2`, `strokeColor=#1F2933` (or accent)
- Terminal / outcome: `rounded=1`, `arcSize=50` (pill) with semantic fill at 10% tint

### Shape vocabulary

One shape means one thing, for the whole diagram:

| Shape | Means |
|-------|-------|
| Rounded rectangle | Component, service, role, step |
| Rectangle, sharp | External system or boundary object |
| Diamond | Decision |
| Pill | Start / terminal / outcome |
| Cylinder | Datastore |
| Parallelogram | Input or output artifact |
| Note / callout | Annotation, caveat, source |

Never use a shape decoratively. Never use clipart, icons with inconsistent stroke weight, or vendor logos.

### Spacing unit

10 px grid. Node padding 10 px, gutter between siblings 40 px, band gutter 80 px, page margin 60 px. Vertical rhythm in multiples of 10 only.

### Emphasis rule

Pick the one node, edge, or region the reader must notice. Give it the accent color or `strokeWidth=2`. Everything else is Slate on Paper. If two things are emphasized, nothing is.

---

## Layout Budgets

| Constraint | Budget | Beyond it |
|------------|--------|-----------|
| Visible nodes | 7–15 (see per-type table) | Split into overview + detail |
| Edge labels | ≤ 28 chars | Move detail into the node |
| Node text | ≤ 60 chars, ≤ 3 lines | Promote to a note or sub-diagram |
| Nesting depth | 2 (container → node) | Flatten; second level becomes a sub-page |
| Crossing edges | ≤ 5 | Reorder nodes on the primary axis |
| Color hues | 1 accent + 3 semantic | Remove a category, not add a hue |
| Type sizes | 5 levels, fixed | Never add a sixth |
| Legend items | ≤ 5 | The diagram has too many semantics |
| Page size | A4 landscape 1169×826 or 1600×900 | Use a multi-page file, not a giant canvas |

Vertical layouts are for hierarchies and timelines; horizontal layouts are for flows and pipelines. Pick one dominant axis and keep every edge roughly aligned to it.

---

## Primitives

Five building blocks cover every type. Compose from these rather than inventing styles.

**Node (vertex).** A labeled `mxCell` with `vertex="1"`, explicit `mxGeometry`, fixed `width`/`height`. Size by content class, not by text length: component 160×60, step 140×50, decision 120×80, datastore 120×70, terminal 120×44. Text wraps with `whiteSpace=wrap;html=1`; `html=1` is required for `<br>` line breaks and `&nbsp;`.

**Container (group / swimlane).** A vertex with `container=1` (and `swimlane` style for lanes) that other cells reference via `parent`. Children coordinates are relative to the container. Use containers to express ownership, trust zones, phases, or roles — the boundary is the message. Max depth 2; a container inside a container inside a container is a sub-diagram wearing a costume.

**Edge.** `edge="1"` with `source` and `target` ids. Prefer source/target over floating endpoints; a floating edge cannot be reattached when a node moves. Waypoints go in `mxGeometry` as `<Array as="points">`.

**Label.** Either `value` on the cell (preferred — it moves with the shape) or a detached text vertex for captions. Detached labels are always `connectable=0` and grouped with their target so drag does not separate them.

**Annotation / legend.** A single `note`-style cell, bottom-left, caption size 9, stating the source and the reading key ("Solid = sync call, dashed = async event"). One legend per diagram, never a boxed table of every style in the file.

---

## Authoring the File

Write plain, uncompressed XML. It diffs cleanly in git, greps for review comments, and draw.io opens it without complaint. Compression is a size optimization that costs you every code-review tool you have.

```xml
<mxfile host="app.diagrams.net" type="device">
  <diagram id="payments" name="Payments — retry path">
    <mxGraphModel dx="1200" dy="800" grid="1" gridSize="10" guides="1" page="1"
                  pageWidth="1169" pageHeight="826" math="0" shadow="0">
      <root>
        <mxCell id="0"/>
        <mxCell id="1" parent="0"/>

        <mxCell id="n-gw" value="API Gateway" vertex="1" parent="1"
                style="rounded=1;arcSize=6;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#52606D;strokeWidth=1;fontSize=12;fontFamily=Helvetica;fontColor=#1F2933">
          <mxGeometry x="80" y="160" width="160" height="60" as="geometry"/>
        </mxCell>

        <mxCell id="n-svc" value="Payment service" vertex="1" parent="1"
                style="rounded=1;arcSize=6;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#52606D;strokeWidth=1;fontSize=12;fontFamily=Helvetica;fontColor=#1F2933">
          <mxGeometry x="320" y="160" width="160" height="60" as="geometry"/>
        </mxCell>

        <mxCell id="e-gw-svc" value="POST /charge" edge="1" parent="1"
                source="n-gw" target="n-svc"
                style="edgeStyle=orthogonalEdgeStyle;rounded=1;arcSize=8;html=1;endArrow=block;endFill=1;strokeColor=#52606D;strokeWidth=1;fontSize=10;fontColor=#52606D;exitX=1;exitY=0.5;entryX=0;entryY=0.5">
          <mxGeometry relative="1" as="geometry"/>
        </mxCell>
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

Non-negotiable structure: `<mxfile>` → `<diagram>` → `<mxGraphModel>` → `<root>`; the root layer (`id="0"`) and default layer (`id="1"`, parent 0) must exist and must be the first two cells; every other cell is `parent="1"` or a container id.

Cell ids: `n-<slug>` for vertices, `e-<from>-<to>` for edges, `c-<slug>` for containers, `lbl-<slug>` for detached labels. Readable ids make the XML reviewable and make the validator's errors self-explanatory.

Per-type start points — copy the closest pattern rather than inventing geometry:

- **Sequence**: lifeline = header vertex + `verticalLine` shape; messages are edges `source`=lifelineA `target`=lifelineB at fixed `y` via waypoints.
- **Swimlane**: one `swimlane` container per lane, steps inside as children, cross-lane edges get explicit anchors.
- **Gantt**: a grid container with time columns as `verticalLine`, tasks as `rounded=0` bars positioned on the same baseline.
- **Sankey**: nodes as thin bars, flows as thick `curved=0` edges with `strokeWidth` proportional to volume and `endArrow=none`.
- **Quadrant**: four `rounded=0` containers in a 2×2, axis labels as detached text, items as small pills.
- **Chart**: bars as rectangles on a baseline, axis as a single line + caption ticks; no fake 3D, no gridlines beyond 4.

Full style and shape reference: `references/drawio-xml-cheatsheet.md`.

---

## Import and Export

**Import.** Any `.drawio`, `.xml`, or `.dio` file opens in draw.io / diagrams.net; drag the file onto the canvas or `File → Open`. Plain XML and compressed XML are both accepted. A single `<mxfile>` may hold many `<diagram>` pages — use pages for overview + detail instead of one giant canvas.

**Embedding.** Most docs systems (Confluence, Notion, GitLab, MkDocs with a drawio plugin, VS Code Draw.io Integration) render the source directly. Prefer that over checked-in PNGs: it keeps one artifact, not two.

**Desktop export.** draw.io desktop ships a CLI:

```bash
drawio --export --format svg  --output out.svg  diagram.drawio
drawio --export --format png  --scale 2 --output out.png diagram.drawio
drawio --export --format pdf  --crop --output out.pdf diagram.drawio
drawio --export --format svg  --page-index 1 --output out-p2.svg diagram.drawio
```

macOS binary path is `/Applications/draw.io.app/Contents/MacOS/draw.io`; Linux is usually `drawio` or `/opt/drawio/drawio`; Windows is `"C:\Program Files\draw.io\draw.io.exe"`. Export is headless and safe in CI. If the CLI is unavailable, say so and hand over the `.drawio` source only — never substitute a screenshot.

**Export hygiene.** SVG with `--embed-svg-fonts` keeps text from reflowing on machines without Helvetica. PNG at `--scale 2` for retina decks. Never export at 1× for anything a human will zoom.

---

## The Editing Contract

The file must survive being reopened by someone who did not draw it.

- **Name the page after the claim**, not "Page-1".
- **Group** only what must move together, and give the group a readable id. Over-grouping makes individual edits impossible; under-grouping makes moving a cluster a chore.
- **Keep one layer for annotations** so they can be toggled off for export.
- **Leave a note cell** with: owner, source of truth for the data, and the date the diagram was last verified.
- **No locked cells** unless the layout is genuinely fixed; a locked cell that must change becomes a screenshot of a workaround.

---

## Anti-Patterns

| Anti-pattern | Why it fails | Do instead |
|--------------|--------------|------------|
| Rainbow category palette | Hue reads as meaning; 8 hues mean 8 arbitrary categories | One accent + semantic colors; separate with position and labels |
| Shadows, gradients, glass, 3D | Adds noise, dates the file, harms print and grayscale | Flat fill, 1 px stroke |
| Icon-per-node clipart | Inconsistent stroke weight, unreadable at 50% zoom | Shape vocabulary + text |
| Every node the same size | No hierarchy; the reader cannot find the entry point | Size by role; emphasize one node |
| Arrows with no verb label | Reader guesses the contract | Label the action, ≤ 28 chars |
| Edges routed through boxes | Ambiguous termination | Waypoints around the shape |
| "Big ball of arrows" auto-layout | Topology without reading order | Pick a dominant axis, reorder, split |
| Two diagram types in one canvas | Two reading orders compete | One type per diagram; link pages |
| Text-as-design (giant paragraphs in boxes) | Boxes become documents | ≤ 3 lines per node, detail to notes |
| Mixed connector semantics | Solid and dashed used inconsistently | One legend, applied everywhere |
| Decorative title in a fancy font | Breaks export fonts and tone | Helvetica, 20 px, top-left |
| Everything emphasized | Nothing is | One accent element |
| Stale numbers with no date | Diagram lies silently | Note cell with verified date |

---

## Common Pitfalls

- **Compressed XML edited by hand.** The body is deflate+base64; hand edits corrupt it. Always author plain XML.
- **Missing root cells.** Omitting `id="0"`/`id="1"` produces a file draw.io refuses to open.
- **Relative vs absolute coordinates.** Children of a container use coordinates relative to the container. Mixing the two puts nodes in the wrong place after the first drag.
- **`html=1` forgotten.** `<br>` shows as literal text and long labels overflow instead of wrapping.
- **Text shorter than the box.** draw.io does not auto-grow vertices; set width/height from the content, not the other way round.
- **Edge labels colliding with nodes.** Nudge with `mxGeometry` `x`/`y` offsets on the edge, or place the label on the cleaner segment.
- **Copy-pasting styles between diagrams.** Palette drift; always copy from the reference snippet, not from last week's file.
- **Exporting before validating.** Broken edges and overlaps ship silently into the docs.
- **One canvas holding the whole system.** 40 nodes at 8 px font is unreadable at any zoom; split into pages.

---

## Verification

Before handing off, confirm:

1. `python3 scripts/check_profile.py <file>.drawio` exits 0 (errors), and every warning is either fixed or explained.
2. The file opens in draw.io desktop and every node can be dragged without detaching its edges.
3. Node count is within the budget for the chosen type.
4. Exactly one element carries the accent color.
5. Only the five type sizes appear in the file.
6. Every edge label is a verb phrase and under 28 characters.
7. The title states the claim; the note cell carries owner, source and date.
8. An export exists in the format the consumer asked for — and the `.drawio` source was shipped alongside it.

If any check fails, fix the source. Never patch the exported image.

---

## Files

- `scripts/check_profile.py` — validates structure, ids, geometry, overlaps, palette and style bans; `--budget N` overrides the node budget, `--strict` promotes warnings to errors.
- `references/drawio-xml-cheatsheet.md` — shape, style and edge attribute reference with copy-paste snippets.
