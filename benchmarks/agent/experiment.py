"""Run isolated agent benchmark experiments."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from benchmarks.agent.runner import (
    AgentRunner,
    AgentRunnerError,
    AgentRunResult,
)
from benchmarks.agent.telemetry import (
    InferenceRecord,
    IsolatedEnvironment,
    TelemetryError,
    TelemetrySummary,
    isolated_environment,
    read_telemetry,
    read_tool_events,
    read_tool_trace,
    summarize_telemetry,
)
from benchmarks.agent.tool_probe import (
    ToolProbeError,
    ToolProbeResult,
    probe_tools,
)

DIAGNOSTIC_CHARS = 4000

Prober = Callable[[Path, IsolatedEnvironment], ToolProbeResult]


@dataclass(frozen=True)
class ExperimentResult:
    """One attempted run. Failures are recorded, never discarded."""

    task: str
    tools: tuple[str, ...]
    status: str
    error: str | None = None
    agent: AgentRunResult | None = None
    probe: ToolProbeResult | None = None
    telemetry: TelemetrySummary | None = None
    inference_records: list[InferenceRecord] = field(default_factory=list)
    inference_count_matches_turns: bool | None = None
    tool_trace: list[dict[str, Any]] = field(default_factory=list)
    tool_events: list[dict[str, Any]] = field(default_factory=list)
    diagnostics: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status == "completed"


def _collect_artifacts(
    environment: IsolatedEnvironment,
    *,
    model: str,
    engine: str,
    context_window: int,
) -> tuple[list[InferenceRecord], TelemetrySummary | None, list, list, list[str]]:
    errors: list[str] = []
    records: list[InferenceRecord] = []
    summary = None
    trace: list = []
    events: list = []

    try:
        records = read_telemetry(
            environment.telemetry_path,
            expected_model=model,
            expected_engine=engine,
        )
        summary = summarize_telemetry(records, context_window=context_window)
    except TelemetryError as exc:
        errors.append(f"telemetry: {exc}")

    try:
        trace = read_tool_trace(environment.traces_path)
    except TelemetryError as exc:
        errors.append(f"traces: {exc}")

    try:
        events = read_tool_events(environment.event_log_path)
    except (TelemetryError, OSError, UnicodeError) as exc:
        errors.append(f"tool events: {exc}")

    return records, summary, trace, events, errors


def run_experiment(
    runner: AgentRunner,
    *,
    task: str,
    tools: tuple[str, ...],
    original_home: Path,
    prober: Prober | None = None,
) -> ExperimentResult:
    """Probe the isolated tool set, run the agent and collect all artifacts.

    Configuration errors raise. Run-level failures (probe mismatch, timeout,
    invalid response, unexpected tool calls, missing telemetry) are returned
    as results with a non-``completed`` status and whatever data exists.
    """
    probe_fn = prober or probe_tools

    with isolated_environment(
        original_home,
        tools,
        max_turns=runner.config.max_turns,
    ) as environment:
        try:
            probe = probe_fn(runner.root, environment)
        except ToolProbeError as exc:
            return ExperimentResult(
                task=task,
                tools=tools,
                status="probe_failed",
                error=str(exc),
            )

        agent = None
        status = "completed"
        error = None
        diagnostics: dict[str, Any] = {}

        try:
            agent = runner.run(task, tools, environment=environment.environment())
        except AgentRunnerError as exc:
            status = exc.kind
            error = str(exc)
            diagnostics = {
                "returncode": exc.returncode,
                "wall_seconds": exc.wall_seconds,
                "stdout_tail": exc.stdout[-DIAGNOSTIC_CHARS:],
                "stderr_tail": exc.stderr[-DIAGNOSTIC_CHARS:],
            }

        records, summary, trace, events, errors = _collect_artifacts(
            environment,
            model=runner.config.model,
            engine=runner.config.engine,
            context_window=runner.config.context_window,
        )

        if errors:
            diagnostics["artifact_errors"] = errors

        if agent is not None:
            diagnostics["stderr_tail"] = agent.stderr[-DIAGNOSTIC_CHARS:]

            if agent.unexpected_tools:
                status = "unexpected_tools"
                error = "Unexpected tool calls: " + ", ".join(agent.unexpected_tools)
            elif summary is None:
                status = "telemetry_error"
                error = "; ".join(errors)

        return ExperimentResult(
            task=task,
            tools=tools,
            status=status,
            error=error,
            agent=agent,
            probe=probe,
            telemetry=summary,
            inference_records=records,
            inference_count_matches_turns=(
                summary.inference_count == agent.turns
                if summary is not None and agent is not None
                else None
            ),
            tool_trace=trace,
            tool_events=events,
            diagnostics=diagnostics,
        )
