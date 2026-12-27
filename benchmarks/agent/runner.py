"""Controlled OpenJarvis CLI execution for agent benchmarks."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class AgentRunnerError(RuntimeError):
    """Agent execution or response validation failed.

    ``kind`` classifies the failure; available diagnostics are preserved.
    """

    def __init__(
        self,
        message: str,
        *,
        kind: str = "error",
        stdout: str = "",
        stderr: str = "",
        returncode: int | None = None,
        wall_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode
        self.wall_seconds = wall_seconds


EVENT_LOG_ENV = "DEVTOOLKIT_TOOL_EVENT_LOG"
ALLOWED_ENVIRONMENT = frozenset({"OPENJARVIS_HOME", "OPENJARVIS_CONFIG", EVENT_LOG_ENV})
TERMINATE_GRACE_SECONDS = 5


def _text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def run_process(
    command: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    timeout: float,
) -> subprocess.CompletedProcess[str]:
    """Run a command in its own process group and kill the group on timeout.

    ``uv run`` starts the agent as a child process; killing only ``uv``
    would leave the agent and its MCP servers running.
    """
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )

    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(process.pid, sig)
            except ProcessLookupError:
                break

            try:
                stdout, stderr = process.communicate(timeout=TERMINATE_GRACE_SECONDS)
                break
            except subprocess.TimeoutExpired:
                continue
        else:
            stdout, stderr = exc.stdout, exc.stderr

        raise subprocess.TimeoutExpired(
            command, timeout, output=_text(stdout), stderr=_text(stderr)
        ) from exc

    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


@dataclass(frozen=True)
class RunnerConfig:
    openjarvis_root: Path
    model: str = "qwen3.5:4b"
    engine: str = "ollama"
    agent: str = "orchestrator"
    temperature: float = 0.0
    max_tokens: int = 2048
    context_window: int = 16384
    timeout_seconds: int = 300
    max_turns: int = 10


@dataclass(frozen=True)
class AgentRunResult:
    content: str
    turns: int
    tool_results: list[dict[str, Any]]
    wall_seconds: float
    requested_tools: tuple[str, ...]
    unexpected_tools: tuple[str, ...]
    stdout_chars: int
    stderr: str

    @property
    def tool_call_count(self) -> int:
        return len(self.tool_results)

    @property
    def successful_tool_calls(self) -> int:
        return sum(item["success"] is True for item in self.tool_results)

    @property
    def tool_output_chars(self) -> int:
        return sum(len(item["content"]) for item in self.tool_results)


class AgentRunner:
    def __init__(self, config: RunnerConfig) -> None:
        self.config = config
        self.root = config.openjarvis_root.expanduser().resolve()

        if not self.root.is_dir():
            raise AgentRunnerError(f"OpenJarvis directory not found: {self.root}")

        if config.max_tokens < 1:
            raise ValueError("max_tokens must be positive")

        if config.context_window < 1024:
            raise ValueError("context_window must be at least 1024")

        if config.timeout_seconds < 1:
            raise ValueError("timeout_seconds must be positive")

        if config.max_turns < 1:
            raise ValueError("max_turns must be positive")

    def build_command(
        self,
        task: str,
        tools: tuple[str, ...],
    ) -> list[str]:
        if not task.strip():
            raise ValueError("Task must not be empty")

        if not tools:
            raise ValueError("Explicit tools are required")

        if any(not name.strip() or "," in name for name in tools):
            raise ValueError("Invalid tool name")

        if len(set(tools)) != len(tools):
            raise ValueError("Duplicate tool names")

        return [
            "uv",
            "run",
            "--no-sync",
            "jarvis",
            "ask",
            "-m",
            self.config.model,
            "-e",
            self.config.engine,
            "-a",
            self.config.agent,
            "-t",
            str(self.config.temperature),
            "--max-tokens",
            str(self.config.max_tokens),
            "--no-context",
            "--persona",
            "none",
            "--no-stream",
            "--json",
            "--tools",
            ",".join(tools),
            "--",
            task,
        ]

    def run(
        self,
        task: str,
        tools: tuple[str, ...],
        *,
        environment: dict[str, str] | None = None,
    ) -> AgentRunResult:
        command = self.build_command(task, tools)

        env = os.environ.copy()
        env.pop(EVENT_LOG_ENV, None)

        if environment is not None:
            if set(environment) - ALLOWED_ENVIRONMENT:
                raise ValueError("Unsupported environment override")

            env.update(environment)

        env.pop("VIRTUAL_ENV", None)
        env["JARVIS_NUM_CTX"] = str(self.config.context_window)

        started = time.perf_counter()

        try:
            completed = run_process(
                command,
                cwd=self.root,
                env=env,
                timeout=self.config.timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise AgentRunnerError(
                "Agent execution timed out",
                kind="timeout",
                stdout=_text(exc.output),
                stderr=_text(exc.stderr),
                wall_seconds=time.perf_counter() - started,
            ) from exc
        except OSError as exc:
            raise AgentRunnerError(
                f"Could not launch agent: {exc}", kind="launch_error"
            ) from exc

        elapsed = time.perf_counter() - started

        def invalid(message: str, kind: str = "invalid_response") -> AgentRunnerError:
            return AgentRunnerError(
                message,
                kind=kind,
                stdout=completed.stdout,
                stderr=completed.stderr,
                returncode=completed.returncode,
                wall_seconds=elapsed,
            )

        if completed.returncode != 0:
            raise invalid(
                f"Agent exited with code {completed.returncode}: "
                f"{completed.stderr[-2000:]}",
                kind="nonzero_exit",
            )

        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise invalid("Agent returned invalid JSON") from exc

        if not isinstance(payload, dict):
            raise invalid("Expected a JSON object")

        content = payload.get("content")
        turns = payload.get("turns")
        tool_results = payload.get("tool_results")

        if not isinstance(content, str):
            raise invalid("Invalid content")

        if type(turns) is not int or turns < 1:
            raise invalid("Invalid turn count")

        if not isinstance(tool_results, list):
            raise invalid("Invalid tool results")

        for item in tool_results:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("tool_name"), str)
                or not isinstance(item.get("content"), str)
                or type(item.get("success")) is not bool
            ):
                raise invalid("Invalid tool result entry")

        unexpected = tuple(
            sorted(
                {
                    item["tool_name"]
                    for item in tool_results
                    if item["tool_name"] not in tools
                }
            )
        )

        return AgentRunResult(
            content=content,
            turns=turns,
            tool_results=tool_results,
            wall_seconds=elapsed,
            requested_tools=tools,
            unexpected_tools=unexpected,
            stdout_chars=len(completed.stdout),
            stderr=completed.stderr,
        )
