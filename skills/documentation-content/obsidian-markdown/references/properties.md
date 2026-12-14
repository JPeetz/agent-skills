# Obsidian Properties Reference

Properties are the YAML block at the top of a note. Obsidian parses it into typed fields that appear in the Properties panel, in search, and in Dataview/Bases queries.

## File shape

```markdown
---
key: value
list:
  - one
  - two
---
Body starts here.
```

- The block must be the **first bytes** of the file. A leading blank line makes it body text.
- Exactly one `---` … `---` pair. A second block is plain content.
- Do not leave the file with an unclosed block — Obsidian treats the whole file as YAML.

## Types

Obsidian assigns each property a type based on its values. The type determines the editor control and how queries compare it.

| Type | Valid example | Watch out |
|------|---------------|-----------|
| Text | `status: accepted` | Quote values with `: `, `#`, starting `[`/`{`/`-`/`*`/`&`/`!`/`@`/`` ` `` |
| List | multi-line `- item`, or inline `[a, b]` | An inline list must stay on one line |
| Number | `confidence: 4` | `"4"` is text, `4` is a number — comparisons differ |
| Checkbox | `superseded: false` | Only `true`/`false`; `yes`/`no` become text |
| Date | `decided: 2026-12-14` | Must be ISO `YYYY-MM-DD` to be inferred as a date |
| Date & time | `reviewed: 2026-12-14T09:30:00` | ISO 8601; no timezone offset unless you add one |
| Link | `owner: "[[Joerg Peetz]]"` | **Must be quoted**, otherwise YAML reads `[[` as a nested list |

## Reserved keys

Obsidian itself consumes these. Do not repurpose them for other meanings.

| Key | Effect |
|-----|--------|
| `tags` | Populates the tag pane; no leading `#` in frontmatter |
| `aliases` | Extra names the note resolves under via `[[alias]]` |
| `cssclasses` | Adds CSS classes to the note's reading view |
| `publish` | Include/exclude on Obsidian Publish |
| `permalink` | Custom URL on Publish |
| `description` | Used by Publish and some plugins for previews |

## Quoting rules

Quote when the value:

- contains `: ` (colon + space) — `title: "Retry: Budget"`
- starts with `#`, `[`, `{`, `-`, `*`, `&`, `!`, `|`, `>`, `@`, `` ` ``, `%`
- is a wikilink or embed — `owner: "[[Name]]"`
- would otherwise parse as a boolean/number/date but must be text — `version: "1.0"`, `code: "007"`

Single quotes work too, but double quotes are the safer default (single quotes treat `''` as an escaped quote, which surprises people).

## Multi-value properties

```yaml
tags:
  - reliability
  - architecture/decisions

related:
  - "[[ADR Index]]"
  - "[[SLO Targets]]"

authors: [Joerg, Sam]        # inline form, one line only
```

Each list item containing a wikilink must be quoted individually.

## Editing discipline

- **Preserve key order.** Users sort properties deliberately, and Dataview table output often mirrors it.
- **Preserve unknown keys.** Anything not in the reserved table belongs to a plugin or personal convention. Copy it through untouched.
- **Don't add a property just to be helpful.** A new key changes how the note appears in every query. Add only what was asked for.
- **Empty value** (`status:`) is valid and renders as an empty field; prefer deleting the key over leaving debris unless the user's template requires it.

## Dataview-safe conventions

If the vault uses Dataview, field naming matters more than formatting:

- lowercase, single-word keys (`status`, `owner`, `decided`) — Dataview is case-sensitive on field names
- ISO dates, never `14/12/2026`
- `status` values from a fixed vocabulary (`proposed`, `accepted`, `superseded`) — free text fragments queries
- links as links (`"[[Name]]"`), not plain strings, so `owner` supports `WHERE contains(owner, [[X]])`
