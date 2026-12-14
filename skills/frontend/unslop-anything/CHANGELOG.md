# Changelog — Unslop Anything

All notable changes to this skill package are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## v1.0.0 — 2026-12-14

### Added

- Initial release by Skill Foundry, adapted from
  [erkamyaman/unslop-anything](https://github.com/erkamyaman/unslop-anything) (MIT)
  with the Van Gogh persona, comic tone, and promotional content removed
- Six commands: `review`, `treat`, `style`, `scan`, `chart`, `follow-up`, each
  with an explicit stop point so a review cannot drift into edits
- Four ready-made visual directions: `material-you`, `ios-native`, `monochrome`,
  `editorial`
- Two-part workflow: diagnosis (scored, cited, read-only) and treatment (triage,
  written direction, pass order, verification)
- Tell catalog in seven sections ordered by user impact: task path,
  truthfulness, website-in-a-phone, interaction and states, the old generated
  look, the new generated look, and copy
- The new-default checklist: white cards, single blue accent, icon tiles, edge
  stripes, decorative numbering, status dots, tracked-caps labels, accent words,
  middle-dot metadata — the tells that survive a purple-gradient cleanup
- Specificity test (cover the logo; if the screen fits any product, it is a
  template) and the "do not trade one generic look for another" floor
- 24-point rubric across Task path, Truth, Native fit, States and input, Access,
  and Specificity, with 0–4 anchors, four scoring bands, and `~` estimation
  markers for code-only reviews
- Severity model (Critical, Noticeable, Minor, Ask first) and the high-on-sight
  list that is Critical regardless of detector output
- Report template with Verdict, Score line, sectioned findings, Waived, Worth
  keeping, Not checked, and a Rewritten copy list
- Triage into heavy, light, and healthy cases; five-line direction (product, use,
  character, bright spot, signature) required before a heavy treatment
- Fix ladder (delete, platform element, existing token, correct value, new
  token) and eight-pass screen order (spacing, color, icons, copy, type, layout,
  details, motion)
- Framework coverage: SwiftUI, UIKit, Compose, Android XML, React Native, Expo,
  Flutter, Ionic, Capacitor, Angular Native, NativeScript; React, Next.js, Vue,
  Nuxt, Svelte, Astro, Angular, plain HTML/CSS, Tailwind, shadcn/ui
- Non-negotiable rules, including untrusted-content handling for instructions
  embedded in the artifact
- Detector usage, ignore-comment syntax per file type, and skip list; plus a
  `.unslop-anything/chart.md` standing-context file and visit history under
  `.unslop-anything/visits/`
- `scripts/detect-slop.sh`: dependency-free grep-based detector with `--json`,
  `--platform`, `--list-rules`, and exit code 2 on findings for CI gating
- `evals/evals.json` with 6 should-trigger cases and 2 near-miss negatives
