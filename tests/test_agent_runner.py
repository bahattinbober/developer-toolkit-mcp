"""Tests for the controlled agent benchmark runner."""

import json
import os
import subprocess
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from benchmarks.agent.runner import (
    EVENT_LOG_ENV,
    AgentRunner,
    AgentRunnerError,
    RunnerConfig,
    run_process,
)


@pytest.fixture
def runner(tmp_path):
    return AgentRunner(RunnerConfig(openjarvis_root=tmp_path))


def valid_payload():
    return {
        "content": "test response",
        "turns": 2,
        "tool_results": [
            {
                "tool_name": "generate_uuid",
                "content": "test output",
                "success": True,
            }
        ],
    }


def completed(payload=None, returncode=0, stderr=""):
    return subprocess.CompletedProcess(
        args=[],
        returncode=returncode,
        stdout=json.dumps(valid_payload() if payload is None else payload),
        stderr=stderr,
    )


def test_missing_directory(tmp_path):
    with pytest.raises(AgentRunnerError):
        AgentRunner(RunnerConfig(openjarvis_root=tmp_path / "missing"))


@pytest.mark.parametrize(
    "options",
    [
        {"max_tokens": 0},
        {"max_tokens": -1},
        {"context_window": 512},
        {"timeout_seconds": 0},
        {"max_turns": 0},
    ],
)
def test_invalid_config(tmp_path, options):
    with pytest.raises(ValueError):
        AgentRunner(
            RunnerConfig(
                openjarvis_root=tmp_path,
                **options,
            )
        )


def test_command_configuration(runner):
    command = runner.build_command(
        "test task",
        ("generate_uuid", "calculate_hash"),
    )

    assert command[:5] == ["uv", "run", "--no-sync", "jarvis", "ask"]
    assert "--no-context" in command
    assert "--no-stream" in command
    assert "--json" in command
    assert command[command.index("-m") + 1] == "qwen3.5:4b"
    assert command[command.index("-t") + 1] == "0.0"
    assert command[command.index("--persona") + 1] == "none"
    assert command[command.index("--tools") + 1] == ("generate_uuid,calculate_hash")
    assert command[-2:] == ["--", "test task"]


@pytest.mark.parametrize("task", ["", " ", "\n"])
def test_empty_task(runner, task):
    with pytest.raises(ValueError):
        runner.build_command(task, ("generate_uuid",))


@pytest.mark.parametrize(
    "tools",
    [
        (),
        ("",),
        (" ",),
        ("a,b",),
        ("generate_uuid", "generate_uuid"),
    ],
)
def test_invalid_tools(runner, tools):
    with pytest.raises(ValueError):
        runner.build_command("test", tools)


def test_successful_run(runner):
    with patch(
        "benchmarks.agent.runner.run_process",
        return_value=completed(),
    ) as mock_run:
        result = runner.run("test", ("generate_uuid",))

    assert result.content == "test response"
    assert result.turns == 2
    assert result.tool_call_count == 1
    assert result.successful_tool_calls == 1
    assert result.tool_output_chars == 11
    assert result.unexpected_tools == ()
    assert result.wall_seconds >= 0
    assert result.stdout_chars > 0

    kwargs = mock_run.call_args.kwargs
    assert kwargs["cwd"] == runner.root
    assert kwargs["timeout"] == 300
    assert kwargs["env"]["JARVIS_NUM_CTX"] == "16384"


def test_virtual_env_removed(runner, monkeypatch):
    monkeypatch.setenv("VIRTUAL_ENV", "/foreign/venv")

    with patch(
        "benchmarks.agent.runner.run_process",
        return_value=completed(),
    ) as mock_run:
        runner.run("test", ("generate_uuid",))

    assert "VIRTUAL_ENV" not in (mock_run.call_args.kwargs["env"])


def test_unexpected_tool(runner):
    payload = valid_payload()
    payload["tool_results"][0]["tool_name"] = "shell_exec"

    with patch(
        "benchmarks.agent.runner.run_process",
        return_value=completed(payload),
    ):
        result = runner.run("test", ("generate_uuid",))

    assert result.unexpected_tools == ("shell_exec",)


def test_failed_tool(runner):
    payload = valid_payload()
    payload["tool_results"][0]["success"] = False

    with patch(
        "benchmarks.agent.runner.run_process",
        return_value=completed(payload),
    ):
        result = runner.run("test", ("generate_uuid",))

    assert result.tool_call_count == 1
    assert result.successful_tool_calls == 0


def test_no_tool_calls(runner):
    payload = valid_payload()
    payload["tool_results"] = []

    with patch(
        "benchmarks.agent.runner.run_process",
        return_value=completed(payload),
    ):
        result = runner.run("test", ("generate_uuid",))

    assert result.tool_call_count == 0
    assert result.successful_tool_calls == 0
    assert result.tool_output_chars == 0


def test_timeout(runner):
    with (
        patch(
            "benchmarks.agent.runner.run_process",
            side_effect=subprocess.TimeoutExpired(
                cmd="jarvis", timeout=300, output="partial", stderr="warn"
            ),
        ),
        pytest.raises(AgentRunnerError, match="timed out") as caught,
    ):
        runner.run("test", ("generate_uuid",))

    assert caught.value.kind == "timeout"
    assert caught.value.stdout == "partial"
    assert caught.value.stderr == "warn"
    assert caught.value.wall_seconds >= 0


def test_launch_failure(runner):
    with (
        patch(
            "benchmarks.agent.runner.run_process",
            side_effect=OSError("executable not found"),
        ),
        pytest.raises(AgentRunnerError, match="Could not launch"),
    ):
        runner.run("test", ("generate_uuid",))


def test_nonzero_exit(runner):
    with (
        patch(
            "benchmarks.agent.runner.run_process",
            return_value=completed(
                returncode=1,
                stderr="engine failure",
            ),
        ),
        pytest.raises(AgentRunnerError, match="engine failure"),
    ):
        runner.run("test", ("generate_uuid",))


def test_invalid_json(runner):
    process = completed()
    process.stdout = "not json"

    with (
        patch(
            "benchmarks.agent.runner.run_process",
            return_value=process,
        ),
        pytest.raises(AgentRunnerError, match="invalid JSON"),
    ):
        runner.run("test", ("generate_uuid",))


@pytest.mark.parametrize(
    "payload",
    [
        [],
        "response",
        {},
        {"content": 123, "turns": 2, "tool_results": []},
        {"content": "x", "turns": 0, "tool_results": []},
        {"content": "x", "turns": True, "tool_results": []},
        {"content": "x", "turns": 2, "tool_results": {}},
        {"content": "x", "turns": 2, "tool_results": [1]},
        {
            "content": "x",
            "turns": 2,
            "tool_results": [
                {
                    "tool_name": "generate_uuid",
                    "content": 123,
                    "success": True,
                }
            ],
        },
        {
            "content": "x",
            "turns": 2,
            "tool_results": [
                {
                    "tool_name": "generate_uuid",
                    "content": "x",
                    "success": "true",
                }
            ],
        },
    ],
)
def test_invalid_payload(runner, payload):
    with (
        patch(
            "benchmarks.agent.runner.run_process",
            return_value=completed(payload),
        ),
        pytest.raises(AgentRunnerError),
    ):
        runner.run("test", ("generate_uuid",))


def test_large_tool_output_preserved(runner):
    payload = valid_payload()
    payload["tool_results"][0]["content"] = "x" * 25000

    with patch(
        "benchmarks.agent.runner.run_process",
        return_value=completed(payload),
    ):
        result = runner.run("test", ("generate_uuid",))

    assert result.tool_output_chars == 25000
    assert len(result.tool_results[0]["content"]) == 25000


def test_isolated_environment_override(runner):
    environment = {
        "OPENJARVIS_HOME": "/tmp/isolated-home",
        "OPENJARVIS_CONFIG": "/tmp/isolated-home/config.toml",
    }

    with patch(
        "benchmarks.agent.runner.run_process",
        return_value=completed(),
    ) as run_mock:
        runner.run(
            "test",
            ("generate_uuid",),
            environment=environment,
        )

    env = run_mock.call_args.kwargs["env"]

    for key, value in environment.items():
        assert env[key] == value

    assert env["JARVIS_NUM_CTX"] == "16384"


def test_unsupported_environment_override(runner):
    with (
        patch(
            "benchmarks.agent.runner.run_process",
        ) as run_mock,
        pytest.raises(
            ValueError,
            match="Unsupported environment override",
        ),
    ):
        runner.run(
            "test",
            ("generate_uuid",),
            environment={"PATH": "/invalid"},
        )

    run_mock.assert_not_called()


def test_failure_diagnostics_preserved(runner):
    with (
        patch(
            "benchmarks.agent.runner.run_process",
            return_value=completed(returncode=2, stderr="boom"),
        ),
        pytest.raises(AgentRunnerError) as caught,
    ):
        runner.run("test", ("generate_uuid",))

    assert caught.value.kind == "nonzero_exit"
    assert caught.value.returncode == 2
    assert caught.value.stderr == "boom"


def test_invalid_response_diagnostics(runner):
    process = completed()
    process.stdout = "not json"

    with (
        patch("benchmarks.agent.runner.run_process", return_value=process),
        pytest.raises(AgentRunnerError) as caught,
    ):
        runner.run("test", ("generate_uuid",))

    assert caught.value.kind == "invalid_response"
    assert caught.value.stdout == "not json"


def test_event_log_environment(runner, monkeypatch):
    monkeypatch.setenv(EVENT_LOG_ENV, "/inherited/log.jsonl")

    with patch(
        "benchmarks.agent.runner.run_process",
        return_value=completed(),
    ) as mock_run:
        runner.run("test", ("generate_uuid",))

    assert EVENT_LOG_ENV not in mock_run.call_args.kwargs["env"]

    with patch(
        "benchmarks.agent.runner.run_process",
        return_value=completed(),
    ) as mock_run:
        runner.run(
            "test",
            ("generate_uuid",),
            environment={EVENT_LOG_ENV: "/isolated/log.jsonl"},
        )

    assert mock_run.call_args.kwargs["env"][EVENT_LOG_ENV] == "/isolated/log.jsonl"


def test_run_process_success(tmp_path):
    result = run_process(
        ["sh", "-c", "echo out; echo err >&2"],
        cwd=tmp_path,
        env={"PATH": "/usr/bin:/bin"},
        timeout=10,
    )

    assert result.returncode == 0
    assert result.stdout == "out\n"
    assert result.stderr == "err\n"


def test_run_process_kills_process_group(tmp_path):
    marker = tmp_path / "child.pid"
    script = f"sleep 30 & echo $! > {marker}; echo started; wait"

    with pytest.raises(subprocess.TimeoutExpired) as caught:
        run_process(
            ["sh", "-c", script],
            cwd=tmp_path,
            env={"PATH": "/usr/bin:/bin"},
            timeout=3,
        )

    assert "started" in caught.value.output

    child = int(marker.read_text())

    # The killed child is reparented to init and may briefly remain a zombie
    # (terminated, not yet reaped), for which os.kill(pid, 0) still succeeds.
    # Require it to be terminated (gone or zombie) within a bounded time.
    assert _terminated_within(child, seconds=5.0)


def _terminated_within(pid: int, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        try:
            state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
        except (FileNotFoundError, IndexError):
            return True
        if state == "Z":
            return True
        time.sleep(0.05)
    return False
