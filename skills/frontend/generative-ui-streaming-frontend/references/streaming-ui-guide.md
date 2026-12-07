# Streaming UI Engineering Guide

Companion detail for `generative-ui-streaming-frontend`. SKILL.md states the rules; this
file gives the engineering specifics — transport mechanics, the reducer shape, delta
batching, tool-call timing, registry design, resume protocol, and the test matrix.

---

## 1. Transport mechanics

### 1.1 SSE framing over `fetch`

`EventSource` cannot send a body or custom headers, so for chat you POST and parse the body
yourself. The framing rules are small and exact:

- Fields are `field: value\n`; multiple `data:` lines concatenate with `\n`.
- An event ends at a **blank line** (`\n\n`). Never parse before you see it.
- Lines starting with `:` are comments — use them as heartbeats (`: ping\n\n`).
- `id:` sets `Last-Event-ID` for `EventSource`; with fetch you track your own cursor.

```ts
async function* parseSSE(body: ReadableStream<Uint8Array>): AsyncGenerator<StreamEvent> {
  const reader = body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let boundary: number;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const frame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const data = frame
        .split("\n")
        .filter((line) => line.startsWith("data:"))
        .map((line) => line.slice(5).trimStart())
        .join("\n");
      if (data) yield JSON.parse(data) as StreamEvent;
    }
  }
}
```

Two failure modes to guard: `TextDecoderStream` splits multi-byte characters correctly by
design (do not `TextDecoder` per chunk without `{stream:true}`), and a proxy that buffers
will deliver everything at `done` — detect via the single-large-delta heuristic.

### 1.2 Which transport

| Constraint | Choice |
|---|---|
| Chat turn with a JSON body | `POST` + fetch streaming |
| GET-only, public, no auth header | `EventSource` (browser handles reconnect) |
| Client must interrupt mid-run interactively | WebSocket |
| Voice / audio out | WebSocket or WebTransport |
| Behind an aggressive CDN/proxy that buffers | Non-streaming + spinner (degraded) |

### 1.3 Proxy and CDN settings that break streaming

- `Content-Encoding: gzip` at a proxy that buffers until flush — disable compression on the
  event endpoint or set `X-Accel-Buffering: no` (nginx) / `Cache-Control: no-transform`.
- HTTP/1.1 keep-alive timeouts under ~30 s — send heartbeats every 15 s.
- Lambda/edge functions that buffer the whole response — use a streaming-capable runtime
  (Node `stream`, Workers `TransformStream`, Fly/Render long-lived HTTP).
- Load balancers with a 60 s idle timeout — heartbeats, and cap single-turn duration.

---

## 2. Reducer shape

One reducer, one state object, one place where `seq` is checked.

```ts
type Block =
  | { kind: "text"; messageId: string; text: string; complete: boolean }
  | { kind: "tool"; callId: string; name: string; state: ToolState; args: string; summary?: string }
  | { kind: "component"; component: string; props: unknown; validated: boolean };

type RunState = {
  status: "idle" | "connecting" | "streaming" | "awaiting_tool"
        | "awaiting_approval" | "done" | "error" | "cancelled";
  runId?: string;
  lastSeq: number;
  blocks: Block[];
  error?: { code: string; retryable: boolean; attempt: number };
};
```

Invariants to assert in tests:

1. `lastSeq` is non-decreasing.
2. Feeding the same event twice leaves state identical (`reduce(reduce(s,e),e) === reduce(s,e)`).
3. Replaying the whole log from `seq 1` produces the same final state as live application.
4. Every `blocks` element with `kind: "tool"` has a terminal `state` once `status === "done"`.

Invariant 3 is the one that catches most resume bugs, and it is a pure function test — no
browser, no network.

---

## 3. Delta batching and render cost

Naive: `setText(prev => prev + token)` per token. At 60 tok/s that is 60 React commits/s
plus 60 markdown parses of a growing string.

Batched:

```ts
const pending = useRef("");
const scheduled = useRef(false);

function onDelta(text: string) {
  pending.current += text;
  if (scheduled.current) return;
  scheduled.current = true;
  requestAnimationFrame(() => {
    scheduled.current = false;
    const chunk = pending.current;
    pending.current = "";
    dispatch({ type: "flush", text: chunk });
  });
}
```

Notes:

- rAF ties flush to paint; a 32–50 ms timer is a reasonable alternative on low-power devices.
- Flush synchronously on terminal events (`message.end`, `error`) so the final text is never
  left in the ref.
- Keep the un-flushed tail visible as plain text if the markdown parser is throttled.

### Markdown cost

| Strategy | Cost per token | Fidelity |
|---|---|---|
| Parse whole string per token | O(n²) | Exact |
| Parse on 80–120 ms throttle | O(n) amortized | Slight lag on last block |
| Incremental/streaming parser | O(delta) | Exact, more code |
| Render plain text, parse at end | O(1) | No live formatting |

Default: throttled full parse for short answers, incremental parser past ~2 KB.

---

## 4. Tool-call timing model

```
t=0     tool.start        → render labeled row, aria-busy
t≈50ms  tool.args (×n)    → show partial args, indent, monospace
t≈300ms args complete     → "Running…"
t≈3s    no progress event  → start elapsed timer
t=2–10s tool.end          → collapse to summary, announce result
```

Design points:

- **The 3-second silence rule.** Below 3 s an indeterminate spinner is fine. Above it, show
  elapsed seconds. Above 10 s, show a "still working" line with an option to cancel.
- **Partial args are a progress signal.** Streaming `{"q":"EU AI` proves the model is alive
  even when the tool has not started.
- **Never use a modal for approval.** Inline block, keyboard reachable, default focus on
  Deny for destructive actions, and a timeout that resolves to deny.
- **Announce results once.** `role="alert"` on failure, `role="status"` on completion; two
  live regions announcing the same result is a screen-reader stutter.

---

## 5. Registry design for generative UI

### 5.1 Layers

```
model emits {component, props}
   → allowlist lookup        (unknown → fallback)
   → schema validation       (invalid → fallback + telemetry)
   → prop sanitisation       (URLs, HTML, numbers)
   → render with error boundary
```

An error boundary per generated component is mandatory: one bad chart must not unmount the
transcript.

### 5.2 Schema and sanitisation

```ts
const ChartProps = z.object({
  series: z.array(z.number()).min(1).max(5_000),
  labels: z.array(z.string()).max(5_000).optional(),
  title: z.string().max(200).optional(),
});
```

- Cap array lengths and string lengths — a model can emit a 100k-point series.
- Reject or normalise URLs: allow `https:` only, strip credentials, no `javascript:`/`data:`
  outside `<img>`.
- Numbers may be `NaN`/`Infinity` after partial-arg parsing; validate finiteness.
- Never pass model strings into `href`, `src`, `style`, or `dangerouslySetInnerHTML`
  unvalidated.

### 5.3 Fallback ladder

1. Full component (validated props).
2. Degraded component (table instead of chart, list instead of map).
3. Text summary derived from the props.
4. Collapsible raw JSON with a copy button.

Steps 3–4 exist so a schema change or a model regression degrades instead of blanking.

---

## 6. Resume protocol

### 6.1 Server side

```
POST /chat            → runId, starts generation, writes events to buffer[runId]
GET  /runs/:id/events → ?after=N, streams snapshot + events with seq > N
```

- Buffer: Redis Stream (`XADD`/`XRANGE`) or an in-memory ring buffer; TTL 10 min after
  terminal.
- Lock: `SET run:{id}:writer {connId} NX EX 300`. A second connection that fails the lock
  subscribes as a reader and does not call the provider.
- Finalize: on `message.end`, write the assistant message to the DB, mark the run terminal,
  keep the buffer for late reconnects, then expire.

### 6.2 Client side

```ts
const key = `run:${conversationId}`;
const saved = JSON.parse(sessionStorage.getItem(key) ?? "null");

// on mount, before starting anything new
if (saved?.runId) {
  const res = await fetch(`/runs/${saved.runId}/events?after=${saved.lastSeq}`);
  if (res.status === 410) dispatch({ type: "expired" });
  else for await (const e of parseSSE(res.body!)) dispatch(e);
}
```

Persist `{runId, lastSeq}` on every applied event (debounced 200 ms). Clear on terminal.

### 6.3 Snapshot event

```json
{"seq": 812, "type": "text.snapshot", "messageId": "m_1", "text": "<full text at 812>"}
```

Client treats a snapshot as a replace for that message block, still guarded by `seq >
lastSeq`. It is the cheapest way to rejoin a long answer.

### 6.4 Edge cases

| Case | Behaviour |
|---|---|
| Reconnect while tool is running | Replay `tool.start` + `tool.progress`; do not re-invoke the tool |
| Two tabs, second opens | Second attaches as reader; both render identically |
| User refreshes after terminal | Load from DB, no stream needed |
| Resume after TTL expiry | `410` → "response expired, regenerate" |
| Run finalized while offline | `GET` returns stored message + terminal event |

---

## 7. Error handling reference

### 7.1 Backoff

```
delay = min(cap, base * 2^attempt) * (0.5 + random() * 0.5)
base = 1000ms, cap = 30000ms, max attempts = 3 (transport resume is unlimited but silent)
```

Honour `Retry-After` when present. Never retry `4xx` other than `408`/`429`.

### 7.2 What to preserve

| Failure point | Preserve | Discard |
|---|---|---|
| Mid-text drop | Rendered text, cursor position | Nothing |
| Tool mid-flight | Tool row, partial args, elapsed | "Running" state → "interrupted" |
| Component props invalid | Raw props (collapsed) | Nothing |
| Provider 5xx before first token | User message, `runId` | Nothing |

### 7.3 Copy patterns

- Transport: "Connection lost after 340 words. [Reconnect]"
- Rate limit: "Rate limited. Retrying in 12s. [Cancel]"
- Provider: "The model service is having trouble. Retrying (2/3)…"
- Policy: "I can't help with that request. Try rephrasing or ask something else."
- Context: "This conversation is too long for the model. [Start a new thread]"
- Expired: "That response expired. [Regenerate]"

Every message names the cause, the retryability, and the state of their content.

---

## 8. Accessibility

- **Live regions**: `aria-live="polite"` on the streaming text container, but **do not**
  announce every token. Announce on sentence/paragraph boundaries or throttle to ~1/s, or
  screen readers queue minutes of speech.
- **`aria-busy`** on the message while streaming; clear on `message.end`.
- **Tool rows**: `role="status"` for running, `role="alert"` for failure (once).
- **Stop button**: reachable by keyboard, remains focusable during streaming, announces
  "Generation stopped".
- **Reduced motion**: caret blink and shimmer respect `prefers-reduced-motion`.
- **No focus stealing**: never move focus into the transcript as tokens arrive; only on user
  action (`Enter` to send keeps focus in the composer).

---

## 9. Observability

Emit per run:

| Metric | Why |
|---|---|
| `ttft_ms` | Perceived latency; p95 is the number users feel |
| `tokens_per_second` | Render budget and provider health |
| `delta_count` | 1 for a whole answer ⇒ buffering |
| `resume_count` / `resume_success` | Is resume actually working in the field? |
| `tool_duration_ms` by name | Where the silence comes from |
| `error_code` + `retryable` | Error taxonomy in production |
| `interrupt_rate` | Users hitting stop is a quality signal |
| `component_fallback_rate` | Model/schema drift in generative UI |

`scripts/check_stream_contract.py` lints recorded traces in CI or in a debug panel; run it on
a sample of production traces weekly to catch contract drift.

---

## 10. Test matrix

| Test | Method | Pass criterion |
|---|---|---|
| Parser splits frames | Feed bytes one char at a time | Same events as whole-buffer parse |
| Multi-byte chars | Emit CJK/emoji across chunk boundaries | No replacement characters |
| Dedupe | Apply each event twice | State identical |
| Replay | Replay full log | Equals live final state |
| Resume | Cut at `seq N`, resume `after=N` | No duplicate text |
| Cancel | Abort mid-stream | Text preserved, status `cancelled` |
| Tool timeout | Never send `tool.end` | UI shows interrupted, not infinite spinner |
| Buffer detection | Send one 5 KB delta | Warning raised |
| Broken props | Emit `{component:"chart", props:{}}` | Fallback renders, app survives |
| Unknown component | Emit `{component:"evil"}` | Neutral fallback, no `eval` |
| Two tabs | Two clients on one `runId` | One provider call, identical output |
| 60 s background | Background tab mid-stream | Text complete on return |
