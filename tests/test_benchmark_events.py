"""Tests for the opt-in benchmark tool event log."""

import json
import os
import stat
import sys
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from developer_toolkit.benchmark_events import ENV_VAR, ToolEventLog, observe


def read_events(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_disabled_by_default(monkeypatch):
    monkeypatch.delenv(ENV_VAR, raising=False)

    assert ToolEventLog.from_env() is None
    assert observe(None, "tool", {}, lambda: "ok") == "ok"


def test_records_success_with_private_permissions(tmp_path):
    path = tmp_path / "events.jsonl"
    log = ToolEventLog(path)

    assert observe(log, "search_code", {"query_chars": 4}, lambda: "abcdef") == "abcdef"

    [event] = read_events(path)

    assert event["tool"] == "search_code"
    assert event["success"] is True
    assert event["output_chars"] == 6
    assert event["arguments"] == {"query_chars": 4}
    assert event["elapsed_seconds"] >= 0
    assert "index" not in event
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_records_failure_and_reraises(tmp_path):
    path = tmp_path / "events.jsonl"

    def fail():
        raise ValueError("secret detail")

    with pytest.raises(ValueError):
        observe(ToolEventLog(path), "extract_source", {}, fail)

    [event] = read_events(path)

    assert event["success"] is False
    assert event["error_type"] == "ValueError"
    assert "secret detail" not in path.read_text()


def test_index_build_detection(tmp_path):
    path = tmp_path / "events.jsonl"
    log = ToolEventLog(path)
    states = iter(
        [
            {"ready": False, "generation": 0},
            {
                "ready": True,
                "generation": 1,
                "model_digest": "abc",
                "statistics": {"cache_hits": 5, "cache_misses": 0},
            },
            {"ready": True, "generation": 1, "statistics": {"cache_hits": 5}},
            {"ready": True, "generation": 1, "statistics": {"cache_hits": 5}},
        ]
    )

    def status():
        return next(states)

    observe(log, "semantic_search", {}, lambda: "first", status)
    observe(log, "semantic_search", {}, lambda: "second", status)

    first, second = read_events(path)

    assert first["index"]["built_during_call"] is True
    assert first["index"]["statistics"]["cache_misses"] == 0
    assert first["index"]["model_digest"] == "abc"
    assert second["index"]["built_during_call"] is False
    assert second["index"]["statistics"] is None


@pytest.mark.parametrize("value", ["relative.jsonl", "/nonexistent-dir/x.jsonl"])
def test_invalid_paths(value):
    with pytest.raises(ValueError):
        ToolEventLog(value)


def test_symlinked_log_not_followed(tmp_path, capsys):
    target = tmp_path / "target.txt"
    target.write_text("")
    link = tmp_path / "events.jsonl"
    link.symlink_to(target)

    assert observe(ToolEventLog(link), "tool", {}, lambda: "ok") == "ok"
    assert target.read_text() == ""
    assert "unavailable" in capsys.readouterr().err


@pytest.mark.asyncio
async def test_mcp_server_writes_events_without_raw_arguments(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "main.py").write_text("print('hello')\n")
    log_path = tmp_path / "events.jsonl"
    source = Path(__file__).resolve().parents[1] / "src"

    parameters = StdioServerParameters(
        command=sys.executable,
        args=["-m", "developer_toolkit.server"],
        env={
            **os.environ,
            "PYTHONPATH": str(source),
            "DEVTOOLKIT_WORKSPACE": str(workspace),
            ENV_VAR: str(log_path),
        },
    )

    async with (
        stdio_client(parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        await session.call_tool("search_code", arguments={"query": "UNIQUEQUERY"})
        await session.call_tool("extract_source", arguments={"file": "main.py"})
        failed = await session.call_tool(
            "extract_source", arguments={"file": "../x.py"}
        )
        assert failed.isError

    events = read_events(log_path)
    text = log_path.read_text()

    assert [event.get("tool") for event in events] == [
        None,
        "search_code",
        "extract_source",
        "extract_source",
    ]
    assert events[0]["event"] == "server_start"
    assert events[1]["arguments"]["query_chars"] == len("UNIQUEQUERY")
    assert [event.get("success") for event in events[1:]] == [True, True, False]
    assert "UNIQUEQUERY" not in text
    assert "main.py" not in text
    assert "hello" not in text
    assert stat.S_IMODE(log_path.stat().st_mode) == 0o600
