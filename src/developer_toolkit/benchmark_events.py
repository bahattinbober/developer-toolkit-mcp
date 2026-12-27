"""Opt-in tool event log for controlled agent benchmarks.

Disabled unless DEVTOOLKIT_TOOL_EVENT_LOG names an absolute file path whose
parent directory already exists. Each tool call appends one JSON line with
timing, outcome, output size, approved argument summaries and, for semantic
tools, whether the in-memory index was built during the call.

Never records source code, tool output, environment variables or raw
argument text.
"""

from __future__ import annotations

import json
import os
import stat
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

ENV_VAR = "DEVTOOLKIT_TOOL_EVENT_LOG"
SCHEMA_VERSION = 1


class ToolEventLog:
    """Append-only JSONL writer with private file permissions."""

    def __init__(self, path: str | Path) -> None:
        candidate = Path(path)

        if not candidate.is_absolute():
            raise ValueError(f"{ENV_VAR} must be an absolute path.")

        parent = candidate.parent

        if parent.is_symlink() or not parent.is_dir():
            raise ValueError(f"{ENV_VAR} parent must be an existing directory.")

        self.path = candidate
        self._sequence = 0
        self._warned = False

    @classmethod
    def from_env(cls) -> ToolEventLog | None:
        value = os.environ.get(ENV_VAR, "").strip()
        return cls(value) if value else None

    def write(self, event: dict[str, Any]) -> None:
        self._sequence += 1
        record = {
            "schema": SCHEMA_VERSION,
            "sequence": self._sequence,
            "pid": os.getpid(),
            "timestamp": time.time(),
            **event,
        }
        line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"

        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW

        try:
            fd = os.open(self.path, flags, 0o600)
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):
                    raise OSError("Event log is not a regular file.")
                os.write(fd, line.encode("utf-8"))
            finally:
                os.close(fd)
        except OSError as exc:
            # A broken log must not change tool behavior during a benchmark.
            if not self._warned:
                self._warned = True
                print(f"Tool event log unavailable: {exc}", file=sys.stderr)


def observe(
    log: ToolEventLog | None,
    tool: str,
    arguments: dict[str, int | float | bool | str | None],
    call: Callable[[], str],
    index_status: Callable[[], dict] | None = None,
) -> str:
    """Run a tool call and record one event when logging is enabled.

    ``arguments`` must contain only approved non-sensitive summaries such as
    numeric limits, booleans, enum values and argument lengths.
    """
    if log is None:
        return call()

    before = index_status() if index_status is not None else None
    started = time.perf_counter()
    event: dict[str, Any] = {"event": "tool_call", "tool": tool, "arguments": arguments}

    try:
        result = call()
    except Exception as exc:
        event.update(success=False, error_type=type(exc).__name__, output_chars=0)
        raise
    else:
        event.update(success=True, output_chars=len(result))
        return result
    finally:
        event["elapsed_seconds"] = round(time.perf_counter() - started, 6)

        if index_status is not None and before is not None:
            after = index_status()
            built = after["generation"] != before["generation"]
            event["index"] = {
                "ready_before": before["ready"],
                "ready_after": after["ready"],
                "generation": after["generation"],
                "built_during_call": built,
                "model_digest": after.get("model_digest"),
                "statistics": after.get("statistics") if built else None,
            }

        log.write(event)
