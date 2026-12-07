# Changelog

## [1.0.0] — 2026-12-07

- Initial release
- Overview: streaming as a distributed state machine, with three invariants
  (monotonic truth, one owner, always interruptible) and the four-layer
  transport/reducer/projection/component split; TTFT and frame budgets
- Token streaming architecture: transport selection table (POST+fetch, SSE,
  WebSocket, WebTransport), typed event union with monotonic `seq`, client
  pipeline, frame-vs-chunk parsing rules, delta batching via rAF/32–50 ms flush,
  markdown re-parse cost (O(n²) trap), AbortController cancellation
- Tool-call progress states: six-state machine (pending → streaming_args →
  running → succeeded/failed/cancelled → rendered) with UI, accessibility, and
  telemetry per state; name-before-args rule, 3-second silence rule, inline
  approval gate, parallel tools, per-tool timeouts
- Optimistic UI: explicit table of what may and may not be optimistic, client
  ids, idempotency keys, reconciliation, visible rollback
- Generative component rendering: tool-as-component vs JSON-spec registry vs
  sandboxed code generation; registry + `safeParse` pattern; no `eval`; URL/HTML
  sanitisation; layout reservation; four-step fallback ladder
- Resumable streams: `runId` + server event buffer, `after=lastSeq` replay,
  idempotent reducer, snapshot+deltas, single-writer lock, TTL expiry (410),
  heartbeats
- Error/retry UX: nine-class error taxonomy, resume vs retry vs regenerate,
  bounded backoff with jitter, partial-output preservation, honest error copy,
  buffered-stream degraded mode
- 16-row anti-pattern table
- Worked example: streaming research assistant with web search and a generated
  chart — full event trace, reducer, render states, resume path, failure path
- `scripts/check_stream_contract.py` — stdlib JSONL trace linter covering
  sequencing/dedupe, message and tool lifecycle, terminal-event rules, error
  events, progress fractions, and buffering detection; `--json`, `--strict`,
  and a built-in `--self-test`
- `references/streaming-ui-guide.md` — SSE framing parser, proxy/CDN streaming
  pitfalls, reducer invariants, batching and markdown cost table, tool timing
  model, registry/sanitisation detail, full resume protocol, accessibility for
  live regions, observability metrics, and a 12-case test matrix
- `evals/evals.json` — 9 cases, including two negative cases (CSS motion,
  prompt injection) to protect trigger precision
