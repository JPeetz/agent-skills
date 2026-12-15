#!/usr/bin/env python3
"""agent_spec_lint.py - check an agent spec against the 10-stage build pipeline.

Usage:
    python agent_spec_lint.py <spec-file>

The spec may be Markdown, YAML, or JSON. The linter flattens the spec to lowercase text and
reports whether each build stage has supporting evidence. Core stages must be present; optional
stages produce warnings only.

Exit codes:
    0 - all core stages present (optional stages may warn)
    1 - one or more core stages missing
    2 - usage / read / parse error
"""
import json
import re
import sys
from pathlib import Path

# stage -> list of lowercase tokens; a token matches when it appears at a word start
# (so "reason" matches "reasoning", "test" matches "testing" but not "latest").
CORE = {
    "1_role_and_goal": ["role", "goal", "purpose", "who it help", "the agent does"],
    "2_io_contract": ["schema", "pydantic", "json schema", "input", "output contract", "returns"],
    "3_behavior_prompt": ["system prompt", "instructions", "persona", "tone", "mcp", "protocol"],
    "4_reasoning_tools": ["reason", "react", "chain-of-thought", "chain of thought", "tool", "function call"],
    "5_multi_agent": ["multi-agent", "multi agent", "orchestrat", "sub-agent", "subagent", "handoff", "crew", "swarm", "graph"],
    "6_memory": ["memory", "rag", "context", "vector", "retriev", "embedding"],
    "7_modalities": ["voice", "vision", "tts", "text-to-speech", "speech", "image", "audio"],
    "8_output_delivery": ["markdown", "pdf", "json", "report", "format"],
    "9_ui": ["ui", "gradio", "streamlit", "fastapi", "interface", "endpoint", "front-end", "frontend"],
    "10_evaluation": ["eval", "test", "benchmark", "monitor", "log", "metric"],
}

# Everything is core in the poster; mark the genuinely optional stages so a missing
# one warns instead of failing.
OPTIONAL_STAGES = {"5_multi_agent", "7_modalities"}


def flatten(path: Path, text: str) -> str:
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            return json.dumps(json.loads(text), ensure_ascii=False).lower()
        except json.JSONDecodeError as exc:
            print(f"ERROR: invalid JSON: {exc}", file=sys.stderr)
            sys.exit(2)
    if suffix in (".yaml", ".yml"):
        try:
            import yaml  # optional dependency

            return json.dumps(yaml.safe_load(text), ensure_ascii=False).lower()
        except Exception:
            return text.lower()
    return text.lower()


def present(text: str, tokens) -> bool:
    return any(re.search(r"\b" + re.escape(tok), text) for tok in tokens)


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    path = Path(argv[1])
    if not path.is_file():
        print(f"ERROR: no such file: {path}", file=sys.stderr)
        return 2

    text = flatten(path, path.read_text(encoding="utf-8", errors="replace"))

    missing_core = []
    warned = []
    for stage, tokens in CORE.items():
        ok = present(text, tokens)
        optional = stage in OPTIONAL_STAGES
        if ok:
            mark = "ok"
        elif optional:
            mark = "warn"
            warned.append(stage)
        else:
            mark = "MISSING"
            missing_core.append(stage)
        kind = "optional" if optional else "core"
        print(f"  [{mark:>7}] {kind}: {stage}")

    if missing_core:
        print(f"\nFAIL: {len(missing_core)} core stage(s) missing: {', '.join(missing_core)}")
        return 1

    tail = f" ({len(warned)} optional gap(s): {', '.join(warned)})" if warned else ""
    print(f"\nPASS: all core stages present{tail}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
