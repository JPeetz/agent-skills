---
name: generative-ui-streaming-frontend
description: >-
  Use this skill when shipping streaming AI interfaces — token streaming,
  tool-call progress states, optimistic UI, generative component rendering,
  resumable streams and error/retry UX.
version: 1.0.0
author: Skill Foundry
license: MIT
category: frontend
tags: [streaming, ui, generative-ui, ai-frontend, react, realtime, components]
platforms: [claude-code, codex, cursor, gemini-cli, openclaw, copilot, windsurf]
permissions:
  files.read: true
  files.write: true
  network: false
  shell.execute: true
  dangerous: false
metadata:
  tags: [streaming, generative-ui, frontend, ai-interfaces]
---

# Generative UI & Streaming Frontend

A streaming AI interface is not "render text as it arrives." It is a **distributed state
machine**: a server produces an ordered event log over a lossy transport, and a client
renders it in a way that stays interruptible, resumable, and honest about what it actually
knows. Most streaming UIs ship the happy path — a `for await` loop appending to a string —
and then fail in production on the four things that always happen: the network blips, the
model calls a tool and goes silent for six seconds, the user hits stop mid-token, and the
structured payload arrives as invalid JSON because it was cut in half.

Three invariants govern every decision below:

1. **Monotonic truth** — the UI never displays state the server has not confirmed, and never
   displays stale state as current. A confirmed `seq` only moves forward.
2. **One owner** — a single reducer owns stream state. Components subscribe to slices; they
   never each hold their own `text` variable.
3. **Always interruptible** — every state has a cancel path, and cancel is idempotent,
   server-propagating, and preserves what was already rendered.

> **Design rule:** the stream is a log, not a video. Design the event contract first, then
> the reducer, then the components. A component-first design produces four places that
> each reimplement "what does `isLoading` mean."

## When to use this skill

Use when:
- Building a chat, copilot, agent console, or any surface that renders model output live
- Adding token streaming (SSE, `fetch` + `ReadableStream`, WebSocket) to a frontend
- Rendering tool calls / function calls with progress, arguments, and results
- Letting the model emit UI (charts, cards, forms, tables) via a component registry
- Handling disconnect, refresh, backgrounded tabs, and reconnect without losing output
- Designing retry, regenerate, and "stop generating" UX
- Reviewing an AI frontend that stalls, re-renders per token, or loses partial output on error

Do **not** use when:
- You are designing the visual system, tokens, and component architecture → `frontend-ui-engineering`
- You are consuming a pre-rendered design → `design-to-code`
- You are verifying rendered UI against a spec → `ui-verification`
- You need WCAG conformance auditing of the finished surface → `accessibility-compliance-audit`
- You are animating transitions and micro-interactions → `web-motion-and-animation`

## 1. Overview

Four layers, each with one job. Collapse them and the UI becomes untestable.

| Layer | Responsibility | Fails when |
|---|---|---|
| **Transport** | Bytes → ordered events, reconnect, cancel signal | Parser lives in components; no `seq`; no abort |
| **Reducer** | Events → one `RunState`, deduped by `seq` | Multiple `useState` per concern; late events applied |
| **Projection** | `RunState` → view models, batching, memoized | Re-parsing markdown per token; full re-render |
| **Component** | Render one block, one state, accessible | Component knows about fetch or transport |

The event contract is the product. Everything else is derived. Write it as a typed union
before writing a single component, and log it (`scripts/check_stream_contract.py` validates
recorded traces against the rules in §8).

**Budgets that shape the design.** Time-to-first-token under ~800 ms feels instant; past ~1.5 s
users assume it hung unless something moved. A 60-token/s stream is ~60 renders/s if you
`setState` per token — over the frame budget on mid-range hardware. Tool calls routinely take
2–10 s of silence, the single largest source of "is it broken?"

## 2. Token Streaming Architecture

### 2.1 Transport selection

| Transport | Direction | Use when | Cost |
|---|---|---|---|
| `POST` + `fetch` + `ReadableStream` | one-way | **Default.** You need a JSON body, auth headers, or >2 KB of input | You write the SSE/NDJSON parser |
| `EventSource` (SSE) | one-way | Trivial GET-only endpoints, no custom headers | Cannot POST; auto-reconnects without your control |
| WebSocket | bidirectional | Voice, collaborative cursors, client-side interrupts mid-run | Reconnect + multiplexing + auth are yours to build |
| WebTransport / HTTP/3 | bidirectional | Rare; high-frequency bidirectional binary | Browser support and infra maturity |

**Default to `POST` + fetch streaming with SSE framing.** `EventSource` cannot carry a request
body, and a chat turn does. Fetch streaming also gives you `AbortController` and `Last-Event-ID`
semantics you control rather than ones the browser invents.

### 2.2 Wire format

Every event carries a monotonically increasing `seq` and a type discriminator. Nothing
else is mandatory; everything else is payload. See `references/streaming-ui-guide.md` for the
full schema and the SSE framing rules (blank-line delimiters, `data:` prefix, heartbeats).

```ts
type StreamEvent =
  | { seq: number; type: "run.start";   runId: string; messageId: string }
  | { seq: number; type: "text.delta";  messageId: string; text: string }
  | { seq: number; type: "tool.start";  callId: string; name: string }
  | { seq: number; type: "tool.args";   callId: string; partialJson: string }
  | { seq: number; type: "tool.progress"; callId: string; step?: number; total?: number; label?: string }
  | { seq: number; type: "tool.end";    callId: string; status: "ok" | "error" | "cancelled"; summary?: string }
  | { seq: number; type: "ui.component"; component: string; props: unknown }
  | { seq: number; type: "message.end"; messageId: string; finish: "stop" | "length" | "tool" }
  | { seq: number; type: "error";       code: string; retryable: boolean; messageId?: string };
```

`seq` is the dedupe key, the ordering key, and the resume cursor. If your server cannot
produce one, add it — a client that cannot tell "out of order" from "new" will eventually
render text backwards.

### 2.3 The client pipeline

```
bytes → SSE/NDJSON parser → validate + normalize → reducer.dispatch → store
     → selector (memoized) → batched flush (~1 frame) → component
```

Rules that matter:

- **Parse once, in one place.** A `parseSSEStream(response.body)` async generator yields
  `StreamEvent`s. Components never see a `ReadableStream`.
- **Never `JSON.parse` a partial chunk.** Network chunks split JSON arbitrarily. Buffer to
  the delimiter (`\n\n` for SSE, `\n` for NDJSON) before parsing a frame. For streamed
  *arguments*, use a tolerant partial-JSON parser and treat failure as "still arriving."
- **Batch deltas before rendering.** Accumulate text in a ref; flush to state on
  `requestAnimationFrame` or a 32–50 ms timer. One render per frame, not per token.
- **Do not re-parse markdown on every token.** Either use an incremental markdown parser,
  or parse at most every 80–120 ms and render the raw tail as plain text. Re-parsing a
  growing 4 KB string per token is O(n²) and shows up as jank at ~40 tokens/s.
- **Cancel with `AbortController`**, and propagate to the server so the provider call stops.
  Abort must be safe to call twice and must leave already-rendered text intact.

### 2.4 Time-to-first-token

Render the assistant shell immediately (avatar, name, cursor) so the layout does not jump
when the first token lands. Reserve vertical space. If TTFT exceeds ~1.2 s, switch the
shell to a specific status ("Thinking…", "Searching docs…") — a static skeleton past 2 s
reads as broken.

## 3. Tool-Call Progress States

The tool call is where streaming UIs die. The model emits `tool.start`, then nothing for
seconds, then either text or another tool. Users read silence as failure and hit reload.

### 3.1 The state machine

`pending → streaming_args → running → (succeeded | failed | cancelled) → rendered`

| State | Trigger | UI | A11y |
|---|---|---|---|
| `pending` | `tool.start` | Tool name + spinner, "Preparing…" | `aria-busy="true"` |
| `streaming_args` | `tool.args` | Name + partial args ("Query: `clim…`") | Polite live region, throttled |
| `running` | args complete | Name + verb + elapsed; determinate bar if `tool.progress` | `role="status"` |
| `succeeded` | `tool.end` ok | Collapsed summary, expandable result | Expandable via button |
| `failed` | `tool.end` error | Error text + retry affordance | `role="alert"` once |
| `cancelled` | user stop | Greyed, "Stopped" | Polite |

### 3.2 Rules

- **Name before args.** `tool.start` carries the name; render it instantly. The user gets
  meaning at t=0 even though the arguments take 300 ms to stream.
- **Say what it is doing, specifically.** "Searching the web" beats "Loading…". If the tool
  emits `tool.progress`, render `step/total`; if not, show elapsed time after 3 s — a
  counter is proof of life, an indeterminate spinner is not.
- **Do not block text on tool completion.** Models interleave; a tool run and a text stream
  can coexist. Keep the transcript append-only in arrival order.
- **Approval is a state, not a modal ambush.** For write/destructive tools, insert an
  `awaiting_approval` block inline in the transcript with a diff preview, Approve/Deny, and
  a timeout that resolves to deny. Never a modal that steals focus mid-stream.
- **Parallel tools render as siblings**, each with its own state. One slow tool must not
  drag three fast ones back to "running".
- **Timeouts are per-tool**, surfaced as retryable failure — not an indefinite spinner. A
  tool with no terminal event at stream end is a contract violation (§8).

## 4. Optimistic UI Patterns

**Optimistic UI is for the user's own actions, never for model output.** You can predict
that a sent message appears; you cannot predict tokens.

| Action | Optimistic? | Why |
|---|---|---|
| Append user message to transcript | Yes | Deterministic, user-initiated |
| Show "sending" → "sent" on the bubble | Yes | Idempotent, reconciles by client id |
| Star / rate / bookmark a message | Yes | Toggle, cheap rollback |
| Rename a conversation | Yes | Local, reversible |
| Assistant text, tool results, component props | **No** | You do not know the tokens |
| Billing, credits deducted, irreversible writes | **No** | Must be server-confirmed |

Pattern:

1. **Client-generated id** (`crypto.randomUUID()`) on the user message; render at once with `status: "sending"`.
2. **Idempotency key** on the POST so a retry cannot double-create the turn.
3. **Reconcile** on `run.start`: map `clientId → messageId`, flip to `sent`; keep the client id for the session so reconnects match.
4. **Order by client sequence**, not arrival time — network echo reorders otherwise.
5. **Rollback visibly.** On failure keep the text, mark it "Not sent — retry", offer in-place resend; never silently delete what the user typed.

## 5. Generative Component Rendering

The model emits UI. Treat every emitted value as **untrusted input from a remote party** — it is.

| Approach | Mechanism | Safety | Use when |
|---|---|---|---|
| **Tool-as-component** | Model calls `render_chart` with schema-validated props | High — schema-gated | Default for app-owned components |
| **JSON spec → registry** | Model emits `{component, props}`; client maps to an allowlist | High — allowlist | Many components, server-driven |
| **Code generation** | Model emits JSX/HTML executed in a sandboxed iframe | Low — must isolate | Last resort; never in the app origin |

### 5.1 Registry pattern

```tsx
const REGISTRY = {
  chart: { schema: ChartProps, render: Chart },
  table: { schema: TableProps, render: DataTable },
  metric: { schema: MetricProps, render: MetricCard },
} as const;

function Generated({ component, props }: { component: string; props: unknown }) {
  const entry = REGISTRY[component as keyof typeof REGISTRY];
  if (!entry) return <UnknownComponentFallback name={component} raw={props} />;
  const parsed = entry.schema.safeParse(props);       // Zod / valibot, not a cast
  if (!parsed.success) return <InvalidPropsFallback errors={parsed.error.issues} />;
  return <entry.render {...parsed.data} />;
}
```

Rules:

- **Allowlist, never `eval`, never `new Function`, never dynamic import of a model-supplied
  path.** An unknown component renders a neutral fallback with the raw payload disclosed —
  that is a feature, not an error.
- **Validate props with a schema.** A cast (`as ChartProps`) is not validation; a model that
  omits `series` will crash the chart, not the parse.
- **No `dangerouslySetInnerHTML`** on model text without sanitation. No model-supplied URLs
  except `https:` (block `javascript:`, `data:` outside images, `file:`). Never auto-fetch a
  model-supplied URL server-side without an allowlist — that is SSRF.
- **Reserve layout during `streaming_args`.** Render the component's skeleton with real
  dimensions. A chart that pops in at 0 px and reflows to 320 px is a layout shift per turn.
- **Fallback ladder**: rich component → degraded component (table instead of chart) → text
  summary → raw JSON disclosure. Never a blank box.

## 6. Resumable Streams

Networks drop, tabs background, phones switch cells, users refresh. A stream that dies with
the socket loses work the user watched arrive.

### 6.1 Mechanism

1. Server assigns `runId` at `run.start` and keeps appending events to a **buffer** (Redis
   Stream, or an in-memory ring buffer with a TTL) keyed by `runId`.
2. Client persists `{conversationId, runId, lastSeq}` in `sessionStorage` per turn.
3. On reconnect or mount, the client calls `GET /runs/{runId}/events?after={lastSeq}` — or
   reconnects the fetch with `Last-Event-ID` — and replays from the cursor.
4. Reducer applies only events with `seq > lastSeq`, so replay is **idempotent** regardless
   of overlap.

**Snapshot + replay beats full replay.** Replaying 4,000 token events to reconstruct 3 KB
of text wastes bandwidth and time. Send one `text.snapshot` event with the current full
string at the resume point, then deltas.

### 6.2 Rules

- **One writer per run.** Take a lock on `runId` server-side so a second tab attaches as a
  *reader* instead of starting a second generation (double billing, divergent transcripts).
- **Retain completed runs ~5–10 minutes** for late reconnects, then return `410` and render
  "This response expired — regenerate?" rather than a silent empty bubble.
- **Never resume into a different run.** If the server has finalized and a new run started,
  the client must discard its cursor, not splice two runs.
- **Heartbeats** (`: ping` comments every 15 s) keep proxies from closing idle streams and
  let the client distinguish "quiet" from "dead" — reconnect only after 2 missed beats.
- **Test it deliberately**: throttle to offline in devtools mid-stream, background the tab
  for 60 s, refresh mid-generation. If the text is gone, resume is not implemented.

## 7. Error/Retry UX

### 7.1 Error taxonomy

| Class | Example | Retryable | UX |
|---|---|---|---|
| Transport drop | socket closed, 502 from proxy | Yes | Auto-resume from `lastSeq`; show "Reconnecting…" |
| Rate limit | `429` | Yes, delayed | Countdown from `Retry-After`, disable send |
| Provider 5xx | model API 500/503 | Yes, bounded | Backoff 1s/2s/4s + jitter, max 3, "Retrying (2/3)" |
| Content policy | refusal / filter | No | Explain plainly; offer rephrase |
| Context overflow | `context_length_exceeded` | No | "Conversation too long — start a new thread" |
| Tool failure | tool returns error | Depends | Model sees it and may recover; else retry button on the tool block |
| Client parse error | malformed frame | N/A | Skip frame, keep stream, emit telemetry — never crash the run |
| Auth | `401` | No | Re-auth flow, preserve draft |

### 7.2 Distinguish the three retries

- **Resume** — same `runId`, continue from `lastSeq`. For transport failures.
- **Retry** — new request, same input, same `requestId` (idempotent) or a new one if the
  prior run was confirmed failed. For provider/rate-limit failures.
- **Regenerate** — new `runId`, discard the partial, keep the user message. For "I don't
  like this answer."

Conflating them is the classic bug: pressing "Retry" after a dropped socket starts a
*second* generation and the user pays twice.

### 7.3 Non-negotiables

- **Partial output survives failure.** Never clear streamed text on error. Mark it
  incomplete at the cut point, keep it, and put the retry control there.
- **Bounded retries with visible state.** Show attempt count and a "Stop retrying" control.
  Unbounded silent retries drain quota and hide a real outage.
- **Honest copy.** "The connection dropped after 340 words — reconnect?" beats "Something
  went wrong." Name what failed, whether it is retryable, and what happened to their text.
- **Idempotency keys on every mutation** so retries cannot duplicate turns, charges, or writes.
- **Degraded mode**: if a proxy buffers SSE (responses arrive in one lump), detect
  "single delta at end" in telemetry and fall back to non-streaming request + spinner.

## 8. Anti-Patterns

| # | Anti-pattern | Why it fails | Do instead |
|---|---|---|---|
| 1 | `setState` per token | 60+ renders/s, dropped frames, jank on mobile | Batch in rAF / 32–50 ms (§2.3) |
| 2 | No `seq` on events | Cannot dedupe replay, cannot order, cannot resume | Monotonic `seq` as dedupe + cursor (§2.2) |
| 3 | `JSON.parse` on every chunk | Chunks split JSON arbitrarily → parse errors mid-stream | Buffer to delimiter, then parse (§2.3) |
| 4 | Re-parsing full markdown per token | O(n²) work; stalls late in long answers | Incremental parser or 80–120 ms throttle |
| 5 | Spinner with no label for tool calls | Silent 6 s gap reads as a hang | Named state + elapsed + progress (§3) |
| 6 | Blocking text until all tools finish | Transcript freezes for the slowest tool | Interleave, render in arrival order (§3.2) |
| 7 | `eval` / `new Function` on model-emitted UI | Model output is remote input → XSS/RCE | Registry + schema validation (§5.1) |
| 8 | `props as ChartProps` | A cast validates nothing; missing props crash | `schema.safeParse` + fallback (§5.1) |
| 9 | Model-supplied URL auto-fetched server-side | SSRF into the VPC / metadata | Allowlist + `https:` only, no auto-fetch |
| 10 | Clearing text on error | Destroys work the user watched arrive | Keep partial, mark incomplete, retry in place (§7.3) |
| 11 | One run per tab with no lock | Two tabs → two bills, divergent history | Single writer, others attach as readers (§6.2) |
| 12 | "Retry" that starts a new run after a drop | Double generation, double charge | Resume by `runId` + `lastSeq` (§7.2) |
| 13 | Optimistic rendering of assistant tokens | Displays predictions, then rewrites them | Optimistic only for user actions (§4) |
| 14 | Unbounded auto-retry | Hides outages, burns quota, no user escape | Max 3, backoff + jitter, visible stop (§7.3) |
| 15 | No heartbeat on the stream | Proxy kills idle socket; client cannot tell dead from quiet | `: ping` every 15 s, reconnect on 2 misses (§6.2) |
| 16 | Streaming state in multiple `useState`s | Impossible to reason about; races on resume | One reducer, one owner (§1) |

## 9. Worked Example: Chat with Search + a Chart

**Scenario.** A research assistant streams an answer, calls `web_search`, then renders a
chart from the results via `ui.component`. Mobile users drop connections; the transcript
must survive.

**Event trace** (validated by `scripts/check_stream_contract.py`):

```jsonl
{"seq":1,"type":"run.start","runId":"r_88","messageId":"m_1"}
{"seq":2,"type":"text.delta","messageId":"m_1","text":"Let me look that up."}
{"seq":3,"type":"tool.start","callId":"c_1","name":"web_search"}
{"seq":4,"type":"tool.args","callId":"c_1","partialJson":"{\"q\":\"EU AI Act"}
{"seq":5,"type":"tool.args","callId":"c_1","partialJson":" timeline\"}"}
{"seq":6,"type":"tool.progress","callId":"c_1","step":1,"total":3,"label":"3 sources"}
{"seq":7,"type":"tool.end","callId":"c_1","status":"ok","summary":"3 results"}
{"seq":8,"type":"text.delta","messageId":"m_1","text":"Obligations phase in from 2025."}
{"seq":9,"type":"ui.component","component":"chart","props":{"series":[2,5,9],"labels":["25","26","27"]}}
{"seq":10,"type":"message.end","messageId":"m_1","finish":"stop"}
```

**Reducer** (one owner, dedupe by `seq`):

```ts
function reduce(s: RunState, e: StreamEvent): RunState {
  if (e.seq <= s.lastSeq) return s;                    // idempotent replay
  const next = { ...s, lastSeq: e.seq };
  switch (e.type) {
    case "run.start":   return { ...next, status: "streaming", runId: e.runId };
    case "text.delta":  return appendText(next, e.messageId, e.text);
    case "tool.start":  return openTool(next, e.callId, e.name);
    case "tool.end":    return closeTool(next, e.callId, e.status);
    case "ui.component": return appendBlock(next, { kind: "component", ...e });
    case "message.end": return { ...next, status: "done" };
    case "error":       return { ...next, status: "error",
                          error: { code: e.code, retryable: e.retryable } };
  }
}
```

**Rendered states.** User bubble appears optimistically on submit (client id, "sending").
At `seq 2` text streams with a caret. At `seq 3` an inline "Searching the web" block opens
and streams the query at `seq 4–5`. `tool.progress` makes it determinate. Text resumes at
`seq 8` *without* waiting for the component. The chart mounts at its reserved height with a
skeleton until props validate.

**Resume.** User backgrounds the tab at `seq 7`. Socket drops. On focus the client reads
`{runId:"r_88", lastSeq:7}` from `sessionStorage` and calls
`GET /runs/r_88/events?after=7`, which returns a `text.snapshot` plus `seq 8–10`. Reducer
ignores anything `≤ 7`. The chart never double-mounts.

**Failure path.** If the stream dies at `seq 5` with a transport error, the UI keeps
"Let me look that up." and the half-written query, marks the tool block "Connection lost —
resume", and offers Resume (same `runId`), not Regenerate.

## 10. Related Skills

- **frontend-ui-engineering** — component architecture, composition, design-system
  adherence, and accessibility *for the static parts* of every streaming surface. This skill
  assumes those standards and adds the stream/state machine on top; it does not restate them.
- **design-to-code** — turning a designed streaming state (skeletons, tool rows) into markup.
- **ui-verification** — screenshot/behavioral verification of the rendered states, including
  the loading and error states this skill specifies.
- **accessibility-compliance-audit** — WCAG review of live regions, focus management, and
  the approval gate.
- **web-motion-and-animation** — the caret, shimmer, and transition timing that make streams
  feel alive without causing layout shift.

## Quick reference

- **Contract first**: typed event union with `seq`; log and lint it before building UI.
- **Transport**: `POST` + fetch streaming; `AbortController` and resume semantics you own.
- **Reducer**: one owner; `seq > lastSeq` guard; no per-token `setState`.
- **Render**: batch per frame; incremental or throttled markdown; never re-parse per token.
- **Tools**: name instantly, stream args, show involved progress, never block text.
- **Generative UI**: registry + schema validation; no `eval`; fallback ladder.
- **Resume**: buffer events by `runId`, snapshot + deltas from `lastSeq`, one writer.
- **Errors**: preserve partial output; resume ≠ retry ≠ regenerate; bounded backoff.
