"""Run isolated agent benchmark experiments."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from benchmarks.agent.runner import (
    AgentRunner,
    AgentRunnerError,
    AgentRunResult,
)
from benchmarks.agent.telemetry import (
    InferenceRecord,
    TelemetrySummary,
    isolated_environment,
    read_telemetry,
    summarize_telemetry,
)


@dataclass(frozen=True)
class ExperimentResult:
    task: str
    agent: AgentRunResult
    telemetry: TelemetrySummary
    inference_records: list[InferenceRecord]
    inference_count_matches_turns: bool


def run_experiment(
    runner: AgentRunner,
    *,
    task: str,
    tools: tuple[str, ...],
    original_home: Path,
) -> ExperimentResult:
    with isolated_environment(original_home) as environment:
        result = runner.run(
            task,
            tools,
            environment=environment.environment(),
        )

        if result.unexpected_tools:
            raise AgentRunnerError(
                "Unexpected tool calls: " + ", ".join(result.unexpected_tools)
            )

        records = read_telemetry(
            environment.telemetry_path,
            expected_model=runner.config.model,
            expected_engine=runner.config.engine,
        )

        summary = summarize_telemetry(
            records,
            context_window=runner.config.context_window,
        )

        return ExperimentResult(
            task=task,
            agent=result,
            telemetry=summary,
            inference_records=records,
            inference_count_matches_turns=(summary.inference_count == result.turns),
        )
