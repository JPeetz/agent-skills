---
name: obsidian-markdown
description: >-
  Use this skill when creating or editing notes in an Obsidian vault or when the
  user mentions wikilinks, callouts, embeds, frontmatter properties, block
  references, canvas-adjacent note syntax, or Obsidian Flavored Markdown. Produces
  valid Obsidian syntax — [[wikilinks]], ![[embeds]], > [!callout] blocks, YAML
  properties, tags, comments, highlights, math, Mermaid, and footnotes. Does NOT
  cover generic CommonMark/GitHub-Flavored Markdown rendering or non-Obsidian
  editors. Primary keywords: obsidian markdown, wikilink, internal link, embed,
  callout, admonition, frontmatter, properties, dataview fields, block id, block
  reference, alias link, tags, obsidian vault, markdown note. For all major
  agentic platforms.
version: 1.0.0
author: Skill Foundry
license: MIT
compatibility: >-
  Cross-platform: Claude Code, OpenAI Codex, GitHub Copilot, Cursor, Windsurf,
  Gemini CLI, OpenClaw, Hermes Agent, OpenCode, and any SKILL.md-compatible agent.
  Output targets Obsidian Flavored Markdown (Obsidian 1.x+) only — syntax such as
  wikilinks, embeds, callouts, and properties will not render in plain Markdown
  viewers.
tags:
  - obsidian
  - markdown
  - wikilinks
  - callouts
  - embeds
  - frontmatter
  - properties
  - note-taking
  - knowledge-base
  - pkm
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

# Obsidian Markdown

Writes Obsidian Flavored Markdown: wikilinks, embeds, callouts, properties, and the small syntax extensions that make a vault navigable instead of just readable.

> **Compatibility:** This skill targets **Obsidian Flavored Markdown only**. Wikilinks, `![[embeds]]`, `> [!callouts]`, and YAML properties are Obsidian-specific (some also work in Foam/Logseq). They do **not** render on GitHub, in most CMSs, or in plain CommonMark. If the note must also render elsewhere, say so and offer a dual-format or standard-Markdown fallback.

---

## Overview

Obsidian Flavored Markdown = CommonMark + a small set of vault-native extensions:

| Extension | Syntax | Purpose |
|-----------|--------|---------|
| **Wikilink** | `[[Note]]` | Link to a note, heading, or block without paths |
| **Embed** | `![[Note]]` | Transclude note content, a heading, a block, or a file |
| **Callout** | `> [!note]` | Typed, optionally foldable admonition block |
| **Properties** | YAML frontmatter | Typed metadata that Obsidian reads as fields |
| **Tags** | `#tag`, `#area/topic` | Inline or frontmatter classification |
| **Comment** | `%%hidden%%` | Content invisible in reading view |
| **Highlight** | `==text==` | Colored mark highlight |
| **Block ID** | `^block-id` | Stable anchor for linking/embedding a paragraph |
| **Math** | `$x$`, `$$x$$` | LaTeX inline and display |
| **Mermaid** | ` ```mermaid ` | Diagrams rendered in-note |
| **Footnote** | `[^1]` | Reference-style notes |

**Core principle: link by name, not by path.** Obsidian resolves `[[Note Name]]` wherever the file lives. Retyping `../folder/note.md` breaks on move and rename; a wikilink survives both.

---

## When to Use

- Creating or editing any `.md` file inside an Obsidian vault
- The user asks for a "note", "daily note", "MOC", "Zettelkasten note", or "vault entry"
- The user mentions wikilinks, backlinks, embeds/transclusion, callouts, properties/frontmatter, tags, or block references
- Restructuring a vault: splitting notes, adding links, converting links to embeds
- Writing content that must be Dataview-queryable (properties with consistent field names)

### Do NOT Use For (near-miss negatives)

- **Generic Markdown questions** — "how do I make a table in Markdown", "what's ATX heading syntax" → plain Markdown knowledge; do not introduce wikilinks or callouts
- **GitHub README / docs sites** — GitHub-Flavored Markdown, no `[[links]]`, no `> [!note]` (GitHub's `> [!NOTE]` alerts are a different, narrower syntax — do not conflate)
- **Docs-as-code (MkDocs, Docusaurus, Hugo)** — relative paths and standard links; wikilinks break the build
- **Notion, Confluence, Google Docs, Roam, Logseq** — different syntax; Logseq shares `[[ ]]` but not callouts/properties format
- **Obsidian plugin development** (Dataview queries, Templater scripts) — that is plugin API work, not note syntax
- **Canvas (`.canvas`) files** — JSON format, not Markdown

---

## Wikilinks

### Basic forms

```markdown
[[Note Name]]                    link to a note anywhere in the vault
[[Note Name|display text]]       link with alias text
[[Note Name#Heading]]            link to a heading in that note
[[Note Name#Heading|alias]]      heading link with alias
[[#Heading]]                     link to a heading in the current note
[[Note Name#^block-id]]          link to a specific block
[[Note Name#^block-id|alias]]    block link with alias
```

Rules:

- **Omit the `.md` extension.** `[[Note]]`, not `[[Note.md]]` (Obsidian tolerates the extension, but it is noise).
- **Paths are optional.** Use `[[folder/Note]]` only to disambiguate two notes with the same basename.
- **Display text after `|`** can be anything, including spaces and punctuation: `[[2026-12-14|today]]`.
- **Heading text is literal**, not slugified: `[[Note#My Heading]]`, not `[[Note#my-heading]]`.
- **`|` inside an alias** must be escaped as `\|` in tables (Obsidian's table parser will otherwise split the cell).
- **Case-insensitive resolution**, but preserve the note's real capitalization for readability.

### Aliases from frontmatter

`aliases` in a note's properties make it linkable under any listed name:

```yaml
---
aliases:
  - ADR
  - decision record
---
```

Now `[[ADR]]` resolves to that note. Prefer defining aliases over duplicating notes.

### Block references

Attach an ID to a block (paragraph, list item, quote, table row):

```markdown
The retry budget is capped at 3 attempts. ^retry-budget
```

Then link to it from anywhere: `[[Reliability Notes#^retry-budget]]`. IDs are vault-unique enough in practice that a bare `[[^retry-budget]]` also works, but the note-qualified form is clearer. Block IDs must be alphanumeric plus hyphens — no spaces.

---

## Embeds (Transclusion)

Prefix any wikilink with `!`:

```markdown
![[Note Name]]                     entire note
![[Note Name#Heading]]             just that section
![[Note Name#^block-id]]           just that block
![[image.png]]                     image
![[diagram.svg|400]]               image, 400px wide
![[photo.jpg|300x200]]             image, exact dimensions
![[paper.pdf]]                     PDF (page 1 inline, scrollable)
![[paper.pdf#page=3]]              PDF at a page
![[clip.m4a]]                      audio player
```

- **Embeds are live, not copies.** Editing the source changes every embed. That is the point — and the hazard: never edit an embed expecting a local change.
- **Do not embed a note inside itself** (directly or via a cycle). Obsidian guards against infinite recursion by truncating, but the result is confusing.
- **Heading embeds include everything** under that heading until the next heading of the same or higher level.
- **Alias text is ignored on embeds** — `![[Note|alias]]` displays the content, not the alias.

See `references/embeds.md` for sizing, media types, and troubleshooting.

---

## Callouts

A callout is a blockquote whose first line is `[!type]`:

```markdown
> [!note] Optional custom title
> Body content. Markdown works here — lists, links, `code`, even embeds.

> [!warning]+ Expanded by default
> Use `+` to open, `-` to collapse:

> [!tip]- Collapsed by default
> Foldable callouts are click-to-toggle.
```

### Standard types

`note`, `abstract`/`summary`/`tldr`, `info`, `todo`, `tip`/`hint`/`important`, `success`/`check`/`done`, `question`/`help`/`faq`, `warning`/`caution`/`attention`, `failure`/`fail`/`missing`, `danger`/`error`, `bug`, `example`, `quote`/`cite`.

Aliases map to the same icon+color. Use the canonical name (`note`, `warning`, `danger`) unless the alias reads better in context (`tldr`, `faq`).

### Rules that break callouts

- **No blank line between the `[!type]` line and the body** — a blank line ends the blockquote and the body escapes the callout.
- **Every continuation line starts with `>`** — including blank lines inside the callout, which must be `>` alone.
- **Content after the callout needs a blank line** before normal text resumes.
- **Nesting** requires more `>` on the inner callout: `> > [!note]`.
- **Unknown types still render**, as a plain `note`-styled callout with the unknown name as title. Not an error — but don't rely on it.

See `references/callouts.md` for the full type table and nesting patterns.

---

## Properties (Frontmatter)

YAML at the very top of the file, delimited by `---`:

```yaml
---
title: Retry Budget
aliases:
  - retry
tags:
  - reliability
  - architecture/decisions
status: accepted
decided: 2026-12-14
reviewed: 2026-12-14T09:30:00
owner: "[[Joerg Peetz]]"
confidence: 4
superseded: false
---
```

Obsidian infers a **type** per property from its values, and the type governs how the UI edits it:

| Type | Example | Notes |
|------|---------|-------|
| Text | `status: accepted` | Default; quote values containing `:` `#` `[` `{` |
| List | `tags:\n  - a\n  - b` | Also accepts inline `[a, b]` in newer versions |
| Number | `confidence: 4` | Unquoted; `"4"` becomes text |
| Checkbox | `superseded: false` | `true`/`false` only |
| Date | `decided: 2026-12-14` | ISO `YYYY-MM-DD`; inferable as date |
| Date & time | `reviewed: 2026-12-14T09:30:00` | ISO 8601; local time, no offset by default |
| Link | `owner: "[[Joerg Peetz]]"` | Must be quoted in YAML |

Reserved keys Obsidian itself reads: `tags`, `aliases`, `cssclasses`, `publish`, `permalink`, `description`. Do not repurpose them.

Rules:

- **Quote anything starting with a special character** or containing `: `. `title: Retry: Budget` is invalid YAML; `title: "Retry: Budget"` is fine.
- **Keep existing key order and unknown keys** when editing a note. Users and plugins (Dataview, Bases) depend on both.
- **One `---` block only, at byte 0.** A second block is body text, not properties.
- **Empty property** = key with no value (`status:`), which Obsidian shows as an empty text field.

See `references/properties.md` for the full type system and Dataview-safe conventions.

---

## Tags

```markdown
#reliability              simple tag
#architecture/decisions   nested tag (hierarchy, not folders)
#status/2026/q4           deep nesting
```

- **No spaces.** `#machine learning` is the tag `#machine` plus the word "learning". Use `#machine-learning` or `#machine_learning`.
- **Nested tags** use `/` and are queryable as `#architecture` (parent matches children).
- **Frontmatter alternative:** `tags: [reliability, architecture/decisions]` — cleaner for notes with many tags, and invisible in the body.
- **Don't mix conventions** within a vault. Pick inline or frontmatter and stay consistent; both work, but consistency is what makes search usable.
- **Tags in code blocks and inline code are not tags.** Neither is `#` followed by a bare number (`#1` is a heading-adjacent literal, not a tag).

---

## Comments, Highlights, and Emphasis

```markdown
%%This is hidden in reading view — visible in edit mode.%%

%%Multi-line
comments work too.%%

==Highlighted text== renders with a colored background.

**Bold**, *italic*, ***bold italic***, ~~strikethrough~~, `inline code`.
```

- `%% %%` comments are stripped from reading view, PDF export, and published sites — safe for working notes, **not** for secrets (they remain in the file).
- Highlight color is theme-dependent. There is no per-highlight color syntax in core Obsidian; color requires the Highlightr plugin (`=={color}text==`), which is plugin-specific — do not emit it unless asked.

---

## Math (LaTeX)

```markdown
Inline: $E = mc^2$ and $\alpha + \beta$.

Display:
$$
\int_0^\infty e^{-x^2}\,dx = \frac{\sqrt{\pi}}{2}
$$
```

- Blank lines around `$$` blocks; otherwise the parser may swallow them into a paragraph.
- Escape `$` in prose as `\$` when you mean currency: `\$5`.
- Chemistry (`\ce{}`), units, and physics packages require enabling them in Settings → Math; assume plain MathJax unless told otherwise.

---

## Mermaid Diagrams

````markdown
```mermaid
flowchart LR
  A[Capture] --> B{Triage}
  B -->|urgent| C[Act now]
  B -->|later| D[Someday/Maybe]
```
````

- First line inside the fence is the diagram type: `flowchart`, `sequenceDiagram`, `classDiagram`, `stateDiagram-v2`, `erDiagram`, `gantt`, `pie`, `mindmap`, `timeline`.
- **Quote labels containing punctuation** — `A["Retry (3x)"]` — parentheses and brackets break unquoted node labels.
- Mermaid renders in reading view and export; it does **not** render in edit mode (source only).

---

## Footnotes

```markdown
Claim with a source.[^1] Another.[^note]

[^1]: First footnote text.
[^note]: Named footnotes also work and are easier to keep track of.
```

- Footnotes render at the bottom of the note, numbered in order of first reference.
- IDs are note-local; they do not link across notes.
- Keep footnote text on one line or indent continuation lines — a blank line plus unindented text ends the footnote.

---

## Complete Example

````markdown
---
title: Retry Budget
aliases:
  - retry
tags:
  - reliability
  - architecture/decisions
status: accepted
decided: 2026-12-14
owner: "[[Joerg Peetz]]"
confidence: 4
---

# Retry Budget

Decision record for capping retries in the ingest pipeline. See [[ADR Index]] and the upstream constraint in [[SLO Targets#Error budget|the error budget section]].

> [!warning] Supersedes `retry-v0`
> The previous unbounded retry policy caused the 2026-11-30 incident.
> See [[Incident 2026-11-30#^root-cause]].

## Decision

Cap retries at 3 attempts with exponential backoff. ^retry-budget

| Attempt | Delay |
|---------|-------|
| 1       | 1s    |
| 2       | 4s    |
| 3       | 16s   |

## Rationale

Dead-letter volume drops ~70% in simulation.[^sim] The trade-off is slower failure detection.

> [!example]- Simulation excerpt
> ![[Simulation 2026-12-10#^summary]]

```mermaid
flowchart LR
  A[Request] --> B{Attempt <= 3?}
  B -->|yes| C[Retry with backoff]
  B -->|no| D[Dead-letter]
```

%%TODO: re-run simulation once the p99 latency fix lands.%%

[^sim]: Internal simulation, 2026-12-10. See [[Simulation 2026-12-10]].
````

---

## Common Pitfalls

| Pitfall | Symptom | Fix |
|---------|---------|-----|
| `[[Note.md]]` | Ugly link text, inconsistent with vault | Drop the extension |
| `[[Note#my-heading]]` | Link resolves to nothing | Use the literal heading text: `[[Note#My Heading]]` |
| Alias in heading link without `\|` inside a table | Table cell splits | Escape: `[[Note#Head\|alias]]` |
| `![[Note]]` inside the same note | Content vanishes / recursion | Embed a different note, or link instead |
| Blank line right after `> [!note]` | Body escapes the callout, renders as a quote | Remove the blank line; use `>` on empty lines |
| Unquoted `title: A: B` | YAML parse error, properties panel breaks | Quote the value |
| `tags: #a, #b` in frontmatter | Tags stored as one literal string with `#` | Omit `#` in frontmatter, use a YAML list |
| `#machine learning` inline | Two tags: `#machine` + text | Use hyphens |
| `$$` math without blank lines | Renders as inline text | Surround with blank lines |
| Mermaid label with `(` unquoted | Parse error, diagram fails | `A["text (x)"]` |
| Writing files with `\n` only, no trailing newline | Obsidian's editor shows no final newline; diffs churn | Always end files with a newline |
| Rewriting frontmatter wholesale | User's Dataview queries silently break | Preserve key order and unknown keys; edit surgically |

---

## Safety Rules

1. **Never overwrite a note without reading it first.** Obsidian notes carry properties that plugins (Dataview, Bases, Tasks, Templater) depend on.
2. **Edit surgically.** Change the requested sections; leave frontmatter ordering, existing keys, comments, and unrelated prose intact.
3. **Preserve unknown frontmatter keys.** If a key isn't documented here, it belongs to a plugin or the user's convention — leave it as-is.
4. **Back up before bulk restructuring.** Splitting/merging or mass link-rewriting should produce a diff or a copy first (`note.bak.md` outside the vault, not inside it — `.md` backups get indexed as notes).
5. **Don't invent note names.** A wikilink to a note that doesn't exist creates an "unresolved link" (a stub). That is legitimate for intentional future notes, but never present an invented link as if the note exists — verify with a vault search first.
6. **No secrets in `%%comments%%`.** They are hidden in view but plain text in the file.
7. **Never emit plugin-only syntax** (Highlightr colors, Dataview `::` inline fields, Templater `<% %>`) unless the user names the plugin and asks for it.

---

## Verification

Before finishing an Obsidian note:

- [ ] Frontmatter is the first thing in the file, single `---` block, valid YAML
- [ ] All values needing quotes are quoted (`:`, `#`, `[[ ]]`, leading special chars)
- [ ] `tags`/`aliases` are YAML lists without leading `#`
- [ ] Wikilinks omit `.md`; heading links use literal heading text
- [ ] Every embed starts with `!` and points at an existing note, heading, or block
- [ ] Callouts have no blank line after `[!type]`; continuation lines all start with `>`
- [ ] Block IDs are alphanumeric+hyphen and referenced as `#^id`
- [ ] `$$` math blocks have blank lines around them
- [ ] Mermaid node labels with punctuation are quoted
- [ ] No invented links presented as existing notes
- [ ] File ends with a newline; no CRLF
- [ ] If the note must render outside Obsidian, a compatibility caveat or plain-Markdown variant is provided

---

## Platform Compatibility Notes

| Platform | Notes |
|----------|-------|
| **Claude Code / Codex** | Best used with a vault path in context. Read the target note before editing; verify link targets with a file search. |
| **Obsidian + Local REST API / MCP** | Prefer the API over filesystem writes when Obsidian is running — it keeps the metadata cache and open editors in sync. |
| **OpenClaw / Hermes** | Pair with a vault-aware search tool so `[[links]]` are verified rather than guessed. Good fit for daily-note and MOC maintenance. |
| **Cursor / Windsurf** | No Obsidian rendering in-editor; validate syntax by inspection and open the vault in Obsidian to confirm. |
| **GitHub Copilot** | Will default to GFM idioms — explicitly instruct it to use Obsidian syntax, or it will emit relative links and no callouts. |

---

## References

- `references/properties.md` — property type system, reserved keys, quoting rules, Dataview-safe field conventions
- `references/callouts.md` — full callout type table, aliases, foldable and nested patterns
- `references/embeds.md` — embed targets, image sizing, PDF/audio handling, transclusion troubleshooting
