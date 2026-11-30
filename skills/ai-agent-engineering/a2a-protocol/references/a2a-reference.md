# A2A Reference — Spec Details, SDK Usage, Migration

Extended reference for the `a2a-protocol` skill. The normative source is the
A2A specification at <https://a2a-protocol.org/latest/specification/> and the
proto/JSON schema in <https://github.com/a2aproject/A2A>. This document is a
builder's map of that material, with the SDK specifics that are easy to get
wrong and the v0.3 → v1.x breakages that cost the most time.

Verified against: A2A spec **v1.0**, `a2a-sdk` **1.3.1**, ProtoJSON wire format.

---

## 1. Scope and versioning

| Item | Value |
| --- | --- |
| Current spec | 1.0.0 |
| Prior spec | 0.3.0 (still supported by SDK compat mode) |
| Transports | JSON-RPC 2.0, gRPC, HTTP+JSON/REST |
| Discovery | Agent Card at `/.well-known/agent-card.json` |
| Media type | `application/a2a+json` |
| Version header | `A2A-Version: 1.0` |
| License / steward | Apache-2.0, Linux Foundation (Agentic AI Foundation) |

Version negotiation is `MAJOR.MINOR`; patch versions are not negotiated and
MUST NOT appear in requests. A v1 server that receives no `A2A-Version` header
MUST interpret the request as 0.3 — which is precisely why omitting the header
after an upgrade silently routes clients down the legacy path. A server that
does not support the requested version returns `-32009 VersionNotSupported`.

Servers may expose several interfaces with different versions, under the same
or different URLs; the card lists them all.

---

## 2. Operations and method mapping

| Operation | JSON-RPC method | gRPC | REST |
| --- | --- | --- | --- |
| Send message | `SendMessage` | `SendMessage` | `POST /message:send` |
| Stream message | `SendStreamingMessage` | `SendStreamingMessage` | `POST /message:stream` |
| Get task | `GetTask` | `GetTask` | `GET /tasks/{id}` |
| List tasks | `ListTasks` | `ListTasks` | `GET /tasks` |
| Cancel task | `CancelTask` | `CancelTask` | `POST /tasks/{id}:cancel` |
| Subscribe to task | `SubscribeToTask` | `SubscribeToTask` | `GET /tasks/{id}:subscribe` |
| Create push config | `CreateTaskPushNotificationConfig` | same | `POST /tasks/{taskId}/pushNotificationConfigs` |
| Get push config | `GetTaskPushNotificationConfig` | same | `GET /tasks/{taskId}/pushNotificationConfigs/{id}` |
| List push configs | `ListTaskPushNotificationConfigs` | same | `GET /tasks/{taskId}/pushNotificationConfigs` |
| Delete push config | `DeleteTaskPushNotificationConfig` | same | `DELETE /tasks/{taskId}/pushNotificationConfigs/{id}` |
| Extended card | `GetExtendedAgentCard` | same | `GET /extendedAgentCard` |

v0.3 aliases still accepted by compat layers: `message/send`, `message/stream`,
`tasks/get`, `tasks/cancel`, `tasks/resubscribe`,
`tasks/pushNotificationConfig/set|get|list|delete`.

JSON-RPC request envelope:

```json
{
  "jsonrpc": "2.0",
  "id": "req-17",
  "method": "SendMessage",
  "params": {
    "message": {
      "messageId": "m-1",
      "contextId": "ctx-1",
      "role": "ROLE_USER",
      "parts": [{ "text": "Reconcile this batch." }]
    },
    "configuration": {
      "acceptedOutputModes": ["application/json"],
      "historyLength": 10,
      "returnImmediately": false
    }
  }
}
```

Successful response wraps a `SendMessageResponse` oneof:

```json
{ "jsonrpc": "2.0", "id": "req-17", "result": { "task": { "id": "...", "status": { "state": "TASK_STATE_COMPLETED" } } } }
```

`returnImmediately: true` makes the server return at task creation instead of
waiting for a terminal or interrupted state. Default `false` means the call
blocks until the task settles — useful for short jobs, dangerous for long ones.

---

## 3. Data model

### 3.1 Task

| Field | Type | Notes |
| --- | --- | --- |
| `id` | string | Server-generated UUID; stable for the task's life |
| `contextId` | string | Groups tasks and messages in one conversation |
| `status` | `TaskStatus` | Required; carries state, message, timestamp |
| `artifacts` | `Artifact[]` | The deliverables |
| `history` | `Message[]` | Interaction transcript, bounded by `historyLength` |
| `metadata` | Struct | Caller/server annotations; not for control flow |

### 3.2 TaskStatus and TaskState

`TaskStatus = { state, message?, timestamp? }`. Timestamps are ISO 8601
(`2026-11-30T10:12:03Z`).

| Enum | Class | Terminal? |
| --- | --- | --- |
| `TASK_STATE_UNSPECIFIED` | invalid | — |
| `TASK_STATE_SUBMITTED` | active | no |
| `TASK_STATE_WORKING` | active | no |
| `TASK_STATE_INPUT_REQUIRED` | interrupted | no (resume) |
| `TASK_STATE_AUTH_REQUIRED` | interrupted | no (resume) |
| `TASK_STATE_COMPLETED` | terminal | yes |
| `TASK_STATE_FAILED` | terminal | yes |
| `TASK_STATE_CANCELED` | terminal | yes |
| `TASK_STATE_REJECTED` | terminal | yes |

### 3.3 Message, Part, Role

`Message = { messageId, contextId?, taskId?, role, parts[], metadata?, extensions?, referenceTaskIds? }`

`Role` is `ROLE_USER` (client → server) or `ROLE_AGENT` (server → client).

`Part` is a oneof of content plus descriptive fields:

| Content | Field | Notes |
| --- | --- | --- |
| Text | `text` | UTF-8 string |
| Inline bytes | `raw` | bytes; ProtoJSON serializes as base64 |
| File by reference | `url` | server/client fetches separately |
| Structured data | `data` | `google.protobuf.Value`; any JSON value |

Common fields: `mediaType`, `filename`, `metadata`.

Under ProtoJSON, integers inside a `data` part round-trip as floats
(`4326` → `4326.0`) because `Value` stores doubles. Narrow explicitly where you
model integers.

### 3.4 Artifact

`Artifact = { artifactId, name?, description?, parts[], metadata?, extensions? }`

Artifacts are the merge point for orchestration: **use a stable `name`** for a
given kind of output so consumers can select by name instead of by index or
arrival order. Reuse the same name when refining an artifact; the client owns
version history, not the protocol.

### 3.5 Stream events

`TaskStatusUpdateEvent = { taskId, contextId, status, metadata? }`

`TaskArtifactUpdateEvent = { taskId, contextId, artifact, append?, lastChunk?, metadata? }`

Use `append` + `lastChunk` for incremental or large outputs. One enormous event
is a proxy-timeout waiting to happen.

`StreamResponse` is a oneof of `task`, `message`, `statusUpdate`,
`artifactUpdate`. Exactly one is set per event.

### 3.6 ProtoJSON rules (the wire)

- Field names lowerCamelCase: `contextId`, `supportedInterfaces`,
  `defaultInputModes`, `securityRequirements`.
- Enums as strings: `TASK_STATE_WORKING`, `ROLE_USER`.
- Default/empty values omitted — do not require `streaming: false` to be present.
- 64-bit integers serialized as strings.
- Unknown fields should be ignored by tolerant readers; strict validators may
  reject them, so do not invent fields.

---

## 4. Agent Card in depth

### 4.1 Structure

| Field | Required | Notes |
| --- | --- | --- |
| `name`, `description`, `version` | yes | Human-facing identity + agent semver |
| `supportedInterfaces[]` | yes | Ordered; first is preferred |
| `capabilities` | yes | `streaming`, `pushNotifications`, `extendedAgentCard`, `extensions[]` |
| `defaultInputModes`, `defaultOutputModes` | yes | Media types |
| `skills[]` | yes | `id`, `name`, `description`, `tags`; optional modes/examples |
| `provider` | no | `organization`, `url` |
| `documentationUrl`, `iconUrl` | no | |
| `securitySchemes` | no | Map name → one scheme object |
| `securityRequirements` | no | Array of `{ schemes: { name: { list: [scopes] } } }` |
| `signatures` | no | JWS over the canonicalized card |

`AgentInterface = { url, protocolBinding, protocolVersion, tenant? }`.
`tenant` is an opaque routing key for multi-agent endpoints; clients MUST echo
it in every request's `tenant` field.

### 4.2 Security scheme objects

Exactly one member, keyed by the scheme kind:

```json
{ "apiKeySecurityScheme": { "location": "header", "name": "X-API-Key", "description": "..." } }
{ "httpAuthSecurityScheme": { "scheme": "Bearer", "bearerFormat": "JWT" } }
{ "oauth2SecurityScheme": { "flows": { "clientCredentials": { "tokenUrl": "...", "scopes": {...} } }, "oauth2MetadataUrl": "..." } }
{ "openIdConnectSecurityScheme": { "openIdConnectUrl": "https://idp/.well-known/openid-configuration" } }
{ "mtlsSecurityScheme": { "description": "..." } }
```

`securityRequirements` is an OR-of-ANDs structure: each array element is a
requirement set that satisfies the agent; within one element all listed schemes
are needed. A reference to an undeclared scheme is a hard configuration bug —
clients cannot construct credentials for a scheme they cannot see.

### 4.3 Discovery strategies

1. **Well-known URI** — `https://{host}/.well-known/agent-card.json`. Default for
   public agents.
2. **Curated registry** — a catalog queried by skill/tag/provider; the spec does
   not standardize the registry API.
3. **Direct configuration** — hardcoded URL or card in config; fine for private,
   tightly-coupled deployments, brittle everywhere else.

### 4.4 Serving and caching

- Serve `ETag`; honor `If-None-Match` with `304`.
- `Cache-Control` should match how often skills change; the SDK's
  `create_agent_card_routes(..., cache_control="public, max-age=300")` sets it.
- Serve the *public* card unauthenticated. If the card contains sensitive
  material, protect it — or better, move that material to the extended card.
- Card signing: JWS over a canonicalized representation, signatures carried in
  `signatures[]` with `protected` (base64url JWS header) and `signature`.
  Clients that verify must fail closed on an invalid signature, not fall back to
  unverified data.

---

## 5. Lifecycle semantics

### 5.1 Message vs task

| Agent style | Behaviour | Trade-off |
| --- | --- | --- |
| Message-only | Always replies with one `Message` | Simple; no progress, cancellation, or history |
| Task-only | Every reply is a `Task`, even trivial ones | Uniform; creates completed tasks for one-liners |
| Hybrid | Negotiates with messages, commits with a task | Best UX; more code |

Once a task exists, subsequent messages on it return task objects, and after a
terminal state no further messages may be sent to that task.

### 5.2 Identifiers

- `contextId` — the conversation/session key. Returned on first contact; clients
  replay it to continue.
- `taskId` — the unit of work. Present when a task exists.
- `referenceTaskIds` — on a `Message`, the tasks whose artifacts are being
  refined or reused.

Parallel follow-ups are legal: multiple tasks can live in one context
(book flight → book hotel and book activity in parallel).

### 5.3 Task immutability

A terminal task is a closed record. Refinements create a new task in the same
context, referencing the old task. This gives clean input→output mapping, makes
each artifact traceable to one unit of work, and removes the "restart or create
new?" ambiguity.

### 5.4 Interrupted states

`INPUT_REQUIRED` and `AUTH_REQUIRED` are resumable. The server publishes the
state with a message explaining what it needs, then returns control. The client
answers with a message carrying the same `taskId` + `contextId`.

Two auth models:

- **In-band**: the agent returns from `execute()` in `AUTH_REQUIRED`; the
  framework calls `execute()` again once the user responds.
- **Out-of-band**: the agent does not return; it waits for the auth provider to
  complete, then continues.

### 5.5 Idempotency and retries

`SendMessage` is not idempotent by default: a retry can create a second task. If
you need safe retries, key on a client-supplied `messageId` or a business key in
`metadata`, and have the server return the existing task instead of creating a
new one. Retry only transient failures — never `REJECTED` or `CANCELED`.

---

## 6. Update delivery

### 6.1 Streaming (SSE)

- `SendStreamingMessage` streams while work happens.
- `SubscribeToTask` attaches to an existing non-terminal task; the first event
  is the current `Task`, which closes the race between `GetTask` and subscribing.
- Subscribing to a terminal task returns `-32004 UnsupportedOperation`.
- The stream MUST terminate when the task reaches a terminal state.
- Each JSON-RPC SSE `data:` line is a **JSON-RPC response envelope** whose
  `result` is the `StreamResponse`. HTTP+JSON sends the bare payload. Clients
  that only parse bare payloads break against SDK servers.

### 6.2 Push notifications

`TaskPushNotificationConfig = { id?, taskId?, url, token?, authentication? }`.

Server obligations: authenticate the callback per `authentication`, include the
per-task `token`, time out in 10-30s, retry with exponential backoff, cap
consecutive failures, and validate the URL against SSRF (no private/loopback/
link-local targets; allowlist where possible).

Client obligations: verify credentials, dedupe on `taskId` + `status.timestamp`,
return 2xx immediately, process asynchronously, and treat out-of-order delivery
as normal.

### 6.3 Choosing

| Situation | Mechanism |
| --- | --- |
| Seconds, user watching | sync `SendMessage` |
| Minutes, user watching | SSE |
| Dropped stream mid-task | `SubscribeToTask` |
| Hours, nobody watching | push |
| No public callback possible | polling with backoff |

---

## 7. Errors

JSON-RPC standard codes plus A2A-specific server errors:

| Code | Name | Meaning |
| --- | --- | --- |
| -32700 | ParseError | Invalid JSON |
| -32600 | InvalidRequest | Not a valid JSON-RPC request |
| -32601 | MethodNotFound | Unknown method |
| -32602 | InvalidParams | Schema/field violation |
| -32603 | InternalError | Unhandled server failure |
| -32001 | TaskNotFound | Unknown or unauthorized task |
| -32002 | TaskNotCancelable | Not in a cancelable state |
| -32003 | PushNotificationNotSupported | Capability not advertised |
| -32004 | UnsupportedOperation | e.g. subscribe to terminal task |
| -32005 | ContentTypeNotSupported | Incompatible media types |
| -32006 | InvalidAgentResponse | Malformed agent output (e.g. update before Task) |
| -32007 | ExtendedAgentCardNotConfigured | No extended card |
| -32008 | ExtensionSupportRequired | Client cannot honor a required extension |
| -32009 | VersionNotSupported | Requested A2A-Version unsupported |

Transport-level HTTP statuses (401/403/429/5xx) still apply; a JSON-RPC-level
error can arrive with HTTP 200, so clients must inspect the body.

---

## 8. Extensions

Declared in `capabilities.extensions[]` as `{ uri, description, required, params? }`.
`required: true` means the client MUST implement it or fail with `-32008`.
The `A2A-Extensions` HTTP header carries the extension URIs a client understands
for that request. Extensions are how you add domain semantics (audit trails,
custom auth, domain metadata) without forking the protocol.

---

## 9. Python SDK (1.x) usage

Pin `a2a-sdk>=1.2,<2`.

```bash
pip install "a2a-sdk[http-server]>=1.2,<2" uvicorn
# extras: [fastapi] [grpc] [telemetry] [encryption] [sqlite|postgresql|mysql]
```

### 9.1 Layout in 1.x

| Need | Import |
| --- | --- |
| Executor interface | `a2a.server.agent_execution.AgentExecutor`, `RequestContext` |
| Event bus | `a2a.server.events.EventQueue` |
| Task persistence | `a2a.server.tasks.InMemoryTaskStore` / `DatabaseTaskStore` |
| Request handler | `a2a.server.request_handlers.DefaultRequestHandler` |
| Routes | `a2a.server.routes.create_agent_card_routes`, `create_jsonrpc_routes`, `create_rest_routes` |
| Types | `a2a.types` (protobuf classes, `TaskState`, `Role`, `Part`, …) |
| Constructors/readers | `a2a.helpers` (`new_text_message`, `new_task_from_user_message`, `new_text_status_update_event`, `new_text_artifact_update_event`, `new_text_artifact`, `get_message_text`, `get_artifact_text`, `get_stream_response_text`) |
| Client | `a2a.client.create_client`, `ClientConfig` |

### 9.2 Server

```python
from starlette.applications import Starlette
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.helpers import (new_task_from_user_message, new_text_status_update_event,
                         new_text_artifact_update_event, get_message_text)
from a2a.types import TaskState

class Executor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)                 # Task first
        await event_queue.enqueue_event(new_text_status_update_event(
            task_id=task.id, context_id=task.context_id,
            state=TaskState.TASK_STATE_WORKING, text="working"))
        await event_queue.enqueue_event(new_text_artifact_update_event(
            task_id=task.id, context_id=task.context_id, name="result",
            text=do_work(get_message_text(context.message))))
        await event_queue.enqueue_event(new_text_status_update_event(
            task_id=task.id, context_id=task.context_id,
            state=TaskState.TASK_STATE_COMPLETED))

    async def cancel(self, context, event_queue) -> None:
        ...
```

`DefaultRequestHandler(agent_executor=..., task_store=..., agent_card=card)` —
`agent_card` is required in 1.x. `TaskUpdater` still exists
(`submit`, `start_work`, `add_artifact`, `complete`, `failed`, `requires_input`,
`cancel`) as a convenience over raw events, but the initial `Task` still has to
be enqueued first.

### 9.3 Client

```python
from a2a.client import create_client
from a2a.types import Message, Part, Role, SendMessageRequest

client = await create_client("https://agents.example.com")
async for chunk in client.send_message(SendMessageRequest(
    message=Message(message_id="m1", role=Role.ROLE_USER, parts=[Part(text="hi")])
)):
    if chunk.HasField("artifact_update"):
        print(chunk.artifact_update.artifact.name)
    elif chunk.HasField("status_update"):
        print(chunk.status_update.status.state)
await client.close()
```

`send_message` returns `AsyncIterator[StreamResponse]`; check with `HasField`,
not `isinstance` — the objects are protobuf. `ClientConfig(streaming=True,
polling=False, push_notification_config=cfg)` controls behaviour;
`push_notification_config` is a single config, not a list.

### 9.4 Durable store

```python
from a2a.server.tasks import DatabaseTaskStore

task_store = DatabaseTaskStore(engine)   # SQLite/Postgres/MySQL extras
```

Swap `InMemoryTaskStore` before running multiple replicas, or `GetTask` will
404 depending on which pod served the original request.

---

## 10. Migration: v0.3 → v1.x

| Area | v0.3 | v1.x |
| --- | --- | --- |
| Types | Pydantic models | Protobuf (ProtoJSON serialization) |
| Enums | `TaskState.completed` | `TaskState.TASK_STATE_COMPLETED` |
| Roles | `Role.user` | `Role.ROLE_USER` |
| Part | `Part(TextPart(text=...))` | `Part(text=...)` |
| File bytes | `Part(FilePart(file=FileWithBytes(bytes=b64, ...)))` | `Part(raw=bytes, media_type=..., filename=...)` |
| File URI | `Part(FilePart(file=FileWithUri(uri=...)))` | `Part(url=..., media_type=..., filename=...)` |
| Data | `Part(DataPart(data=dict))` | `Part(data=ParseDict(dict, Value()))` |
| Card endpoint | top-level `url` | `supportedInterfaces[]` with `AgentInterface` |
| Extended card flag | `AgentCard.supportsAuthenticatedExtendedCard` | `AgentCapabilities.extended_agent_card` |
| Modes | `AgentCapabilities.inputModes` | `AgentCard.defaultInputModes` (+ per-skill overrides) |
| Examples | `AgentCard.examples` | `AgentSkill.examples` |
| Server app | `A2AStarletteApplication(...)` | `create_agent_card_routes` + `create_jsonrpc_routes` into `Starlette`/`FastAPI` |
| Handler | no `agent_card` arg | `agent_card` required |
| Client | `ClientFactory().create_client(url)` | `await create_client(url)` |
| Client events | `(event, message)` tuples | `StreamResponse` with oneof payload |
| Push config | `ClientConfig(push_notification_configs=[...])` | `ClientConfig(push_notification_config=...)` |
| Helpers | scattered `a2a.utils.*` | `a2a.helpers` |
| Discriminator | `kind` field on objects | removed |

### 10.1 Compat mode for mixed fleets

1. Add a 0.3 interface to the card:
   `AgentInterface(protocol_binding="JSONRPC", protocol_version="0.3", url=...)`.
2. Enable compat on the route factory:
   `create_jsonrpc_routes(handler, rpc_url="/", enable_v0_3_compat=True)` and
   `create_rest_routes(handler, enable_v0_3_compat=True)`.

Compat is a bridge, not a destination: codes added in 1.0 (e.g. `-32009`) are not
representable to 0.3 clients, and behaviour can differ subtly.

### 10.2 New runtime enforcement to fix during migration

The 1.x server raises `InvalidAgentResponseError` (`-32006`) for:

- `TaskStatusUpdateEvent` before the initial `Task`
- `Message` after a `Task`
- more than one `Message`
- task events after a `Message`

Executors that "worked" under 0.3 by emitting a chatty status message and then
task updates now fail loudly. Fix by choosing one pattern per request.

---

## 11. Conformance and testing

| Tool | Purpose |
| --- | --- |
| `scripts/validate_agent_card.py` | Static card validation: required fields, interfaces, skills, security schemes, secret/PII smells |
| `scripts/a2a_roundtrip_test.py` | Live wire test: card, `SendMessage`, artifacts, terminal state, SSE, error codes |
| `a2a-inspector` | Interactive browser-based agent inspector from the A2A project |
| `a2a-samples` | Reference agents/clients across languages for differential testing |

What "passing" means for an integration:

1. Card validates and is fetched from the well-known path.
2. `SendMessage` returns either a valid `Message` or a `Task`.
3. Task reaches a terminal state and carries the expected artifact text.
4. `GetTask` returns the same task after the fact (durable).
5. SSE starts with `Task` and ends with a terminal status.
6. Unknown methods return `-32601`; unknown tasks return `-32001`.
7. Auth failures are 401/403, not 200-with-error, unless you deliberately return
   JSON-RPC errors at HTTP 200.

---

## 12. Fan-out patterns in practice

| Pattern | Description | Use when |
| --- | --- | --- |
| Router | One planner picks one specialist | Intent classification, cost control |
| Fan-out/gather | N specialists in parallel, merge | Independent sub-questions |
| Pipeline | Sequential refinement | Draft → review → publish |
| Hierarchical | Orchestrator + sub-orchestrators | Vendor and domain boundaries |
| Debate/judge | Multiple answers, one judge | High-stakes correctness |

Operational rules that matter more than the topology:

- Per-agent timeout, always. One global timeout converts a slow vendor into a
  total outage.
- Partial results over all-or-nothing. Report which specialist failed.
- Semaphore-bound concurrency. Built-in gather will happily open 500 sockets.
- One `contextId` across the fan-out; per-agent `taskId`.
- Merge on artifact names; validate shape before merging.
- Budget before dispatch: N agents × tokens × retries is the true cost.
- Never pass one vendor's untrusted text into another's tools unvalidated.

---

## 13. Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `no compatible transports found` | Card missing `supportedInterfaces` or binding mismatch | Add `supportedInterfaces` with `protocolBinding` + `protocolVersion` |
| `-32006` "enqueue Task before …" | Status update emitted before initial `Task` | Enqueue `Task` first |
| `-32001` intermittently | In-memory store behind load balancer | Durable task store / sticky routing |
| Streaming hangs | Proxy buffering / no heartbeats / stream never terminal | Disable buffering, emit heartbeats, always end in terminal state |
| Client sees every SSE event as `{"result": …}` | Parsing bare payloads on JSON-RPC binding | Unwrap `result` |
| `-32009` | `A2A-Version` mismatch | Send `A2A-Version: 1.0`; align interfaces |
| `-32004` on subscribe | Task already terminal | Use `GetTask`, don't resubscribe |
| `-32003` on push config | `pushNotifications` not advertised | Enable capability or stop configuring push |
| Card fetch 404 | Wrong path | `/.well-known/agent-card.json` |
| Webhook retries duplicate work | Receiver processes inline past timeout | Ack fast, process async, dedupe |

---

## 14. Glossary

- **Agent Card** — JSON self-description served for discovery.
- **Artifact** — output produced by a task; the deliverable.
- **Context** — `contextId`; a conversation/session spanning tasks.
- **Extended card** — authenticated, richer card for sensitive detail.
- **Interrupted state** — `INPUT_REQUIRED` / `AUTH_REQUIRED`; resumable.
- **Part** — content unit inside a message or artifact (text, bytes, url, data).
- **Push notification** — server→client webhook for task updates.
- **Skill** — declared capability with id, description, tags, modes.
- **SSE** — server-sent events used by streaming methods.
- **Task** — stateful unit of work with a lifecycle and artifacts.
- **Terminal state** — completed/failed/canceled/rejected; immutable.
- **Tenant** — opaque routing key for multi-agent endpoints.

---

## 15. Source links

- Spec: <https://a2a-protocol.org/latest/specification/>
- Spec repo + proto: <https://github.com/a2aproject/A2A>
- Python SDK: <https://github.com/a2aproject/a2a-python>
- Migration guide: `a2a-python/docs/migrations/v1_0/README.md`
- Samples: <https://github.com/a2aproject/a2a-samples>
- Inspector: <https://github.com/a2aproject/a2a-inspector>
- A2A vs MCP: <https://a2a-protocol.org/latest/topics/a2a-and-mcp/>
- Life of a task: <https://a2a-protocol.org/latest/topics/life-of-a-task/>
