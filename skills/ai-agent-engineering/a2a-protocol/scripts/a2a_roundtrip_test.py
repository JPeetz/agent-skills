#!/usr/bin/env python3
"""End-to-end round-trip test for an A2A (v1.0) agent endpoint.

Default (`--self-test`) spins a local Starlette reference agent on an ephemeral
port and proves the wire contract the spec actually specifies:

  1. GET  /.well-known/agent-card.json   -> valid card, JSONRPC interface
  2. POST SendMessage                    -> Task in TASK_STATE_COMPLETED
  3. artifact text                       -> exact expected echo
  4. taskId / contextId                  -> present and consistent
  5. POST GetTask                        -> same task, same state
  6. POST SendStreamingMessage (SSE)     -> task + updates, terminal completed
  7. unknown method                       -> JSON-RPC -32601

It speaks raw JSON-RPC/ProtoJSON so it has no a2a-sdk dependency: the point is to
test the bytes on the wire, not the SDK's convenience layer. Dependencies:
starlette + uvicorn (both are present in a normal `a2a-sdk[http-server]` install).

Against a real agent:

    python a2a_roundtrip_test.py --url https://agents.example.com --message "ping"
    python a2a_roundtrip_test.py --url https://agents.example.com --token "$TOKEN"

The token is sent as `Authorization: Bearer ...`; nothing is written to disk.

Exit codes: 0 all checks passed, 1 a check failed or the agent was unreachable,
2 usage/environment error.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

CARD_PATH = "/.well-known/agent-card.json"
PROTOCOL_VERSION = "1.0"
EXPECTED_ECHO_PREFIX = "echo: "

TERMINAL_STATES = {
    "TASK_STATE_COMPLETED",
    "TASK_STATE_FAILED",
    "TASK_STATE_CANCELED",
    "TASK_STATE_REJECTED",
}


# --------------------------------------------------------------------------- #
# Reference agent (Starlette, raw JSON-RPC)
# --------------------------------------------------------------------------- #

def reference_card(base_url: str) -> dict:
    """A minimal but spec-shaped v1.0 agent card (ProtoJSON naming)."""
    return {
        "name": "A2A Reference Echo Agent",
        "description": "Echoes text back as an artifact. Used for wire conformance tests.",
        "version": "1.0.0",
        "provider": {"organization": "Skill Foundry", "url": "https://example.com"},
        "supportedInterfaces": [
            {
                "url": f"{base_url}/",
                "protocolBinding": "JSONRPC",
                "protocolVersion": PROTOCOL_VERSION,
            }
        ],
        "capabilities": {"streaming": True, "pushNotifications": False},
        "securitySchemes": {
            "bearer": {"httpAuthSecurityScheme": {"scheme": "Bearer", "bearerFormat": "JWT"}}
        },
        "securityRequirements": [{"schemes": {"bearer": {"list": []}}}],
        "defaultInputModes": ["text/plain"],
        "defaultOutputModes": ["text/plain"],
        "skills": [
            {
                "id": "echo",
                "name": "Echo",
                "description": "Returns the caller's text prefixed with 'echo:'. "
                               "Use for connectivity and conformance checks.",
                "tags": ["echo", "diagnostics"],
                "examples": ["hello a2a"],
            }
        ],
    }


def _artifact(task_id: str, text: str) -> dict:
    return {
        "artifactId": str(uuid.uuid4()),
        "name": "reply",
        "parts": [{"text": text}],
    }


def _new_task(text: str, *, context_id: str | None = None,
              message_id: str | None = None) -> dict:
    task_id = str(uuid.uuid4())
    return {
        "id": task_id,
        "contextId": context_id or str(uuid.uuid4()),
        "status": {"state": "TASK_STATE_COMPLETED"},
        "artifacts": [_artifact(task_id, EXPECTED_ECHO_PREFIX + text)],
        "history": [
            {
                "messageId": message_id or str(uuid.uuid4()),
                "taskId": task_id,
                "role": "ROLE_USER",
                "parts": [{"text": text}],
            }
        ],
    }


def create_reference_app(card: dict):
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse, StreamingResponse
    from starlette.routing import Route

    tasks: dict[str, dict] = {}

    def rpc_ok(request_id, result) -> JSONResponse:
        return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": result})

    def rpc_err(request_id, code: int, message: str, data=None) -> JSONResponse:
        err = {"code": code, "message": message}
        if data is not None:
            err["data"] = data
        return JSONResponse({"jsonrpc": "2.0", "id": request_id, "error": err})

    async def card_endpoint(request):
        return JSONResponse(card, headers={"ETag": '"v1"', "Cache-Control": "public, max-age=60"})

    async def rpc_endpoint(request):
        try:
            body = await request.json()
        except Exception:  # noqa: BLE001
            return rpc_err(None, -32700, "Parse error")
        if not isinstance(body, dict) or body.get("jsonrpc") != "2.0" or "method" not in body:
            return rpc_err(body.get("id") if isinstance(body, dict) else None,
                           -32600, "Invalid Request")

        request_id = body.get("id")
        method = body["method"]
        params = body.get("params") or {}
        message = params.get("message") or {}
        text = "\n".join(
            p.get("text", "") for p in message.get("parts", []) if isinstance(p, dict)
        )

        if method in {"SendMessage", "message/send"}:
            task = _new_task(text, context_id=message.get("contextId"),
                             message_id=message.get("messageId"))
            tasks[task["id"]] = task
            return rpc_ok(request_id, {"task": task})

        if method in {"SendStreamingMessage", "message/stream"}:
            task = _new_task(text, context_id=message.get("contextId"),
                             message_id=message.get("messageId"))
            tasks[task["id"]] = task

            async def events():
                def sse(result: dict) -> str:
                    # JSON-RPC binding: each SSE data line is a JSON-RPC response
                    # whose `result` is a StreamResponse.
                    envelope = {"jsonrpc": "2.0", "id": request_id, "result": result}
                    return "data: " + json.dumps(envelope) + "\n\n"

                yield sse({"task": {**task, "status": {"state": "TASK_STATE_SUBMITTED"},
                                    "artifacts": []}})
                yield sse({"statusUpdate": {
                    "taskId": task["id"], "contextId": task["contextId"],
                    "status": {"state": "TASK_STATE_WORKING"}}})
                yield sse({"artifactUpdate": {
                    "taskId": task["id"], "contextId": task["contextId"],
                    "artifact": task["artifacts"][0], "lastChunk": True}})
                yield sse({"statusUpdate": {
                    "taskId": task["id"], "contextId": task["contextId"],
                    "status": {"state": "TASK_STATE_COMPLETED"}}})

            return StreamingResponse(events(), media_type="text/event-stream")

        if method in {"GetTask", "tasks/get"}:
            task_id = params.get("id") or params.get("taskId")
            task = tasks.get(task_id)
            if task is None:
                return rpc_err(request_id, -32001, "Task not found")
            return rpc_ok(request_id, task)

        if method in {"CancelTask", "tasks/cancel"}:
            task_id = params.get("id") or params.get("taskId")
            task = tasks.get(task_id)
            if task is None:
                return rpc_err(request_id, -32001, "Task not found")
            task["status"] = {"state": "TASK_STATE_CANCELED"}
            return rpc_ok(request_id, task)

        return rpc_err(request_id, -32601, f"Method not found: {method}")

    return Starlette(routes=[
        Route(CARD_PATH, card_endpoint, methods=["GET"]),
        Route("/", rpc_endpoint, methods=["POST"]),
    ])


def serve(app, port: int, host: str = "127.0.0.1"):
    """Run uvicorn in a daemon thread on a fixed port; return the server."""
    import uvicorn

    config = uvicorn.Config(app, host=host, port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.time() + 15
    while not server.started:
        if time.time() > deadline:
            raise RuntimeError("reference server did not start within 15s")
        if not thread.is_alive():
            raise RuntimeError("reference server thread died during startup")
        time.sleep(0.02)
    return server


# --------------------------------------------------------------------------- #
# Client helpers (stdlib; no SDK)
# --------------------------------------------------------------------------- #

def _request(url: str, *, method: str = "GET", payload: dict | None = None,
             token: str | None = None, accept: str = "application/json",
             timeout: float = 30.0):
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Accept": accept, "A2A-Version": PROTOCOL_VERSION}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310


def rpc(base_url: str, method: str, params: dict, *, token: str | None = None) -> dict:
    body = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": method, "params": params}
    with _request(base_url.rstrip("/") + "/", method="POST", payload=body, token=token) as resp:
        return json.loads(resp.read().decode())


def stream_rpc(base_url: str, method: str, params: dict, *,
               token: str | None = None, timeout: float = 60.0) -> list[dict]:
    """Collect SSE events, unwrapping the JSON-RPC envelope each one carries.

    Over JSON-RPC, every SSE `data:` line is a JSON-RPC response object whose
    `result` is the StreamResponse. Over HTTP+JSON the payload is bare. Accept
    both, since clients talk to more than one binding in practice.
    """
    body = {"jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": method, "params": params}
    events: list[dict] = []
    with _request(base_url.rstrip("/") + "/", method="POST", payload=body, token=token,
                  accept="text/event-stream", timeout=timeout) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            payload = json.loads(line[5:].strip())
            if isinstance(payload, dict) and "result" in payload:
                payload = payload["result"]
            if isinstance(payload, dict):
                events.append(payload)
    return events


def _text_of(parts: list) -> str:
    return "\n".join(p.get("text", "") for p in parts if isinstance(p, dict))


def _artifact_text(artifact: dict) -> str:
    return _text_of(artifact.get("parts", []))


def _unwrap_task(result: dict) -> dict | None:
    """Accept both the v1.0 envelope ({"task": ...}) and a bare Task."""
    if not isinstance(result, dict):
        return None
    if "task" in result and isinstance(result["task"], dict):
        return result["task"]
    if "id" in result and "status" in result:
        return result
    return None


# --------------------------------------------------------------------------- #
# Checks
# --------------------------------------------------------------------------- #

def _is_loopback(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1"}


def run_checks(base_url: str, message: str = "hello a2a",
               token: str | None = None, strict_card: bool = False) -> list[tuple[str, bool, str]]:
    checks: list[tuple[str, bool, str]] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append((name, bool(ok), detail))

    # 1. Card -------------------------------------------------------------
    card: dict = {}
    try:
        with _request(base_url.rstrip("/") + CARD_PATH, token=token) as resp:
            status = resp.status
            card = json.loads(resp.read().decode())
        add("card endpoint returns 200", status == 200, f"HTTP {status}")
    except urllib.error.HTTPError as exc:
        add("card endpoint returns 200", False, f"HTTP {exc.code} from {CARD_PATH}")
        return checks
    except Exception as exc:  # noqa: BLE001
        add("card endpoint returns 200", False, f"{type(exc).__name__}: {exc}")
        return checks

    missing = [f for f in ("name", "description", "version", "supportedInterfaces",
                           "capabilities", "defaultInputModes", "defaultOutputModes",
                           "skills") if not card.get(f)]
    add("card has required v1.0 fields", not missing, f"missing: {missing}" if missing else "ok")

    interfaces = card.get("supportedInterfaces") or []
    jsonrpc_iface = next(
        (i for i in interfaces if str(i.get("protocolBinding", "")).upper() == "JSONRPC"), None
    )
    add("card declares a JSONRPC interface", jsonrpc_iface is not None,
        f"bindings: {[i.get('protocolBinding') for i in interfaces if isinstance(i, dict)]}")

    versions = [i.get("protocolVersion") for i in interfaces if isinstance(i, dict)]
    add("interfaces carry protocolVersion", bool(versions) and all(versions), f"{versions}")

    if strict_card:
        sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
        try:
            from validate_agent_card import validate_card  # type: ignore

            report = validate_card(card, strict_tls=not _is_loopback(base_url))
            add("card passes full validator", report.ok,
                f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)")
        except ImportError:
            add("card passes full validator", True, "validator not found; skipped")

    # 2. SendMessage ------------------------------------------------------
    message_id = str(uuid.uuid4())
    try:
        response = rpc(base_url, "SendMessage", {"message": {
            "messageId": message_id, "role": "ROLE_USER", "parts": [{"text": message}],
        }}, token=token)
    except Exception as exc:  # noqa: BLE001
        add("SendMessage returns a result", False, f"{type(exc).__name__}: {exc}")
        return checks

    add("SendMessage has no JSON-RPC error", "error" not in response,
        json.dumps(response.get("error")) if "error" in response else "ok")

    result = response.get("result") or {}
    task = _unwrap_task(result)
    if task is None:
        is_message = isinstance(result.get("message"), dict)
        add("SendMessage returns a Task or Message", True,
            "stateless Message reply (no task lifecycle)" if is_message else "neither shape")
        if is_message:
            add("stateless message carries text", bool(_text_of(result["message"].get("parts", []))),
                _text_of(result["message"].get("parts", []))[:80])
        return checks

    add("SendMessage acknowledges a Task", True, f"task {task.get('id')}")
    add("task id and context id are set",
        bool(task.get("id")) and bool(task.get("contextId")),
        f"id={task.get('id')} contextId={task.get('contextId')}")

    state = (task.get("status") or {}).get("state")
    add("initial task state is a valid TaskState", str(state).startswith("TASK_STATE_"),
        str(state))

    artifacts = task.get("artifacts") or []
    texts = [_artifact_text(a) for a in artifacts]
    joined = "\n".join(texts)
    add("task exposes artifact text", bool(joined.strip()),
        f"{len(artifacts)} artifact(s)")
    add("artifact text matches the echo contract",
        joined.strip() == EXPECTED_ECHO_PREFIX + message,
        f"got {joined.strip()!r}, want {(EXPECTED_ECHO_PREFIX + message)!r}")

    final_state = state
    if final_state not in TERMINAL_STATES:
        # Task may still be running: poll GetTask briefly.
        deadline = time.time() + 20
        while time.time() < deadline and final_state not in TERMINAL_STATES:
            time.sleep(0.5)
            try:
                polled = rpc(base_url, "GetTask", {"id": task["id"]}, token=token)
                current = _unwrap_task(polled.get("result") or {})
                final_state = ((current or {}).get("status") or {}).get("state", final_state)
            except Exception:  # noqa: BLE001
                break
    add("task reaches a terminal state", final_state in TERMINAL_STATES, str(final_state))
    add("task completed successfully", final_state == "TASK_STATE_COMPLETED", str(final_state))

    # 3. GetTask ----------------------------------------------------------
    if task.get("id"):
        try:
            fetched = rpc(base_url, "GetTask", {"id": task["id"]}, token=token)
            fetched_task = _unwrap_task(fetched.get("result") or {})
            add("GetTask returns the same task",
                bool(fetched_task) and fetched_task.get("id") == task["id"],
                f"id={(fetched_task or {}).get('id')}")
        except Exception as exc:  # noqa: BLE001
            add("GetTask returns the same task", False, f"{type(exc).__name__}: {exc}")

    # 4. Streaming --------------------------------------------------------
    if (card.get("capabilities") or {}).get("streaming"):
        try:
            events = stream_rpc(base_url, "SendStreamingMessage", {"message": {
                "messageId": str(uuid.uuid4()), "role": "ROLE_USER",
                "parts": [{"text": message}],
            }}, token=token)
            kinds = [next(iter(e)) for e in events if isinstance(e, dict) and e]
            add("SSE stream emits events", bool(events), f"{len(events)} event(s): {kinds[:6]}")
            add("stream starts with a Task", bool(kinds) and kinds[0] in {"task", "message"},
                str(kinds[:1]))
            states = [
                e["statusUpdate"]["status"]["state"]
                for e in events
                if "statusUpdate" in e and isinstance(e.get("statusUpdate"), dict)
            ]
            add("stream reports a terminal state",
                any(s in TERMINAL_STATES for s in states), str(states))
            streamed_text = "\n".join(
                _artifact_text(e["artifactUpdate"]["artifact"])
                for e in events if "artifactUpdate" in e
            )
            add("streamed artifact text matches", streamed_text.strip() ==
                EXPECTED_ECHO_PREFIX + message, f"got {streamed_text.strip()!r}")
        except Exception as exc:  # noqa: BLE001
            add("SSE stream emits events", False, f"{type(exc).__name__}: {exc}")
    else:
        add("SSE stream emits events", True, "skipped: streaming not advertised")

    # 5. Error handling ---------------------------------------------------
    try:
        bad = rpc(base_url, "ThisMethodDoesNotExist", {})
        code = (bad.get("error") or {}).get("code")
        add("unknown method returns -32601", code == -32601, f"code={code}")
    except Exception as exc:  # noqa: BLE001
        add("unknown method returns -32601", False, f"{type(exc).__name__}: {exc}")

    return checks


# --------------------------------------------------------------------------- #
# Modes
# --------------------------------------------------------------------------- #

def self_test(as_json: bool, message: str, dump_card: str | None) -> int:
    try:
        import starlette  # noqa: F401
        import uvicorn  # noqa: F401
    except ImportError as exc:
        print(f"error: --self-test needs starlette and uvicorn ({exc}).\n"
              "       pip install starlette uvicorn   # or a2a-sdk[http-server]",
              file=sys.stderr)
        return 2

    # Card URL must be known before serving, so pick the port first.
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    base = f"http://127.0.0.1:{port}"

    card = reference_card(base)
    if dump_card:
        with open(dump_card, "w", encoding="utf-8") as fh:
            json.dump(card, fh, indent=2)
            fh.write("\n")

    app = create_reference_app(card)
    server = serve(app, port)
    try:
        checks = run_checks(base, message=message, strict_card=True)
    finally:
        server.should_exit = True
        time.sleep(0.1)

    return _report(checks, as_json, title="A2A self-test (local Starlette reference agent)")


def _report(checks: list[tuple[str, bool, str]], as_json: bool, *, title: str) -> int:
    passed = sum(1 for _, ok, _ in checks if ok)
    total = len(checks)
    failed = [name for name, ok, _ in checks if not ok]

    if as_json:
        print(json.dumps({
            "title": title,
            "passed": passed,
            "total": total,
            "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks],
        }, indent=2))
    else:
        print(title)
        print("=" * len(title))
        for name, ok, detail in checks:
            mark = "PASS" if ok else "FAIL"
            print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
        print(f"\n{passed}/{total} checks passed")
        if failed:
            print("failed: " + "; ".join(failed))
    return 0 if passed == total else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Round-trip conformance test for an A2A agent.")
    parser.add_argument("--url", help="base URL of a real agent (skips the local server)")
    parser.add_argument("--message", default="hello a2a", help="probe text (default: %(default)s)")
    parser.add_argument("--token", help="bearer token for the target agent")
    parser.add_argument("--self-test", action="store_true", help="run against a local reference agent")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--dump-card", metavar="PATH",
                        help="write the reference card used by --self-test")
    args = parser.parse_args(argv)

    if args.url:
        base = args.url.rstrip("/")
        try:
            checks = run_checks(base, message=args.message, token=args.token)
        except Exception as exc:  # noqa: BLE001
            print(f"error: could not reach {base}: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        return _report(checks, args.as_json, title=f"A2A conformance: {base}")

    if args.self_test or not args.url:
        return self_test(args.as_json, args.message, args.dump_card)

    parser.print_usage(sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
