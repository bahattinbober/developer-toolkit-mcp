"""Tests for isolated benchmark orchestration."""

import json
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
from benchmarks.agent.tool_probe import ToolProbeError, ToolProbeResult


@pytest.fixture
def runner(tmp_path):
    return AgentRunner(RunnerConfig(openjarvis_root=tmp_path))


@pytest.fixture
def original_home(tmp_path):
    home = tmp_path / "original"
    home.mkdir()

    (home / "config.toml").write_text(
        '[tools.mcp]\nenabled = true\nservers = "developer-toolkit-mcp.json"\n'
    )
    (home / "developer-toolkit-mcp.json").write_text(
        json.dumps([{"name": "developer-toolkit", "command": "/bin/true"}])
    )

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


TOOLS = ("generate_uuid",)


class FakeProber:
    def __init__(self, error=None):
        self.error = error
        self.environments = []

    def __call__(self, root, environment):
        self.environments.append(environment)

        if self.error:
            raise ToolProbeError(self.error)

        return ToolProbeResult(
            tools=environment.tools,
            openai_tools=[],
            effective_config={},
            schema_sha256="digest",
        )


def run(runner, original_home, prober=None, task="test task"):
    return run_experiment(
        runner,
        task=task,
        tools=TOOLS,
        original_home=original_home,
        prober=prober or FakeProber(),
    )


def test_successful_experiment(runner, original_home, agent_result, records):
    prober = FakeProber()

    with (
        patch.object(runner, "run", return_value=agent_result) as run_mock,
        patch(
            "benchmarks.agent.experiment.read_telemetry",
            return_value=records,
        ) as read_mock,
    ):
        result = run(runner, original_home, prober)

    assert result.ok
    assert result.status == "completed"
    assert result.task == "test task"
    assert result.agent == agent_result
    assert result.probe.schema_sha256 == "digest"
    assert result.telemetry.total_tokens == 240
    assert result.telemetry.inference_count == 2
    assert result.inference_count_matches_turns
    assert result.inference_records == records

    environment = run_mock.call_args.kwargs["environment"]
    home = Path(environment["OPENJARVIS_HOME"])

    assert Path(environment["OPENJARVIS_CONFIG"]) == home / "config.toml"
    assert environment["DEVTOOLKIT_TOOL_EVENT_LOG"] == str(home / "tool-events.jsonl")
    assert prober.environments[0].home == home
    assert prober.environments[0].tools == TOOLS
    assert read_mock.call_args.args[0] == home / "telemetry.db"
    assert read_mock.call_args.kwargs["expected_model"] == runner.config.model
    assert not home.exists()


def test_inference_count_mismatch(runner, original_home, agent_result, records):
    with (
        patch.object(runner, "run", return_value=agent_result),
        patch(
            "benchmarks.agent.experiment.read_telemetry",
            return_value=records[:1],
        ),
    ):
        result = run(runner, original_home)

    assert result.ok
    assert result.inference_count_matches_turns is False


def test_unexpected_tool_recorded(runner, original_home, agent_result, records):
    from dataclasses import replace

    invalid = replace(agent_result, unexpected_tools=("shell_exec",))

    with (
        patch.object(runner, "run", return_value=invalid),
        patch(
            "benchmarks.agent.experiment.read_telemetry",
            return_value=records,
        ),
    ):
        result = run(runner, original_home)

    assert not result.ok
    assert result.status == "unexpected_tools"
    assert "shell_exec" in result.error
    assert result.agent == invalid
    assert result.telemetry is not None


def test_probe_failure_prevents_run(runner, original_home):
    with patch.object(runner, "run") as run_mock:
        result = run(runner, original_home, FakeProber("missing tools"))

    run_mock.assert_not_called()
    assert result.status == "probe_failed"
    assert "missing tools" in result.error


def test_runner_failure_recorded_with_partial_telemetry(
    runner,
    original_home,
    records,
):
    error = AgentRunnerError(
        "Agent execution timed out",
        kind="timeout",
        stdout="partial",
        stderr="diagnostic",
        wall_seconds=300.0,
    )

    with (
        patch.object(runner, "run", side_effect=error) as run_mock,
        patch(
            "benchmarks.agent.experiment.read_telemetry",
            return_value=records[:1],
        ),
    ):
        result = run(runner, original_home)

    assert result.status == "timeout"
    assert result.agent is None
    assert result.telemetry.inference_count == 1
    assert result.inference_count_matches_turns is None
    assert result.diagnostics["stderr_tail"] == "diagnostic"
    assert result.diagnostics["stdout_tail"] == "partial"
    assert result.diagnostics["wall_seconds"] == 300.0

    environment = run_mock.call_args.kwargs["environment"]

    assert not Path(environment["OPENJARVIS_HOME"]).exists()


def test_telemetry_failure_recorded(runner, original_home, agent_result):
    with (
        patch.object(runner, "run", return_value=agent_result) as run_mock,
        patch(
            "benchmarks.agent.experiment.read_telemetry",
            side_effect=TelemetryError("missing telemetry"),
        ),
    ):
        result = run(runner, original_home)

    assert result.status == "telemetry_error"
    assert "missing telemetry" in result.error
    assert result.agent == agent_result

    environment = run_mock.call_args.kwargs["environment"]

    assert not Path(environment["OPENJARVIS_HOME"]).exists()


def test_tool_events_collected(runner, original_home, agent_result, records):
    def fake_run(task, tools, environment):
        Path(environment["DEVTOOLKIT_TOOL_EVENT_LOG"]).write_text(
            '{"tool": "generate_uuid", "elapsed_seconds": 0.1}\n'
        )
        return agent_result

    with (
        patch.object(runner, "run", side_effect=fake_run),
        patch(
            "benchmarks.agent.experiment.read_telemetry",
            return_value=records,
        ),
    ):
        result = run(runner, original_home)

    assert result.tool_events == [{"tool": "generate_uuid", "elapsed_seconds": 0.1}]


def test_configuration_error_raises(runner, original_home):
    (original_home / "config.toml").write_text("[skills]\nenabled = true\n")

    with pytest.raises(TelemetryError):
        run(runner, original_home)
