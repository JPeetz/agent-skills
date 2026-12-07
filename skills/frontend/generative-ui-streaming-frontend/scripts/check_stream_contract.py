#!/usr/bin/env python3
"""Check a recorded generative-UI stream trace against the event contract.

A streaming UI is a distributed state machine. Almost every production bug in
one — text rendered twice after reconnect, a spinner that never resolves, a
chart that mounts twice, a run that bills twice — is a contract violation that
was visible in the event log before it was visible on screen.

This script lints a JSONL trace (one event per line, the wire format in
SKILL.md §2.2) and reports:

  errors  the stream is malformed; the client cannot render it correctly
  warns   legal but suspicious; usually a buffering or UX defect

Usage
-----
    python3 check_stream_contract.py trace.jsonl
    python3 check_stream_contract.py trace.jsonl --json
    python3 check_stream_contract.py trace.jsonl --strict      # warnings fail
    python3 check_stream_contract.py --self-test

Exit codes: 0 clean, 1 errors (or warnings under --strict), 2 bad input.
Stdlib only; no network, no third-party imports.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Any, Iterable, TypeGuard

TOOL_END_STATUS = {"ok", "error", "cancelled"}
FINISH_REASONS = {"stop", "length", "tool", "content_filter"}
TERMINAL = {"message.end", "error"}
# One delta carrying the whole answer means the transport buffered the stream.
LARGE_DELTA = 2000


@dataclass(frozen=True)
class Finding:
    severity: str  # "error" | "warn"
    code: str
    seq: int | None
    message: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "code": self.code,
            "seq": self.seq,
            "message": self.message,
        }


def _is_int(value: Any) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_events(events: Iterable[Any]) -> list[Finding]:
    """Return every contract violation in an ordered list of stream events."""
    findings: list[Finding] = []

    def error(code: str, seq: int | None, message: str) -> None:
        findings.append(Finding("error", code, seq, message))

    def warn(code: str, seq: int | None, message: str) -> None:
        findings.append(Finding("warn", code, seq, message))

    events = list(events)
    if not events:
        error("empty_trace", None, "trace contains no events")
        return findings

    open_messages: set[str] = set()
    open_tools: dict[str, str] = {}
    seen_seq: set[int] = set()
    last_seq = 0
    last_cursor: int | None = None
    terminal_seen = False
    run_started = False
    text_delta_count = 0
    largest_delta = 0
    content_blocks = 0

    for index, event in enumerate(events):
        where = index + 1
        if not isinstance(event, dict):
            error("event_not_object", None, f"event #{where} is not a JSON object")
            continue

        event_type = event.get("type")
        seq_value = event.get("seq")

        if not isinstance(event_type, str) or not event_type:
            error("missing_type", None, f"event #{where} has no string 'type'")
            continue

        if not _is_int(seq_value):
            error("seq_invalid", None, f"{event_type} event #{where} has no integer 'seq'")
            continue
        seq = int(seq_value)

        # --- ordering / dedupe ------------------------------------------------
        if seq in seen_seq:
            error("seq_duplicate", seq, f"duplicate seq {seq}; replay dedupe is broken")
        elif seq <= last_seq:
            error(
                "seq_out_of_order",
                seq,
                f"seq {seq} arrives after {last_seq}; out-of-order events render text backwards",
            )
        elif seq != last_seq + 1:
            warn(
                "seq_gap",
                seq,
                f"seq jumps {last_seq} -> {seq}; events were dropped or never sent",
            )
        seen_seq.add(seq)
        last_seq = max(last_seq, seq)

        # --- resume cursor ----------------------------------------------------
        cursor = event.get("cursor")
        if cursor is not None:
            if not _is_int(cursor):
                error("cursor_invalid", seq, "'cursor' must be an integer")
            elif last_cursor is not None and cursor < last_cursor:
                warn(
                    "cursor_nonmonotonic",
                    seq,
                    f"cursor moved backwards {last_cursor} -> {cursor}; replay may loop",
                )
            else:
                last_cursor = cursor

        # --- terminal handling ------------------------------------------------
        if terminal_seen:
            if event_type == "run.start":
                warn(
                    "new_run_after_terminal",
                    seq,
                    "new run starts after a terminal event; confirm this is a regenerate, "
                    "not a double-submitted turn",
                )
                terminal_seen = False
                open_messages.clear()
                open_tools.clear()
                run_started = True
            else:
                error(
                    "event_after_terminal",
                    seq,
                    f"{event_type} arrives after the stream already terminated; "
                    "the client will discard it",
                )
                continue

        # --- per-type rules ---------------------------------------------------
        if event_type == "run.start":
            if run_started:
                error("duplicate_run_start", seq, "second run.start without a terminal event")
            run_started = True
            message_id = event.get("messageId")
            if not isinstance(message_id, str) or not message_id:
                error("run_start_no_message", seq, "run.start requires 'messageId'")
            else:
                open_messages.add(message_id)
            if not isinstance(event.get("runId"), str) or not event.get("runId"):
                warn("run_start_no_runid", seq, "no 'runId' — resume after a drop is impossible")

        elif event_type == "text.delta":
            if not run_started:
                warn("delta_before_run", seq, "text.delta before run.start")
            message_id = event.get("messageId")
            text = event.get("text")
            if not isinstance(message_id, str) or message_id not in open_messages:
                error(
                    "text_without_message",
                    seq,
                    f"text.delta for message {message_id!r} that is not open",
                )
            if not isinstance(text, str):
                error("delta_not_string", seq, "text.delta 'text' must be a string")
            elif text == "":
                error("empty_delta", seq, "empty text.delta wastes a frame and a render")
            else:
                text_delta_count += 1
                largest_delta = max(largest_delta, len(text))
                content_blocks += 1

        elif event_type == "tool.start":
            call_id = event.get("callId")
            name = event.get("name")
            if not isinstance(call_id, str) or not call_id:
                error("tool_start_no_callid", seq, "tool.start requires 'callId'")
            elif call_id in open_tools:
                error(
                    "duplicate_tool_start",
                    seq,
                    f"callId {call_id!r} already open; results will be attributed to the wrong block",
                )
            else:
                open_tools[call_id] = str(name or "unnamed")
            if not isinstance(name, str) or not name:
                warn(
                    "tool_start_no_name",
                    seq,
                    "tool.start without 'name' — the UI cannot label the wait",
                )
            content_blocks += 1

        elif event_type in ("tool.args", "tool.progress"):
            call_id = event.get("callId")
            if not isinstance(call_id, str) or call_id not in open_tools:
                error(
                    "tool_event_without_start",
                    seq,
                    f"{event_type} for callId {call_id!r} with no open tool.start",
                )
            if event_type == "tool.progress":
                step, total = event.get("step"), event.get("total")
                if step is not None and total is not None:
                    if not (_is_int(step) and _is_int(total)) or total <= 0 or step > total:
                        warn(
                            "progress_invalid",
                            seq,
                            f"progress {step!r}/{total!r} is not a valid fraction",
                        )

        elif event_type == "tool.end":
            call_id = event.get("callId")
            status = event.get("status")
            if not isinstance(call_id, str) or call_id not in open_tools:
                error(
                    "tool_end_without_start",
                    seq,
                    f"tool.end for callId {call_id!r} with no open tool.start",
                )
            else:
                del open_tools[call_id]
            if status not in TOOL_END_STATUS:
                error(
                    "tool_end_bad_status",
                    seq,
                    f"status {status!r} not in {sorted(TOOL_END_STATUS)}",
                )

        elif event_type == "ui.component":
            component = event.get("component")
            if not isinstance(component, str) or not component:
                error("component_no_name", seq, "ui.component requires a 'component' name")
            if "props" not in event:
                warn(
                    "component_no_props",
                    seq,
                    "ui.component without 'props' — the registry will render the fallback",
                )
            content_blocks += 1

        elif event_type == "message.end":
            message_id = event.get("messageId")
            if not isinstance(message_id, str) or message_id not in open_messages:
                error(
                    "end_without_message",
                    seq,
                    f"message.end for message {message_id!r} that is not open",
                )
            else:
                open_messages.discard(message_id)
            if event.get("finish") not in FINISH_REASONS:
                warn(
                    "finish_reason_unknown",
                    seq,
                    f"finish {event.get('finish')!r} not in {sorted(FINISH_REASONS)}",
                )
            terminal_seen = True

        elif event_type == "error":
            if not isinstance(event.get("code"), str) or not event.get("code"):
                error("error_no_code", seq, "error event requires a machine-readable 'code'")
            if not isinstance(event.get("retryable"), bool):
                error(
                    "error_no_retryable",
                    seq,
                    "error event must set 'retryable' — the client cannot pick a UX without it",
                )
            # An error terminates the run. Open blocks are intentionally left
            # incomplete on the client (partial output is preserved, SKILL.md §7.3),
            # so they are not unterminated-stream defects.
            open_messages.clear()
            open_tools.clear()
            terminal_seen = True

        else:
            error("unknown_type", seq, f"unknown event type {event_type!r}")

    # --- end of stream --------------------------------------------------------
    if open_messages:
        error(
            "unterminated_message",
            None,
            f"stream ended with open message(s) {sorted(open_messages)}; "
            "the client shows a forever-typing caret",
        )
    if open_tools:
        error(
            "unterminated_tool",
            None,
            f"stream ended with open tool call(s) {sorted(open_tools)}; the UI spins forever",
        )
    if text_delta_count == 1 and largest_delta >= LARGE_DELTA:
        warn(
            "buffered_stream",
            None,
            f"one {largest_delta}-char delta — the transport almost certainly buffered; "
            "check proxy/CDN for response buffering",
        )
    if content_blocks == 0 and terminal_seen:
        warn("empty_message", None, "stream completed with no text, tool, or component block")

    return findings


def load_trace(path: str) -> list[Any]:
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    events: list[Any] = []
    for lineno, line in enumerate(raw.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith(":"):
            continue  # blank line or SSE heartbeat comment
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"line {lineno}: invalid JSON — {exc}") from exc
    return events


# --- self test ---------------------------------------------------------------

VALID_TRACE = [
    {"seq": 1, "type": "run.start", "runId": "r_1", "messageId": "m_1"},
    {"seq": 2, "type": "text.delta", "messageId": "m_1", "text": "Let me look that up."},
    {"seq": 3, "type": "tool.start", "callId": "c_1", "name": "web_search"},
    {"seq": 4, "type": "tool.args", "callId": "c_1", "partialJson": '{"q":"EU AI'},
    {"seq": 5, "type": "tool.args", "callId": "c_1", "partialJson": ' Act"}'},
    {"seq": 6, "type": "tool.progress", "callId": "c_1", "step": 1, "total": 3},
    {"seq": 7, "type": "tool.end", "callId": "c_1", "status": "ok", "summary": "3 results"},
    {"seq": 8, "type": "text.delta", "messageId": "m_1", "text": "Obligations phase in."},
    {"seq": 9, "type": "ui.component", "component": "chart", "props": {"series": [1, 2]}},
    {"seq": 10, "type": "message.end", "messageId": "m_1", "finish": "stop"},
]

SELF_TESTS: list[tuple[str, list[dict], set[str], set[str]]] = [
    ("valid_trace", VALID_TRACE, set(), set()),
    (
        "duplicate_seq",
        [
            {"seq": 1, "type": "run.start", "runId": "r", "messageId": "m"},
            {"seq": 2, "type": "text.delta", "messageId": "m", "text": "a"},
            {"seq": 2, "type": "text.delta", "messageId": "m", "text": "a"},
            {"seq": 3, "type": "message.end", "messageId": "m", "finish": "stop"},
        ],
        {"seq_duplicate"},
        set(),
    ),
    (
        "tool_never_closed",
        [
            {"seq": 1, "type": "run.start", "runId": "r", "messageId": "m"},
            {"seq": 2, "type": "tool.start", "callId": "c", "name": "search"},
            {"seq": 3, "type": "message.end", "messageId": "m", "finish": "tool"},
        ],
        {"unterminated_tool"},
        set(),
    ),
    (
        "event_after_terminal",
        [
            {"seq": 1, "type": "run.start", "runId": "r", "messageId": "m"},
            {"seq": 2, "type": "message.end", "messageId": "m", "finish": "stop"},
            {"seq": 3, "type": "text.delta", "messageId": "m", "text": "late"},
        ],
        {"event_after_terminal"},
        set(),
    ),
    (
        "error_without_retryable",
        [
            {"seq": 1, "type": "run.start", "runId": "r", "messageId": "m"},
            {"seq": 2, "type": "error", "code": "provider_5xx"},
        ],
        {"error_no_retryable"},
        set(),
    ),
    (
        "buffered_single_delta",
        [
            {"seq": 1, "type": "run.start", "runId": "r", "messageId": "m"},
            {"seq": 2, "type": "text.delta", "messageId": "m", "text": "x" * 3000},
            {"seq": 3, "type": "message.end", "messageId": "m", "finish": "stop"},
        ],
        set(),
        {"buffered_stream"},
    ),
]


def self_test() -> int:
    failures = 0
    for name, trace, want_errors, want_warns in SELF_TESTS:
        findings = validate_events(trace)
        got_errors = {f.code for f in findings if f.severity == "error"}
        got_warns = {f.code for f in findings if f.severity == "warn"}
        ok = got_errors == want_errors and want_warns <= got_warns
        if name == "valid_trace":
            ok = ok and not findings
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {name}")
        if not ok:
            failures += 1
            print(f"    errors={sorted(got_errors)} expected={sorted(want_errors)}")
            print(f"    warns={sorted(got_warns)} expected⊇{sorted(want_warns)}")
    print(f"\n{len(SELF_TESTS) - failures}/{len(SELF_TESTS)} self-tests passed")
    return 0 if failures == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("trace", nargs="?", help="JSONL trace file, or '-' for stdin")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--self-test", action="store_true", help="run built-in fixtures")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.trace:
        parser.error("a trace path is required (or --self-test)")

    try:
        events = load_trace(args.trace)
    except SystemExit as exc:
        print(exc, file=sys.stderr)
        return 2

    findings = validate_events(events)
    errors = [f for f in findings if f.severity == "error"]
    warns = [f for f in findings if f.severity == "warn"]

    if args.json:
        print(json.dumps({"events": len(events), "findings": [f.as_dict() for f in findings]}, indent=2))
    else:
        for finding in findings:
            loc = f"seq {finding.seq}" if finding.seq is not None else "stream"
            print(f"{finding.severity.upper():5} [{loc}] {finding.code}: {finding.message}")
        print(f"\n{len(events)} events · {len(errors)} errors · {len(warns)} warnings")

    failed = bool(errors) or (args.strict and bool(warns))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
