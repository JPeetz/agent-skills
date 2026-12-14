# Obsidian Embeds Reference

An embed transcludes content from another file. It is a wikilink prefixed with `!`.

## Targets

```markdown
![[Note]]                    entire note
![[Note#Heading]]            that heading's section, until the next same-or-higher heading
![[Note#^block-id]]          a single block
![[Note#^block-id|alias]]    alias is ignored for embeds — prefer the plain form
![[image.png]]               any vault image
![[doc.pdf]]                 PDF, page 1 inline with scroll
![[doc.pdf#page=3]]          PDF opened at page 3
![[audio.m4a]]               audio player
![[video.mp4]]               video player
```

Embeds resolve the same way wikilinks do: by basename anywhere in the vault, case-insensitive, no `.md` needed for notes.

## Image sizing

```markdown
![[diagram.png]]             natural size
![[diagram.png|400]]         width 400px, height auto
![[diagram.png|400x250]]     exact 400x250 (may distort)
![[diagram.png|alt text]]    note: Obsidian treats the value as a size/alias, not alt text
```

Standard Markdown alternatives (`![alt](path)`) still work and are the right choice for external URLs. Use `![[ ]]` for vault-local files so moves and renames don't break them.

## Behavior

- **Live transclusion.** The embed reflects the source at render time. There is no copy to keep in sync, and no way to edit the embed locally.
- **Heading embeds** include subordinate headings, callouts, tables, and code under that heading.
- **Block embeds** show only the referenced block, rendered as a quote-like card.
- **Cycles** (a note embedding itself, directly or transitively) are truncated by Obsidian rather than crashing — but output is confusing. Never embed the current note in itself.

## Images and media

- Obsidian indexes common formats (png, jpg, gif, svg, webp, pdf, mp3, m4a, wav, mp4, webm).
- SVG embeds render inline; scripts inside SVG are not executed.
- Very large images can slow reading view — size them (`|800`) rather than shipping full-resolution screenshots into notes.
- Attachment location is controlled by Settings → Files & Links. When creating new attachments, match the vault convention rather than inventing a folder.

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| Text shows instead of content | Missing `!` | Prefix the wikilink |
| "Unable to find" / unresolved | Wrong name, or file not indexed | Verify the exact basename with a vault search |
| Whole note embedded when a section was intended | Heading text mismatch | Use the literal heading; check spelling and capitalization |
| Embed empty | Block ID typo, or ID attached to a different block | Confirm `^id` sits on the target block |
| Image huge or tiny | No size given | Add `|width` or `|widthxheight` |
| Embed inside a callout escapes the callout | Line lacks `>` | Prefix the embed line with `> ` |

## When not to embed

- The source is likely to change in ways the reader shouldn't see — quote it instead.
- The target note is long (hundreds of lines); embed a heading or block, never the whole note.
- The content must survive the source's deletion (published docs, exports) — copy it, and link for provenance.
