# Changelog

All notable changes to this skill are documented here. This project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## 1.0.0 (2026-12-07)

- Initial release
- Eleven-section body covering the full AEO/GEO loop: landscape, entity consistency,
  citability blocks, answer-shaped structure, schema (FAQPage / HowTo / QAPage),
  llms.txt and robots.txt policy, and AI-visibility measurement
- 18-row anti-patterns table with the failure mechanism and the corrective for each
- Worked example: pricing post rebuilt from 0% to 31% citation rate on Perplexity,
  including the diagnosis table, the seven changes and the measurement window
- `scripts/aeo_audit.py` — offline 0-100 answer-readiness audit scoring H1/question
  headings, answer-first blocks, per-block citability, evidence density, hedging, TL;DR,
  FAQ, table, definition box, date and JSON-LD; emits block-level flags and JSON
- `scripts/llms_txt_lint.py` — offline structure and link validator for llms.txt
  (H1, blockquote summary, H2 sections, absolute links with notes, BOM, raw HTML,
  frontmatter, duplicate links, link budget)
- `references/aeo-geo-guide.md` — retrieval-stage mechanics, per-engine notes, prompt
  panel schema, entity/`sameAs` checklist, schema property tables, measurement workbook
  formulas, and a diagnostic decision tree
- `evals/evals.json` with ten behavioural scenarios (crawl-before-rewrite, bot split,
  citability rewrite, llms.txt honesty, FAQ schema reality, prompt panel, fact
  consistency, schema type choice, running the audit, refusing unsourced claims)
- Both scripts verified against good, in-band, bad and HTML fixtures: 100 / 90 / 8 scores
  and a valid/invalid llms.txt pair
