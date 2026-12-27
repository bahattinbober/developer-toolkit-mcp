"""Isolated telemetry collection for agent benchmarks."""

from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import tempfile
import tomllib
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path


class TelemetryError(RuntimeError):
    """Telemetry initialization or validation failed."""


MCP_CONFIG_NAME = "developer-toolkit-mcp.json"
EXPECTED_SERVER_NAME = "developer-toolkit"
EVENT_LOG_ENV = "DEVTOOLKIT_TOOL_EVENT_LOG"
DEFAULT_MAX_TURNS = 10

_TOOL_NAME = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_AGENT_HEADER = re.compile(r"^[ \t]*\[agent\][ \t]*(?:#.*)?$", re.MULTILINE)


@dataclass(frozen=True)
class IsolatedEnvironment:
    home: Path
    config_path: Path
    telemetry_path: Path
    traces_path: Path
    mcp_config_path: Path
    event_log_path: Path
    tools: tuple[str, ...]
    max_turns: int

    def environment(self) -> dict[str, str]:
        """Environment for the measured agent run (tool event log enabled)."""
        return {
            **self.probe_environment(),
            EVENT_LOG_ENV: str(self.event_log_path),
        }

    def probe_environment(self) -> dict[str, str]:
        """Environment for tool probing (no tool event log)."""
        return {
            "OPENJARVIS_HOME": str(self.home),
            "OPENJARVIS_CONFIG": str(self.config_path),
        }


def validate_tools(tools: tuple[str, ...]) -> tuple[str, ...]:
    if not tools:
        raise TelemetryError("Explicit tools are required")

    if len(set(tools)) != len(tools):
        raise TelemetryError("Duplicate tool names")

    if any(not isinstance(name, str) or not _TOOL_NAME.match(name) for name in tools):
        raise TelemetryError("Invalid tool name")

    return tuple(tools)


def build_benchmark_mcp_config(raw: str, tools: tuple[str, ...]) -> str:
    """Restrict the single local toolkit server to exactly the given tools."""
    tools = validate_tools(tools)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise TelemetryError("MCP configuration is not valid JSON") from exc

    if isinstance(data, dict):
        data = [data]

    if not isinstance(data, list) or len(data) != 1:
        raise TelemetryError("Exactly one MCP server must be configured")

    server = data[0]

    if not isinstance(server, dict):
        raise TelemetryError("MCP server entry must be an object")

    if server.get("name") != EXPECTED_SERVER_NAME:
        raise TelemetryError(f"Unexpected MCP server: {server.get('name')!r}")

    if server.get("url"):
        raise TelemetryError("Remote MCP servers are not allowed")

    command = server.get("command")
    args = server.get("args", [])

    if not isinstance(command, str) or not command:
        raise TelemetryError("Local MCP server command is required")

    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        raise TelemetryError("MCP server args must be strings")

    excluded = server.get("exclude_tools", [])

    if not isinstance(excluded, list) or set(excluded) & set(tools):
        raise TelemetryError("exclude_tools conflicts with the requested tools")

    rewritten = dict(server)
    rewritten["include_tools"] = list(tools)

    return json.dumps([rewritten], indent=2)


def build_benchmark_config(
    source: str,
    *,
    telemetry_path: Path,
    traces_path: Path,
    max_turns: int = DEFAULT_MAX_TURNS,
) -> str:
    """Return a copy of an OpenJarvis config with benchmark isolation applied."""
    if type(max_turns) is not int or max_turns < 1:
        raise TelemetryError("max_turns must be a positive integer")

    try:
        parsed = tomllib.loads(source)
    except tomllib.TOMLDecodeError as exc:
        raise TelemetryError("Original config is not valid TOML") from exc

    if "telemetry" in parsed:
        raise TelemetryError("Existing telemetry section requires explicit handling")

    if "traces" in parsed:
        raise TelemetryError("Existing traces section requires explicit handling")

    skills = parsed.get("skills")

    if skills is not None and skills.get("enabled", True) is not False:
        raise TelemetryError("Existing skills section conflicts with isolation")

    mcp = parsed.get("tools", {}).get("mcp", {})

    if mcp.get("enabled") is not True or mcp.get("servers") != MCP_CONFIG_NAME:
        raise TelemetryError(
            f"[tools.mcp] must be enabled and reference {MCP_CONFIG_NAME}"
        )

    agent = parsed.get("agent")

    if agent is not None and "max_turns" in agent:
        if agent["max_turns"] != max_turns:
            raise TelemetryError("Existing agent.max_turns conflicts with benchmark")
    elif agent is not None:
        headers = _AGENT_HEADER.findall(source)

        if len(headers) != 1:
            raise TelemetryError("Cannot locate a unique [agent] table")

        match = _AGENT_HEADER.search(source)
        source = (
            source[: match.end()] + f"\nmax_turns = {max_turns}" + source[match.end() :]
        )
    else:
        source += f"\n\n[agent]\nmax_turns = {max_turns}\n"

    source += (
        "\n\n[telemetry]\n"
        "enabled = true\n"
        f"db_path = {json.dumps(str(telemetry_path))}\n"
        "\n[traces]\n"
        "enabled = true\n"
        f"db_path = {json.dumps(str(traces_path))}\n"
    )

    if skills is None:
        source += "\n[skills]\nenabled = false\n"

    try:
        result = tomllib.loads(source)
        verified = (
            result["agent"]["max_turns"] == max_turns
            and result["skills"]["enabled"] is False
            and result["telemetry"]["db_path"] == str(telemetry_path)
            and result["traces"]["db_path"] == str(traces_path)
        )
    except (tomllib.TOMLDecodeError, KeyError, TypeError) as exc:
        raise TelemetryError("Benchmark configuration could not be built") from exc

    if not verified:
        raise TelemetryError("Benchmark configuration verification failed")

    return source


def _write_private(path: Path, text: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)

    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)


@contextmanager
def isolated_environment(
    original_home: Path,
    tools: tuple[str, ...],
    *,
    max_turns: int = DEFAULT_MAX_TURNS,
) -> Iterator[IsolatedEnvironment]:
    """Create a temporary OpenJarvis home restricted to the given tools.

    The user's original files are only read. The temporary directory,
    including telemetry, traces and tool event logs, is removed on exit;
    callers must copy what they need before leaving the context.
    """
    tools = validate_tools(tuple(tools))
    original_home = original_home.expanduser().resolve()

    original_config = original_home / "config.toml"
    original_mcp = original_home / MCP_CONFIG_NAME

    if not original_config.is_file():
        raise TelemetryError("Original config not found")

    if not original_mcp.is_file():
        raise TelemetryError("MCP configuration not found")

    source = original_config.read_text(encoding="utf-8")
    mcp_source = original_mcp.read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="devtoolkit-benchmark-") as directory:
        home = Path(directory)
        environment = IsolatedEnvironment(
            home=home,
            config_path=home / "config.toml",
            telemetry_path=home / "telemetry.db",
            traces_path=home / "traces.db",
            mcp_config_path=home / MCP_CONFIG_NAME,
            event_log_path=home / "tool-events.jsonl",
            tools=tools,
            max_turns=max_turns,
        )

        _write_private(
            environment.mcp_config_path,
            build_benchmark_mcp_config(mcp_source, tools),
        )
        _write_private(
            environment.config_path,
            build_benchmark_config(
                source,
                telemetry_path=environment.telemetry_path,
                traces_path=environment.traces_path,
                max_turns=max_turns,
            ),
        )

        yield environment


@dataclass(frozen=True)
class InferenceRecord:
    id: int
    model_id: str
    engine: str
    prompt_tokens: int
    prompt_tokens_evaluated: int
    completion_tokens: int
    total_tokens: int
    latency_seconds: float
    token_counting_version: int


@dataclass(frozen=True)
class TelemetrySummary:
    inference_count: int
    prompt_tokens: int
    prompt_tokens_evaluated: int
    completion_tokens: int
    total_tokens: int
    inference_seconds: float
    max_prompt_tokens: int
    max_evaluated_prompt_tokens: int
    context_window: int
    reported_context_overflow_count: int
    peak_reported_context_ratio: float
    token_counting_version: int


def read_telemetry(
    path: Path,
    *,
    expected_model: str,
    expected_engine: str = "ollama",
    expected_version: int = 2,
) -> list[InferenceRecord]:
    path = path.expanduser().resolve()

    if not path.is_file():
        raise TelemetryError("Telemetry database not found")

    try:
        with closing(
            sqlite3.connect(
                f"{path.as_uri()}?mode=ro",
                uri=True,
            )
        ) as conn:
            conn.row_factory = sqlite3.Row

            rows = conn.execute("""
                SELECT
                    id,
                    model_id,
                    engine,
                    prompt_tokens,
                    prompt_tokens_evaluated,
                    completion_tokens,
                    total_tokens,
                    latency_seconds,
                    token_counting_version
                FROM telemetry
                ORDER BY id
            """).fetchall()

    except sqlite3.Error as exc:
        raise TelemetryError(f"Could not read telemetry: {exc}") from exc

    if not rows:
        raise TelemetryError("No inference records")

    records = []

    for row in rows:
        record = InferenceRecord(**dict(row))

        if record.model_id != expected_model:
            raise TelemetryError("Unexpected model")

        if record.engine != expected_engine:
            raise TelemetryError("Unexpected engine")

        if record.token_counting_version != expected_version:
            raise TelemetryError("Unexpected token counting version")

        counts = (
            record.prompt_tokens,
            record.prompt_tokens_evaluated,
            record.completion_tokens,
            record.total_tokens,
        )

        if any(type(value) is not int or value < 0 for value in counts):
            raise TelemetryError("Invalid token counts")

        if record.total_tokens != (record.prompt_tokens + record.completion_tokens):
            raise TelemetryError("Inconsistent token total")

        if (
            not isinstance(record.latency_seconds, (int, float))
            or not math.isfinite(record.latency_seconds)
            or record.latency_seconds < 0
        ):
            raise TelemetryError("Invalid inference latency")

        records.append(record)

    return records


def summarize_telemetry(
    records: list[InferenceRecord],
    *,
    context_window: int = 16384,
) -> TelemetrySummary:
    if not records:
        raise TelemetryError("No inference records")

    if context_window < 1:
        raise ValueError("Context window must be positive")

    versions = {record.token_counting_version for record in records}

    if len(versions) != 1:
        raise TelemetryError("Mixed token counting versions")

    max_prompt = max(record.prompt_tokens for record in records)

    return TelemetrySummary(
        inference_count=len(records),
        prompt_tokens=sum(r.prompt_tokens for r in records),
        prompt_tokens_evaluated=sum(r.prompt_tokens_evaluated for r in records),
        completion_tokens=sum(r.completion_tokens for r in records),
        total_tokens=sum(r.total_tokens for r in records),
        inference_seconds=sum(r.latency_seconds for r in records),
        max_prompt_tokens=max_prompt,
        max_evaluated_prompt_tokens=max(r.prompt_tokens_evaluated for r in records),
        context_window=context_window,
        reported_context_overflow_count=sum(
            r.prompt_tokens > context_window for r in records
        ),
        peak_reported_context_ratio=(max_prompt / context_window),
        token_counting_version=versions.pop(),
    )


# Argument keys whose string values are recorded verbatim from OpenJarvis
# traces: workspace-relative paths and enum-like options. Free-text query
# and task strings are reduced to their length.
_TRACE_STRING_KEYS = frozenset({"file", "path", "method"})


def _summarize_arguments(arguments: object) -> dict[str, object]:
    if not isinstance(arguments, dict):
        return {"_invalid": type(arguments).__name__}

    summary: dict[str, object] = {}

    for key, value in sorted(arguments.items()):
        key = str(key)[:64]

        if value is None or isinstance(value, (bool, int, float)):
            summary[key] = value
        elif isinstance(value, str) and key in _TRACE_STRING_KEYS:
            summary[key] = value[:300]
        elif isinstance(value, str):
            summary[f"{key}_chars"] = len(value)
        else:
            summary[f"{key}_type"] = type(value).__name__

    return summary


def read_tool_trace(path: Path) -> list[dict[str, object]]:
    """Read tool-call steps from an OpenJarvis trace database (read-only).

    Returns an empty list when no trace was saved, e.g. after a timeout.
    Tool results are reduced to their length.
    """
    path = path.expanduser().resolve()

    if not path.is_file():
        return []

    try:
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as conn:
            rows = conn.execute(
                """
                SELECT step_index, duration_seconds, input, output
                FROM trace_steps
                WHERE step_type = 'tool_call'
                ORDER BY trace_id, step_index
                """
            ).fetchall()
    except sqlite3.Error as exc:
        raise TelemetryError(f"Could not read traces: {exc}") from exc

    steps = []

    for step_index, duration, raw_input, raw_output in rows:
        try:
            data_in = json.loads(raw_input)
            data_out = json.loads(raw_output)
        except json.JSONDecodeError:
            steps.append({"step_index": step_index, "invalid": True})
            continue

        result = data_out.get("result", "")

        steps.append(
            {
                "step_index": step_index,
                "tool": data_in.get("tool", ""),
                "arguments": _summarize_arguments(data_in.get("arguments", {})),
                "duration_seconds": duration,
                "success": data_out.get("success"),
                "result_chars": len(result) if isinstance(result, str) else None,
            }
        )

    return steps


def read_tool_events(path: Path, max_bytes: int = 4 * 1024 * 1024) -> list[dict]:
    """Read the toolkit's opt-in JSONL tool event log if it exists."""
    if not path.is_file():
        return []

    if path.stat().st_size > max_bytes:
        raise TelemetryError("Tool event log is unexpectedly large")

    events = []

    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            events.append({"invalid_line_chars": len(line)})

    return events
