# draw.io XML Cheatsheet

Copy-paste reference for authoring plain-XML `.drawio` files. All snippets assume cells are direct children of `<root>` with `parent="1"` unless noted.

---

## 1. File envelope

```xml
<mxfile host="app.diagrams.net" type="device">
  <diagram id="page-1" name="Page name is the claim">
    <mxGraphModel dx="1200" dy="800" grid="1" gridSize="10" guides="1" tooltips="1"
                  connect="1" arrows="1" fold="1" page="1" pageScale="1"
                  pageWidth="1169" pageHeight="826" math="0" shadow="0">
      <root>
        <mxCell id="0"/>
        <mxCell id="1" parent="0"/>
        <!-- cells here -->
      </root>
    </mxGraphModel>
  </diagram>
</mxfile>
```

Multiple pages = multiple `<diagram>` siblings. Use pages for overview + detail instead of one oversized canvas.

---

## 2. Base node style (house default)

```
rounded=1;arcSize=6;whiteSpace=wrap;html=1;fillColor=#FFFFFF;strokeColor=#52606D;strokeWidth=1;fontSize=12;fontFamily=Helvetica;fontColor=#1F2933
```

| Variant | Change |
|---------|--------|
| Emphasized | `strokeColor=#1F2933;strokeWidth=2` |
| Accented | `strokeColor=#0B6E4F` or `fillColor=#0B6E4F;fontColor=#FFFFFF` |
| External / boundary | `rounded=0` |
| Container | add `dashed=1;fillColor=#F5F7FA;strokeColor=#CBD2D9;verticalAlign=top;fontSize=14` |
| Terminal (pill) | `rounded=1;arcSize=50` |
| Annotation | `text;html=1;align=left;verticalAlign=top;fontSize=9;fontColor=#52606D;fillColor=none;strokeColor=none` |

---

## 3. Named shapes

```
shape=cylinder3;boundedLbl=1;        <!-- datastore -->
shape=rhombus;                        <!-- decision (or rhombus=1) -->
shape=parallelogram;perimeter=parallelogramPerimeter;  <!-- input/output -->
shape=note;size=12;                   <!-- annotation callout -->
shape=hexagon;perimeter=hexagonPerimeter2;  <!-- preprocessing -->
shape=ellipse;                        <!-- actor / start -->
shape=actor;                          <!-- sequence participant -->
shape=verticalLine;                   <!-- lifeline, Gantt column rule -->
shape=line;                           <!-- axis -->
shape=image;image=...;                <!-- avoid: bitmaps are not editable -->
```

Placement pattern for a vertex:

```xml
<mxCell id="n-svc" value="Payment service" vertex="1" parent="1" style="...base node style...">
  <mxGeometry x="320" y="160" width="160" height="60" as="geometry"/>
</mxCell>
```

Sizes by role: component 160×60, step 140×50, decision 120×80, datastore 120×70, terminal 140×44, sequence header 120×50.

---

## 4. Containers and swimlanes

```xml
<mxCell id="c-zone" value="Production VPC" vertex="1" container="1" parent="1"
        style="rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor=#F5F7FA;strokeColor=#CBD2D9;verticalAlign=top;fontSize=14;fontFamily=Helvetica;fontColor=#52606D">
  <mxGeometry x="240" y="100" width="640" height="320" as="geometry"/>
</mxCell>

<mxCell id="n-gw" value="API Gateway" vertex="1" parent="c-zone" style="...">
  <!-- x/y are RELATIVE to c-zone -->
  <mxGeometry x="40" y="80" width="160" height="60" as="geometry"/>
</mxCell>
```

Swimlane header height: `startSize=32` (default 23). Children start below it. Lane order = y order.

```xml
style="swimlane;html=1;startSize=32;fillColor=#F5F7FA;strokeColor=#CBD2D9;fontSize=14;fontFamily=Helvetica;fontColor=#52606D"
```

Horizontal lanes: `horizontal=0`.

---

## 5. Edges

House default:

```
edgeStyle=orthogonalEdgeStyle;rounded=1;arcSize=8;html=1;endArrow=block;endFill=1;strokeColor=#52606D;strokeWidth=1;fontSize=10;fontColor=#52606D
```

| Meaning | Style addition |
|---------|----------------|
| Data / control flow | `endArrow=block;endFill=1` |
| Dependency / reference | `endArrow=open;endFill=0` |
| Async / optional / failure | `dashed=1` (keep the arrowhead of its flow meaning) |
| Bidirectional | `startArrow=block;startFill=1` |
| No direction (axis, association) | `endArrow=none` |
| Flow volume (Sankey) | `strokeWidth` proportional, `endArrow=none;curved=0` |
| Inheritance (class / ER) | `endArrow=block;endFill=0`; composition `startArrow=diamondThin;startFill=1` |

Anchors and waypoints:

```xml
<mxCell id="e-a-b" value="retries" edge="1" parent="1" source="n-a" target="n-b"
        style="...;exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.5;entryDx=0;entryDy=0">
  <mxGeometry relative="1" as="geometry">
    <Array as="points">
      <mxPoint x="520" y="190"/>
      <mxPoint x="520" y="260"/>
    </Array>
  </mxGeometry>
</mxCell>
```

Anchor values: `0` = top/left, `0.5` = center, `1` = bottom/right. Fixed anchors (`exitX/exitY`) stop draw.io from re-routing an edge through a node after a drag.

Label offset when a label collides:

```xml
<mxGeometry x="-0.2" y="10" relative="1" as="geometry">
```

---

## 6. Labels and text

- In-cell text: `value="Line one&lt;br&gt;Line two"` with `html=1`.
- Detached text: `style="text;html=1;align=left;..."`, `connectable="0"`, width fixed, height generous.
- Never fix text length by shrinking `fontSize`; widen the box or cut words.
- Escape: `&amp;` `&lt;` `&gt;` `&quot;`; non-breaking space in HTML is `&amp;nbsp;` inside the attribute.

---

## 7. Geometry reference

| Attribute | Meaning |
|-----------|---------|
| `x`, `y` | Position, relative to parent (parent `1` = absolute) |
| `width`, `height` | Required on every vertex |
| `relative="1"` | Edge geometry (no x/y/width/height) |
| `<Array as="points">` | Waypoints, absolute coordinates |
| `sourcePoint` / `targetPoint` | Floating endpoint coordinates |

Grid is 10 px. Keep x/y/width/height on multiples of 10 unless a deliberate optical nudge is needed (±2 px max).

---

## 8. Multi-page and layers

```xml
<diagram id="detail" name="Detail — retry path">
```

Layers are `<mxCell id="layer-1" value="Annotations" parent="0"/>`; ordinary cells then use `parent="layer-1"` (with the layer's own geometry-less cell). Keep exactly one annotation layer so it can be hidden for export.

---

## 9. Export commands

```bash
drawio --export --format svg --embed-svg-fonts --output out/diagram.svg diagram.drawio
drawio --export --format png --scale 2 --output out/diagram.png diagram.drawio
drawio --export --format pdf --crop --output out/diagram.pdf diagram.drawio
drawio --export --format svg --page-index 1 --output out/page-2.svg diagram.drawio
```

Binary paths: macOS `/Applications/draw.io.app/Contents/MacOS/draw.io`; Linux `drawio` or `/opt/drawio/drawio`; Windows `"C:\Program Files\draw.io\draw.io.exe"`.

---

## 10. Style ban list

Never emit: `shadow=1`, `glass=1`, `sketch=1`, `gradientColor=...`, `fillStyle=...` (hatch/gradient), `comic=1`, `fontFamily=Comic Sans MS`, `shape=image`, `rounded=0;shadow=1;gradientColor=...` combos, or clipart PNGs embedded as data URIs.

`scripts/check_profile.py` flags each of these.
