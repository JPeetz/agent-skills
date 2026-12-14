# Changelog

## [1.0.0] - 2026-12-14

### Added
- Initial release of the obsidian-markdown skill
- SKILL.md covering wikilinks (aliases, headings, block references), embeds/transclusion, callouts (foldable, nested, full type table), properties/frontmatter typing, tags (inline and nested), comments, highlights, LaTeX math, Mermaid diagrams, and footnotes, plus a complete worked example
- Compatibility note scoping the skill to Obsidian Flavored Markdown only, with guidance for notes that must also render outside Obsidian
- Common Pitfalls table and Safety Rules (surgical edits, preserve unknown property keys, no invented link targets, no secrets in comments)
- LICENSE (MIT)
- evals/evals.json with 8 evaluation cases: 5 shouldTrigger positives (wikilinks, callouts, properties, embeds, composite note) and 3 near-miss negatives (generic Markdown, GitHub README, plugin development)
- references/properties.md — property type system, reserved keys, quoting rules, editing discipline, Dataview-safe conventions
- references/callouts.md — callout anatomy, fold markers, full type/alias table, nesting, failure modes
- references/embeds.md — embed targets, image sizing, media types, troubleshooting, when not to embed

### Notes
- Ported from `obsidianmd/obsidian-skills` (obsidian-markdown), MIT. Body restructured into house format: overview table, when-to-use with near-miss negatives, syntax reference with failure modes, safety rules, verification checklist, and platform notes. Reference links are relative within the skill.

[1.0.0]: https://github.com/JPeetz/agent-skills/compare/initial...v1.0.0
