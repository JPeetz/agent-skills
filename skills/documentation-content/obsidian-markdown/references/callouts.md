# Obsidian Callouts Reference

A callout is a blockquote whose first line is `[!type]`. Everything else is ordinary Markdown, provided every line stays inside the quote.

## Anatomy

```markdown
> [!type] Optional title
> Body line one.
> Body line two.
```

- `> [!type]` — the marker; optional title follows on the same line.
- Every subsequent line starts with `>`.
- **No blank line between the marker and the body.**
- A blank line *inside* the callout is written as a bare `>`.
- Content after the callout needs a blank line before it, or it is absorbed.

## Foldable

```markdown
> [!note]+ Open by default
> Still foldable, but starts expanded.

> [!note]- Closed by default
> Starts collapsed; click the title to expand.
```

`+` = expanded, `-` = collapsed, no marker = not foldable.

## Type table

| Type | Common aliases | Color / icon intent |
|------|----------------|---------------------|
| `note` | — | blue, pencil |
| `abstract` | `summary`, `tldr` | teal, clipboard |
| `info` | — | blue, info circle |
| `todo` | — | blue, check circle |
| `tip` | `hint`, `important` | cyan, flame |
| `success` | `check`, `done` | green, check |
| `question` | `help`, `faq` | amber, question mark |
| `warning` | `caution`, `attention` | amber, triangle |
| `failure` | `fail`, `missing` | red, x |
| `danger` | `error` | red, zap |
| `bug` | — | red, bug |
| `example` | — | purple, list |
| `quote` | `cite` | grey, quote mark |

Aliases share the same rendering. Unknown types render as a `note` callout displaying the literal type name as the title — tolerated, but not intentional syntax.

## Nesting

Each nesting level needs one more `>`:

```markdown
> [!note] Outer
> Outer body.
> > [!warning] Inner
> > Inner body.
```

Nesting deeper than two levels renders but becomes hard to read; prefer splitting into separate callouts.

## Common content inside callouts

````markdown
> [!example]- What works inside
> - Lists
> - `inline code`
> - ==highlights==
> - [[Wikilinks]]
> - ![[Embedded note#^block]]
>
> ```js
> const x = 1;
> ```
>
> | Table | Cells |
> |-------|-------|
> | a     | b     |
````

Fenced code and tables inside callouts need the fence/table lines to start with `> ` too.

## Failure modes

| Symptom | Cause | Fix |
|---------|-------|-----|
| Body renders as a normal quote | Blank line after the marker | Remove it |
| Callout ends early | A line without `>` | Prefix the line, or use `>` alone |
| Title shows `[!note]` literally | Marker not at the start of the first quoted line | Move `[!note]` to position 1 |
| Fold toggle missing | No `+`/`-` suffix | Add one, or accept a non-foldable callout |
| Nested callout flattens | Inner lines use single `>` | Use `> >` |
| Following paragraph looks like part of the callout | No blank line after | Insert one blank line |

## Choosing a type

Match severity to action, not to aesthetics:

- `note` / `info` — context, not a problem
- `tip` — optional improvement
- `warning` — will cause a problem if ignored
- `danger` — data loss, security, or irreversible action
- `todo` / `success` — state tracking
- `quote` — verbatim external text, with attribution in the title
