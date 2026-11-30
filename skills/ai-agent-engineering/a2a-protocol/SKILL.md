---
name: a2a-protocol
description: "Use when you need to implement A2A (Agent-to-Agent) protocol communication — agent card authoring, task lifecycle management, SSE streaming, webhook push, multi-agent fan-out, and protocol boundary decisions."
version: 1.0.0
author: Skill Foundry
license: MIT
category: ai-agent-engineering
compatibility: >-
  Cross-platform: Claude Code, OpenAI Codex, GitHub Copilot, Cursor, Windsurf,
  Gemini CLI, OpenClaw, Hermes Agent, and any SKILL.md-compatible agent.
  Code samples target Python 3.10+ with a2a-sdk>=1.2,<2.
tags:
  - a2a
  - agent-to-agent
  - inter-agent
  - protocol
  - task-lifecycle
  - agent-card
  - sse
  - webhook
platforms:
  - claude-code
  - codex
  - copilot
  - cursor
  - gemini-cli
  - openclaw
  - hermes
permissions:
  files.read: true
  files.write: false
  network: true
  shell.execute: true
  dangerous: false
metadata:
  tags:
    - a2a
    - inter-agent
    - agent-card
    - task-lifecycle
    - sse
    - webhook
    - fan-out
  related_skills:
    - ai-agent-architecture
    - agentic-eval
    - mcp-server-building
  canonical_location: skills/ai-agent-engineering/a2a-protocol
---

# A2A Protocol (Agent-to-Agent)

## Overview

A2A is the open protocol for one **opaque agent** to delegate work to another
**opaque agent** over the network. The remote side is not a tool you call — it is
a peer that owns its own model, memory, tools, and policy. A2A standardizes only
the contract at the boundary: how you find it, how you authenticate, how you send
it work, how it reports progress, and how it hands back results.

Three properties distinguish A2A from a REST API you invented on a Friday:

1. **Discovery is a document, not tribal knowledge.** Every server publishes an
   Agent Card at a well-known path describing its transports, skills, and
   security schemes. A client can decide whether to talk to it without human help.
2. **Work is a state machine, not a request/response pair.** Long jobs become
   `Task` objects with a lifecycle you can observe, resume, and cancel. Short
   jobs can stay stateless `Message` replies.
3. **Progress has three delivery channels.** Synchronous response, SSE stream,
   and webhook push. Choosing the wrong one is the most common architectural
   mistake in A2A deployments.

The current spec is **v1.0** (JSON-RPC 2.0, gRPC, and HTTP+JSON/REST bindings),
published at <https://a2a-protocol.org/latest/specification/>. Reference
implementations live in <https://github.com/a2aproject/A2A> (spec, proto, JSON
schema) and the SDKs, notably <https://github.com/a2aproject/a2a-python>.
The protocol is a Linux Foundation / Agentic AI Foundation project, Apache-2.0.

This skill is builder-facing: card schema you can ship, server and client
skeletons that actually run, lifecycle rules the SDK enforces at runtime,
fan-out patterns, and the boundary call against MCP.

### Routing — decide before you type

| You are actually doing | Use |
| --- | --- |
| Calling a function/tool inside your own process | Neither — plain tool call |
| Exposing your capabilities to a model runtime as tools | MCP (`mcp-server-building`) |
| Delegating a whole job to another team's agent, over a network, across vendors | **A2A, this skill** |
| Two agents in one codebase sharing memory and objects | In-process orchestration, not A2A |
| Designing the internal agent loop or planner | `ai-agent-architecture` |
| Grading whether the delegation helped | `agentic-eval` |

The test is organizational as much as technical: **if the other side could be
replaced by a different vendor tomorrow, it is A2A. If it is a capability you
own and ship with your agent, it is MCP.**

### Minimum viable implementation

1. Serve an Agent Card at `/.well-known/agent-card.json` (HTTPS in production).
2. Implement `SendMessage` over JSON-RPC, returning either a `Message` (stateless)
   or a `Task` (stateful).
3. If you return tasks, implement `GetTask` and `CancelTask`, and honour
   `INPUT_REQUIRED` as a real interruption, not an error.
4. Advertise only the capabilities you implement: `streaming`,
   `pushNotifications`, `extendedAgentCard`.
5. Authenticate every operation, scope every read to the caller, and never put
   secrets in the card.

Everything else — streaming, push, multi-transport, extensions — is additive.

---

## 1. Agent Card

The Agent Card is the discovery artifact and the negotiation surface. It is
public JSON, cached aggressively, and read before any other call.

**Location.** `https://{host}/.well-known/agent-card.json` (RFC 8615). The v0.3
path `/.well-known/agent.json` is legacy; serve a redirect if you must support
old clients. Registries and direct configuration are also valid discovery
mechanisms — the well-known path is the default, not the only one.

**Wire format.** ProtoJSON: lowerCamelCase field names, enums as
`SCREAMING_SNAKE_CASE` strings, 64-bit ints as strings, omitted defaults. If you
hand-write JSON, match this exactly or strict clients will reject you.

### 1.1 Annotated card

```json
{
  "name": "Invoice Reconciler",
  "description": "Matches supplier invoices to purchase orders and flags exceptions.",
  "version": "2.3.0",
  "provider": {
    "organization": "Acme Finance Platform",
    "url": "https://acme.example.com"
  },
  "documentationUrl": "https://acme.example.com/docs/invoice-agent",
  "iconUrl": "https://acme.example.com/icon.png",

  "supportedInterfaces": [
    {
      "url": "https://agents.acme.example.com/a2a/v1/jsonrpc/",
      "protocolBinding": "JSONRPC",
      "protocolVersion": "1.0"
    },
    {
      "url": "https://agents.acme.example.com/a2a/v1/rest/",
      "protocolBinding": "HTTP+JSON",
      "protocolVersion": "1.0"
    }
  ],

  "capabilities": {
    "streaming": true,
    "pushNotifications": true,
    "extendedAgentCard": true,
    "extensions": [
      {
        "uri": "https://acme.example.com/ext/audit-trail/v1",
        "description": "Adds a signed audit trail to every artifact.",
        "required": false
      }
    ]
  },

  "securitySchemes": {
    "oauth": {
      "oauth2SecurityScheme": {
        "description": "Client-credentials token issued by Acme IDP.",
        "flows": {
          "clientCredentials": {
            "tokenUrl": "https://idp.acme.example.com/oauth2/token",
            "scopes": {
              "invoices:write": "Submit reconciliation jobs",
              "invoices:read": "Read task state and artifacts"
            }
          }
        },
        "oauth2MetadataUrl": "https://idp.acme.example.com/.well-known/oauth-authorization-server"
      }
    }
  },
  "securityRequirements": [
    { "schemes": { "oauth": { "list": ["invoices:write"] } } }
  ],

  "defaultInputModes": ["text/plain", "application/json", "application/pdf"],
  "defaultOutputModes": ["application/json", "text/markdown"],

  "skills": [
    {
      "id": "reconcile-batch",
      "name": "Reconcile invoice batch",
      "description": "Reconciles a batch of invoices against open POs. Returns matched pairs and an exceptions list. Use when the caller has 1-500 invoices; use per-invoice flow for single documents.",
      "tags": ["finance", "reconciliation", "batch"],
      "examples": [
        "Reconcile these 40 invoices against PO-2026-* and list unmatched amounts.",
        "Which invoices in this batch are missing a purchase order?"
      ],
      "inputModes": ["application/pdf", "application/json"],
      "outputModes": ["application/json"]
    }
  ],

  "signatures": []
}
```

### 1.2 Field rules that bite

- **`supportedInterfaces` is ordered; first wins.** Clients that do not express a
  preference take the first entry. Put your best transport first, and include
  `protocolVersion` on every entry — it is required and is how a client knows
  whether it can speak to you.
- **`protocolBinding` is an open string**, but the core values are `JSONRPC`,
  `GRPC`, and `HTTP+JSON`. A URI identifies custom bindings.
- **`tenant`** on an interface routes multiple agents behind one endpoint; when
  set, clients MUST echo it in the `tenant` field of every request.
- **Modes are media types**, not adjectives. `text/plain`,
  `application/json`, `image/png`, `application/pdf`. Skill-level modes override
  card-level defaults.
- **Skills are contracts, not marketing.** `id` is stable across releases;
  changing it breaks callers and routing rules. `description` should say *when to
  use* and *when not to*, because an LLM planner reads it.
- **`capabilities` must be truthful.** Advertising `streaming: true` and then
  returning 500 on `SendStreamingMessage` is worse than not advertising it,
  because clients switch behaviour on this flag.
- **No secrets, no internal hostnames, no customer data.** The card is public and
  cacheable. Sensitive detail belongs in the authenticated extended card
  (`GetExtendedAgentCard`), which is a separate, authorized fetch.
- **Cache consciously.** Serve an `ETag`; set `Cache-Control` to match how often
  skills change. Clients revalidate with `If-None-Match` and pay one 304.

Validate any card before shipping:

```bash
python scripts/validate_agent_card.py path/to/agent-card.json --strict
```

---

## 2. Server skeleton (Python, a2a-sdk >= 1.2)

Pin `a2a-sdk>=1.2,<2`. The 1.x line is proto-first and enforces streaming rules
that 0.3 silently tolerated. Install the HTTP extra:

```bash
pip install "a2a-sdk[http-server]>=1.2,<2" uvicorn
```

### 2.1 Executor: the only part you write

```python
# executor.py
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.helpers import (
    get_message_text,
    new_task_from_user_message,
    new_text_artifact_update_event,
    new_text_status_update_event,
)
from a2a.types import TaskState


class ReconcileExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        # 1. Task MUST be the first event on a task-mode stream.
        task = context.current_task or new_task_from_user_message(context.message)
        await event_queue.enqueue_event(task)

        text = get_message_text(context.message)
        await event_queue.enqueue_event(
            new_text_status_update_event(
                task_id=task.id,
                context_id=task.context_id,
                state=TaskState.TASK_STATE_WORKING,
                text="Parsing invoices",
            )
        )

        try:
            result = await run_reconciliation(text)      # your real work
        except Exception as exc:                         # noqa: BLE001
            await event_queue.enqueue_event(
                new_text_status_update_event(
                    task_id=task.id,
                    context_id=task.context_id,
                    state=TaskState.TASK_STATE_FAILED,
                    text=f"Reconciliation failed: {exc}",
                )
            )
            return

        # 2. Artifacts carry the deliverable. Name them stably.
        await event_queue.enqueue_event(
            new_text_artifact_update_event(
                task_id=task.id,
                context_id=task.context_id,
                name="reconciliation-report",
                text=result.summary_markdown,
            )
        )
        # 3. One terminal status, last.
        await event_queue.enqueue_event(
            new_text_status_update_event(
                task_id=task.id,
                context_id=task.context_id,
                state=TaskState.TASK_STATE_COMPLETED,
                text="Done",
            )
        )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        await cancel_downstream_work(context.task_id)
```

Rules the 1.x server enforces at runtime, not just in docs:

- Task mode: enqueue the `Task` first, then zero or more status/artifact events.
- Message mode: enqueue exactly one `Message`, nothing else.
- Never mix the two in one stream; never emit two `Message`s.
- Reaching a terminal state ends the stream. Further messages on that `taskId`
  are invalid — a refinement starts a new task in the same `contextId`.

### 2.2 Wiring the app

```python
# server.py
import uvicorn
from starlette.applications import Starlette

from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import create_agent_card_routes, create_jsonrpc_routes
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    AgentCapabilities, AgentCard, AgentInterface, AgentSkill,
)

from executor import ReconcileExecutor

BASE = "https://agents.acme.example.com"

card = AgentCard(
    name="Invoice Reconciler",
    description="Matches supplier invoices to purchase orders.",
    version="2.3.0",
    supported_interfaces=[
        AgentInterface(
            url=f"{BASE}/a2a/v1/jsonrpc/",
            protocol_binding="JSONRPC",
            protocol_version="1.0",
        )
    ],
    capabilities=AgentCapabilities(streaming=True, push_notifications=True),
    default_input_modes=["text/plain", "application/json"],
    default_output_modes=["application/json", "text/markdown"],
    skills=[
        AgentSkill(
            id="reconcile-batch",
            name="Reconcile invoice batch",
            description="Reconciles invoices against open POs and reports exceptions.",
            tags=["finance", "reconciliation"],
            examples=["Reconcile these invoices against PO-2026-*."],
        )
    ],
)

handler = DefaultRequestHandler(
    agent_executor=ReconcileExecutor(),
    task_store=InMemoryTaskStore(),     # swap for a durable store in production
    agent_card=card,                    # required in 1.x
)

app = Starlette(routes=[
    *create_agent_card_routes(card, cache_control="public, max-age=300"),
    *create_jsonrpc_routes(handler, rpc_url="/a2a/v1/jsonrpc/"),
])

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
```

`InMemoryTaskStore` loses tasks on restart and on scale-out. Use a database store
(`DatabaseTaskStore`, SQLite/Postgres/MySQL extras) plus a shared queue manager
before you run more than one replica; otherwise `GetTask` will 404 on the pod
that did not run the job — the classic A2A production bug.

---

## 3. Client skeleton

```python
# client.py
import asyncio
from a2a.client import create_client
from a2a.helpers import get_artifact_text, get_stream_response_text
from a2a.types import (
    Message, Part, Role, SendMessageConfiguration, SendMessageRequest,
)


async def main() -> None:
    client = await create_client("https://agents.acme.example.com")  # resolves the card
    request = SendMessageRequest(
        message=Message(
            message_id="msg-001",
            role=Role.ROLE_USER,
            parts=[Part(text="Reconcile the attached invoices.")],
        ),
        configuration=SendMessageConfiguration(
            accepted_output_modes=["application/json"],
        ),
    )

    async for chunk in client.send_message(request):
        if chunk.HasField("task"):
            print("task", chunk.task.id, chunk.task.status.state)
        elif chunk.HasField("status_update"):
            print("status", chunk.status_update.status.state)
        elif chunk.HasField("artifact_update"):
            print("artifact", get_artifact_text(chunk.artifact_update.artifact))
        elif chunk.HasField("message"):
            print("message", get_stream_response_text(chunk))

    await client.close()


asyncio.run(main())
```

Client obligations that are easy to skip:

- **Send `A2A-Version: 1.0`** on every HTTP request. Empty means 0.3 to a v1
  server; omitting it after a server upgrade is how clients silently regress.
- **Authenticate from the card**, not from a hardcoded header you copied from a
  README. Read `securitySchemes` + `securityRequirements` and obtain a token
  out of band.
- **Handle `INPUT_REQUIRED`** by asking the user and sending a follow-up message
  with the same `taskId` and `contextId`. It is an interruption, not a failure.
- **Treat `-32001 TaskNotFound` as possible on any `GetTask`** behind a load
  balancer with non-durable state.
- **Bound the wait.** Long tasks need a deadline and a fallback to push
  notification; an unbounded `await` on a stranger's agent is an outage waiting
  to happen.

---

## 4. Task lifecycle

```text
                 ┌─────────────────────────────┐
                 │  (no task: direct Message)  │  stateless reply, done
                 └─────────────────────────────┘

  SendMessage
      │
      ▼
  SUBMITTED ──► WORKING ──► COMPLETED   (terminal)
      │            │
      │            ├──► FAILED          (terminal)
      │            ├──► CANCELED        (terminal, via CancelTask)
      │            ├──► REJECTED        (terminal, agent declines)
      │            ├──► INPUT_REQUIRED  (interrupted — resume with a message)
      │            └──► AUTH_REQUIRED   (interrupted — out-of-band auth)
      │
      └──► REJECTED (declined at creation)
```

| State | Class | Meaning | Client action |
| --- | --- | --- | --- |
| `TASK_STATE_SUBMITTED` | active | Accepted, not started | Wait or stream |
| `TASK_STATE_WORKING` | active | Processing | Wait or stream |
| `TASK_STATE_INPUT_REQUIRED` | interrupted | Needs caller input | Send message with same `taskId` |
| `TASK_STATE_AUTH_REQUIRED` | interrupted | Needs credentials | Complete auth, then continue |
| `TASK_STATE_COMPLETED` | terminal | Success | Read artifacts |
| `TASK_STATE_FAILED` | terminal | Error | Read status message; new task to retry |
| `TASK_STATE_CANCELED` | terminal | Canceled | Do not resume |
| `TASK_STATE_REJECTED` | terminal | Declined | Do not retry blindly |

Non-negotiables:

1. **Terminal is immutable.** A completed task never restarts. Refinements go in
   a new task under the same `contextId`, referencing the old one via
   `referenceTaskIds`.
2. **`contextId` groups, `taskId` identifies.** First message returns both.
   Follow-ups carry `contextId` always, `taskId` when continuing that specific
   task. Parallel follow-ups create parallel tasks in one context.
3. **Status events carry a human-readable `message`.** A bare state change is
   legal but useless in an incident; say what is happening.
4. **Artifacts are the output; history is the transcript.** Do not make callers
   parse history to find the answer.
5. **`INPUT_REQUIRED` must be answerable.** If you ask, the question goes in the
   status message; if the answer is not in the next user message, ask again
   rather than guessing.

Minimal `GetTask` response on the wire (ProtoJSON, camelCase):

```json
{
  "jsonrpc": "2.0",
  "id": "7",
  "result": {
    "id": "task-9f1c",
    "contextId": "ctx-44b0",
    "status": {
      "state": "TASK_STATE_INPUT_REQUIRED",
      "message": {
        "messageId": "m-2",
        "role": "ROLE_AGENT",
        "parts": [{ "text": "Which fiscal year should I reconcile against?" }]
      },
      "timestamp": "2026-11-30T10:12:03Z"
    },
    "artifacts": [],
    "history": []
  }
}
```

---

## 5. Streaming vs push vs poll

| Mechanism | Trigger | Transport | Use when | Cost |
| --- | --- | --- | --- | --- |
| Sync `SendMessage` | client waits | one HTTP response | task finishes in seconds | blocks a connection |
| SSE `SendStreamingMessage` | client connected | `text/event-stream` | interactive UX, progress bars, minutes-long jobs the user is watching | connection held; proxy timeouts |
| `SubscribeToTask` | client reconnects | SSE | resume watching after a dropped stream | same as SSE |
| Push notification | server → client webhook | HTTP POST | jobs outlive the request; mobile/offline; hours-long work | needs public endpoint, auth, retries, SSRF defense |
| `GetTask` polling | client timer | HTTP GET | last-resort fallback, dashboards | latency + QPS waste |

**Decision rule:** *who is waiting?* A human watching a screen → SSE. Nothing
human is waiting (batch, overnight, background worker) → push. Neither is
available (no public callback URL, e.g. a laptop) → poll with backoff, and say so
in your design doc.

### 5.1 SSE rules

- Each event is a `StreamResponse` envelope with exactly one payload:
  `task`, `message`, `status_update`, or `artifact_update`.
- First event on a stream is the `Task` (or the single `Message`).
- Set `Content-Type: text/event-stream`, disable proxy buffering, and send
  heartbeats if intermediate proxies idle-timeout under 60s.
- `TaskArtifactUpdateEvent` supports `append` and `lastChunk`; use them for large
  or incremental output rather than one enormous final payload.
- On disconnect, do not assume the task died. Reconnect with `SubscribeToTask`;
  an already-terminal task returns `-32004 UnsupportedOperation`.

```text
# Over the JSON-RPC binding each `data:` line is a JSON-RPC response whose
# `result` is the StreamResponse (HTTP+JSON sends the bare payload).
data: {"jsonrpc":"2.0","id":"9","result":{"task":{"id":"t-1","contextId":"c-1","status":{"state":"TASK_STATE_SUBMITTED"}}}}

data: {"jsonrpc":"2.0","id":"9","result":{"statusUpdate":{"taskId":"t-1","contextId":"c-1","status":{"state":"TASK_STATE_WORKING","message":{"messageId":"m1","role":"ROLE_AGENT","parts":[{"text":"Parsing 40 invoices"}]}}}}}

data: {"jsonrpc":"2.0","id":"9","result":{"artifactUpdate":{"taskId":"t-1","contextId":"c-1","artifact":{"artifactId":"a1","name":"report","parts":[{"text":"38 matched, 2 exceptions"}]},"lastChunk":true}}}

data: {"jsonrpc":"2.0","id":"9","result":{"statusUpdate":{"taskId":"t-1","contextId":"c-1","status":{"state":"TASK_STATE_COMPLETED"}}}}
```

### 5.2 Webhook push

Push is configured per task, either inline on the send request or via
`CreateTaskPushNotificationConfig`:

```json
{
  "jsonrpc": "2.0",
  "id": "11",
  "method": "CreateTaskPushNotificationConfig",
  "params": {
    "taskId": "t-1",
    "url": "https://client.example.com/hooks/a2a",
    "token": "opaque-correlation-token",
    "authentication": {
      "schemes": ["Bearer"],
      "credentials": "eyJhbGciOi..."
    }
  }
}
```

Server-side duties: sign or authenticate the callback, retry with exponential
backoff (10-30s timeouts), cap consecutive failures, and **validate the webhook
URL** — reject private ranges, localhost, and link-local addresses unless an
allowlist explicitly permits them (SSRF).

Client-side duties: verify the credential on every callback, dedupe on
`taskId` + `status.timestamp`, respond 2xx fast, and do the work asynchronously.
A webhook endpoint that does the actual processing inline will time out and get
retried, duplicating the job.

---

## 6. Multi-agent fan-out

Fan-out is where A2A earns its keep: one planner delegates to N specialists that
may be owned by different teams or vendors.

### 6.1 Topologies

| Pattern | Shape | When | Failure mode |
| --- | --- | --- | --- |
| Router | plan → pick 1 of N | intent classification | misroute, no fallback |
| Fan-out / gather | plan → N in parallel → merge | independent subtasks | slowest specialist sets latency |
| Pipeline | A → B → C | staged refinement | one stage blocks all |
| Hierarchical | orchestrator → sub-orchestrators | large domains, vendor boundaries | context/traceability loss |
| Debate / verify | 2+ agents, then judge | high-stakes answers | cost, false consensus |

### 6.2 Fan-out skeleton

```python
import asyncio
from dataclasses import dataclass

from a2a.client import create_client
from a2a.helpers import get_artifact_text
from a2a.types import Message, Part, Role, SendMessageRequest


@dataclass
class Delegation:
    agent_url: str
    instruction: str


async def call_one(d: Delegation, context_id: str, timeout: float = 90.0) -> dict:
    client = await create_client(d.agent_url)
    try:
        req = SendMessageRequest(
            message=Message(
                message_id=f"m-{abs(hash(d.agent_url))}",
                context_id=context_id,          # shared trace across the fan-out
                role=Role.ROLE_USER,
                parts=[Part(text=d.instruction)],
            )
        )
        texts, task_id, state = [], None, None
        async with asyncio.timeout(timeout):
            async for chunk in client.send_message(req):
                if chunk.HasField("task"):
                    task_id = chunk.task.id
                elif chunk.HasField("artifact_update"):
                    texts.append(get_artifact_text(chunk.artifact_update.artifact))
                elif chunk.HasField("status_update"):
                    state = chunk.status_update.status.state
        return {"agent": d.agent_url, "task_id": task_id,
                "state": state, "text": "\n".join(texts)}
    except Exception as exc:                    # noqa: BLE001
        return {"agent": d.agent_url, "error": str(exc)}
    finally:
        await client.close()


async def fan_out(delegations: list[Delegation], context_id: str) -> list[dict]:
    results = await asyncio.gather(*(call_one(d, context_id) for d in delegations))
    return results
```

Fan-out rules:

1. **Per-agent timeout, not one global timeout.** One hung vendor must not take
   the whole gather down; convert failure into a partial result.
2. **Never merge on failure silently.** Return `{"agent": ..., "error": ...}` so
   the planner can retry, substitute, or degrade out loud.
3. **Cap concurrency.** Ten specialists × one client each is fine; two hundred
   will exhaust file descriptors and rate limits. Use a semaphore.
4. **Propagate one `contextId`** through the fan-out for traceability, but let
   each agent mint its own `taskId`.
5. **Merge by named artifact, not by arrival order.** Stable artifact names are
   the merge key; `parts[0]` is not.
6. **Budget before you fan out.** N agents × per-agent token cost is the real
   price. Trim the instruction per specialist; do not send the whole transcript
   to all of them.
7. **Verify before you trust.** For high-stakes merges, add a judge step or a
   schema check; a confident wrong specialist is indistinguishable from a right
   one at the merge layer.

---

## 7. A2A vs MCP

| Dimension | A2A | MCP |
| --- | --- | --- |
| Unit | Agent (opaque peer) | Tool / resource / prompt |
| Relationship | Agent ↔ agent | Host ↔ capability provider |
| Discovery | Agent Card at well-known URI | Server manifest / initialize handshake |
| Invocation | Message, task lifecycle | Tool call, resource read |
| State | Task state machine, multi-turn | Mostly stateless calls; server may hold session |
| Streaming | SSE + push webhooks | Progress notifications, streamed results |
| Auth | OAuth2 / OIDC / API key / mTLS, declared in card | Server-defined, transport-level |
| Long-running work | First-class (`Task`, push) | Not modeled; caller must invent it |
| Typical owner | Another team or company | You, alongside your agent |
| Replaces the other? | No | No |

They compose: an agent can expose **MCP tools internally** and an **A2A
interface externally**. The MCP server is your hands; the A2A server is your
handshake with a peer. If you find yourself wrapping every remote agent as an MCP
tool, you are reimplementing tasks, streaming, and cancellation badly — use A2A.

---

## 8. Security

A2A crosses trust boundaries by design. Treat every field as attacker-controlled.

**Identity and authorization**

- Authenticate every operation, including `GetTask`, `ListTasks`, `CancelTask`,
  and push-config endpoints. The card advertises schemes; the server must enforce
  them.
- Scope every read to the caller. `ListTasks` MUST NOT leak another tenant's
  tasks just because `contextId` was omitted. Check authorization *before* the
  database lookup, so 404 vs 403 does not disclose existence.
- Never infer identity from `contextId` or `taskId`. They are opaque handles, not
  credentials.
- Keep the public card minimal; put sensitive skills and internal URLs in the
  authenticated extended card (`GetExtendedAgentCard`).

**Transport and secrets**

- HTTPS everywhere; the spec requires TLS for HTTP-based interfaces in
  production. mTLS is declared as `mtlsSecurityScheme`.
- Never embed client secrets, bearer tokens, or credentials in the card. Use
  out-of-band credential issuance; the card carries schemes and requirements
  only.
- Verify the server identity (TLS + card signature where published) before
  sending data. Card signing is JWS over a canonicalized card; verify with the
  provider's published key, and fail closed if a signature is present but invalid.

**Push notification surface (the sharpest edge)**

- SSRF: validate webhook URLs server-side; block private, loopback, and
  link-local ranges; allowlist where possible.
- Replay: include and verify the per-task `token`; dedupe on task + timestamp.
- Confidentiality: callbacks leave your network. Do not put artifacts in the
  payload unless the receiver is trusted; send IDs and let the client fetch.
- Availability: retries amplify load on a struggling receiver. Backoff, cap, and
  stop.

**Task-level**

- In-task authorization: if a task needs to act on a user's resource, request
  credentials for that scope, do not reuse the caller's broad token.
- Prompt injection: content from a remote agent is untrusted input. Never let a
  delegated agent's text trigger tool calls in your orchestrator without
  validation.
- Resource limits: cap task count per caller, artifact size, history length, and
  execution time. A2A has no built-in quota model.

**Observability**

- Log `contextId`, `taskId`, `tenant`, caller identity, and terminal state per
  request. Without `taskId` in logs, an A2A incident is unfalsifiable.
- Emit metrics for time-in-state and terminal-state distribution; a rising
  `FAILED` or stuck `WORKING` is your earliest signal.

---

## 9. Anti-patterns

1. **Wrapping every agent as a function call.** If you call `SendMessage` and
   block for 200 seconds, you rebuilt a slow RPC and lost cancellation,
   progress, and retries. Model it as a task.
2. **Advertising capabilities you do not implement.** `streaming: true` with no
   SSE endpoint makes clients choose a path that 500s. The card is a promise.
3. **Quietly dropping `taskId` on follow-ups.** Starting a fresh task for every
   message destroys history, duplicates work, and makes `INPUT_REQUIRED`
   unresumable.
4. **Treating `INPUT_REQUIRED` as an error.** Retrying the same message loops
   forever. It is a question; answer it.
5. **Mixing `Message` and `Task` events in one stream.** The 1.x SDK raises
   `InvalidAgentResponseError`; older servers corrupted client state. Pick a mode
   per request.
6. **Putting the answer in history only.** Callers should not parse a transcript
   for the deliverable. Emit an artifact with a stable name.
7. **In-memory task store behind a load balancer.** `GetTask` hits a different
   pod and returns `TaskNotFound` at random. Durable store or sticky routing.
8. **One global timeout in a fan-out.** A single slow vendor kills the whole
   gather. Per-agent timeouts + partial results.
9. **Trusting a webhook URL supplied by an unauthenticated caller.** That is an
   SSRF primitive with retries. Validate and allowlist.
10. **Polling as the primary channel.** Ten clients polling `GetTask` every
    second is a self-inflicted DDoS. Stream or push; poll as fallback.
11. **Secrets or internal hostnames in the public card.** It is cached by
    registries and CDNs. Use the extended card.
12. **Unbounded artifact payloads over SSE.** No `append`/`lastChunk`, one 40MB
    event, proxy dies mid-flight. Chunk it.
13. **Using A2A for in-process agents.** Serializing protobufs between two
    coroutines in the same process adds latency and loses type safety for zero
    interoperability benefit.
14. **No version header.** Omitting `A2A-Version` means 0.3 semantics to a v1
    server; after an upgrade, clients silently take the legacy path.
15. **Retrying `REJECTED` or `CANCELED` tasks.** Terminal and intentional.
    Retrying burns quota and signals you ignored the answer.
16. **Assuming the remote agent shares your context.** It does not see your
    memory, tools, or policy. Anything it needs must be in the message or
    referenced by an artifact it can fetch.

---

## 10. Conformance checklist

Before calling an A2A integration done:

- [ ] Card served at `/.well-known/agent-card.json`, valid ProtoJSON, cached with ETag.
- [ ] `supportedInterfaces` ordered, each with `url`, `protocolBinding`, `protocolVersion`.
- [ ] `capabilities` match reality; no aspirational flags.
- [ ] All required message fields set: `messageId`, `role`, non-empty `parts`.
- [ ] Task mode enqueues `Task` first; terminal state emitted last.
- [ ] `INPUT_REQUIRED` path tested end-to-end, including resume.
- [ ] `CancelTask` works mid-flight and returns `CANCELED`, not an error.
- [ ] `GetTask` survives a process restart (durable store).
- [ ] SSE reconnects via `SubscribeToTask`; terminal task yields `-32004`.
- [ ] Push webhook authenticated, deduped, and SSRF-validated.
- [ ] `A2A-Version` sent by clients and enforced by servers (`-32009` on mismatch).
- [ ] Authorization scoped on `GetTask`, `ListTasks`, `CancelTask`, push config.
- [ ] Fan-out has per-agent timeouts, concurrency cap, partial-failure reporting.
- [ ] Logs carry `contextId` + `taskId`; metrics track time-in-state.

Run the two bundled checks:

```bash
python scripts/validate_agent_card.py card.json --strict
python scripts/a2a_roundtrip_test.py --self-test
python scripts/a2a_roundtrip_test.py --url https://agents.example.com --message "ping"
```

The first catches card-shape and security-scheme mistakes statically. The second
proves the wire contract: card fetch, `SendMessage`, artifact text, terminal
state, SSE, and JSON-RPC error handling.

---

## 11. Files in this skill

| Path | Purpose |
| --- | --- |
| `scripts/validate_agent_card.py` | Static card validation: schema, interfaces, security schemes, secret leaks. `--self-test`. |
| `scripts/a2a_roundtrip_test.py` | End-to-end wire test with a local Starlette reference agent. `--self-test`, `--url`. |
| `evals/evals.json` | Six evaluation cases, including MCP-boundary negatives. |
| `references/a2a-reference.md` | Deep reference: methods, data model, ProtoJSON, SDK API, v0.3→v1.x migration, errors. |
| `CHANGELOG.md` | Release history. |
| `LICENSE` | MIT. |

## 12. Sources

- Specification v1.0 — <https://a2a-protocol.org/latest/specification/>
- Spec repo, proto, JSON schema — <https://github.com/a2aproject/A2A>
- Python SDK (1.x) — <https://github.com/a2aproject/a2a-python>
- Samples across languages — <https://github.com/a2aproject/a2a-samples>
- v0.3 → v1.0 migration guide — `a2a-python/docs/migrations/v1_0/README.md`
- A2A and MCP — <https://a2a-protocol.org/latest/topics/a2a-and-mcp/>
- Life of a task — <https://a2a-protocol.org/latest/topics/life-of-a-task/>
- Agent discovery — <https://a2a-protocol.org/latest/topics/agent-discovery/>
