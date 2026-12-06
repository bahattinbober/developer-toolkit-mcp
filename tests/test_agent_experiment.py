"""Tests for isolated benchmark orchestration."""

from pathlib import Path
from unittest.mock import patch

import pytest

from benchmarks.agent.experiment import run_experiment
from benchmarks.agent.runner import (
    AgentRunner,
    AgentRunnerError,
    AgentRunResult,
    RunnerConfig,
)
from benchmarks.agent.telemetry import (
    InferenceRecord,
    TelemetryError,
)


@pytest.fixture
def runner(tmp_path):
    return AgentRunner(RunnerConfig(openjarvis_root=tmp_path))


@pytest.fixture
def original_home(tmp_path):
    home = tmp_path / "original"
    home.mkdir()

    (home / "config.toml").write_text("")
    (home / "developer-toolkit-mcp.json").write_text("[]")

    return home


@pytest.fixture
def agent_result():
    return AgentRunResult(
        content="test response",
        turns=2,
        tool_results=[
            {
                "tool_name": "generate_uuid",
                "content": "test output",
                "success": True,
            }
        ],
        wall_seconds=1.5,
        requested_tools=("generate_uuid",),
        unexpected_tools=(),
        stdout_chars=100,
        stderr="",
    )


@pytest.fixture
def records():
    return [
        InferenceRecord(
            id=i,
            model_id="qwen3.5:4b",
            engine="ollama",
            prompt_tokens=100,
            prompt_tokens_evaluated=90,
            completion_tokens=20,
            total_tokens=120,
            latency_seconds=0.25,
            token_counting_version=2,
        )
        for i in (1, 2)
    ]


def test_successful_experiment(
    runner,
    original_home,
    agent_result,
    records,
):
    with (
        patch.object(
            runner,
            "run",
            return_value=agent_result,
        ) as run_mock,
        patch(
            "benchmarks.agent.experiment.read_telemetry",
            return_value=records,
        ) as read_mock,
    ):
        result = run_experiment(
            runner,
            task="test task",
            tools=("generate_uuid",),
            original_home=original_home,
        )

    assert result.task == "test task"
    assert result.agent == agent_result
    assert result.telemetry.total_tokens == 240
    assert result.telemetry.inference_count == 2
    assert result.inference_count_matches_turns
    assert result.inference_records == records

    environment = run_mock.call_args.kwargs["environment"]

    home = Path(environment["OPENJARVIS_HOME"])
    config = Path(environment["OPENJARVIS_CONFIG"])

    assert config == home / "config.toml"

    assert read_mock.call_args.args[0] == home / "telemetry.db"

    assert read_mock.call_args.kwargs["expected_model"] == runner.config.model

    assert not home.exists()


def test_inference_count_mismatch(
    runner,
    original_home,
    agent_result,
    records,
):
    with (
        patch.object(
            runner,
            "run",
            return_value=agent_result,
        ),
        patch(
            "benchmarks.agent.experiment.read_telemetry",
            return_value=records[:1],
        ),
    ):
        result = run_experiment(
            runner,
            task="test task",
            tools=("generate_uuid",),
            original_home=original_home,
        )

    assert not result.inference_count_matches_turns


def test_unexpected_tool_rejected(
    runner,
    original_home,
    agent_result,
):
    from dataclasses import replace

    invalid = replace(
        agent_result,
        unexpected_tools=("shell_exec",),
    )

    with (
        patch.object(
            runner,
            "run",
            return_value=invalid,
        ),
        patch(
            "benchmarks.agent.experiment.read_telemetry",
        ) as read_mock,
        pytest.raises(
            AgentRunnerError,
            match="Unexpected tool calls",
        ),
    ):
        run_experiment(
            runner,
            task="test task",
            tools=("generate_uuid",),
            original_home=original_home,
        )

    read_mock.assert_not_called()


def test_cleanup_on_runner_failure(
    runner,
    original_home,
):
    with (
        patch.object(
            runner,
            "run",
            side_effect=AgentRunnerError("runner failure"),
        ) as run_mock,
        pytest.raises(
            AgentRunnerError,
            match="runner failure",
        ),
    ):
        run_experiment(
            runner,
            task="test task",
            tools=("generate_uuid",),
            original_home=original_home,
        )

    environment = run_mock.call_args.kwargs["environment"]

    assert not Path(environment["OPENJARVIS_HOME"]).exists()


def test_cleanup_on_telemetry_failure(
    runner,
    original_home,
    agent_result,
):
    with (
        patch.object(
            runner,
            "run",
            return_value=agent_result,
        ) as run_mock,
        patch(
            "benchmarks.agent.experiment.read_telemetry",
            side_effect=TelemetryError("missing telemetry"),
        ),
        pytest.raises(
            TelemetryError,
            match="missing telemetry",
        ),
    ):
        run_experiment(
            runner,
            task="test task",
            tools=("generate_uuid",),
            original_home=original_home,
        )

    environment = run_mock.call_args.kwargs["environment"]

    assert not Path(environment["OPENJARVIS_HOME"]).exists()
