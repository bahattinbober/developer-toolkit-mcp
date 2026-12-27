"""Tests for isolated agent telemetry collection."""

import json
import sqlite3
import tomllib
from contextlib import closing
from dataclasses import replace

import pytest

from benchmarks.agent.telemetry import (
    InferenceRecord,
    TelemetryError,
    build_benchmark_config,
    build_benchmark_mcp_config,
    isolated_environment,
    read_telemetry,
    read_tool_events,
    read_tool_trace,
    summarize_telemetry,
)

CONFIG = """[intelligence]
default_model = "qwen3.5:4b"

[agent]
default_agent = "orchestrator"

[tools.mcp]
enabled = true
servers = "developer-toolkit-mcp.json"
"""

SERVER = {
    "name": "developer-toolkit",
    "command": "/usr/bin/env",
    "args": ["DEVTOOLKIT_WORKSPACE=/workspace", "/bin/bash", "run_mcp.sh"],
    "include_tools": ["generate_uuid", "extract_source"],
}

TOOLS = ("search_code", "extract_source")


@pytest.fixture
def original_home(tmp_path):
    home = tmp_path / "original"
    home.mkdir()

    (home / "config.toml").write_text(CONFIG)
    (home / "developer-toolkit-mcp.json").write_text(json.dumps([SERVER]))

    return home


@pytest.fixture
def record():
    return InferenceRecord(
        id=1,
        model_id="qwen3.5:4b",
        engine="ollama",
        prompt_tokens=427,
        prompt_tokens_evaluated=400,
        completion_tokens=15,
        total_tokens=442,
        latency_seconds=0.5,
        token_counting_version=2,
    )


def create_database(path, records):
    with closing(sqlite3.connect(path)) as conn:
        conn.execute("""
            CREATE TABLE telemetry (
                id INTEGER PRIMARY KEY,
                model_id TEXT,
                engine TEXT,
                prompt_tokens INTEGER,
                prompt_tokens_evaluated INTEGER,
                completion_tokens INTEGER,
                total_tokens INTEGER,
                latency_seconds REAL,
                token_counting_version INTEGER
            )
        """)

        for r in records:
            conn.execute(
                "INSERT INTO telemetry VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    r.id,
                    r.model_id,
                    r.engine,
                    r.prompt_tokens,
                    r.prompt_tokens_evaluated,
                    r.completion_tokens,
                    r.total_tokens,
                    r.latency_seconds,
                    r.token_counting_version,
                ),
            )

        conn.commit()

    return path


def test_isolated_environment(original_home):
    with isolated_environment(original_home, TOOLS) as env:
        assert env.home != original_home
        assert env.config_path.is_file()
        assert not env.telemetry_path.exists()
        assert env.tools == TOOLS
        assert env.max_turns == 10

        config = tomllib.loads(env.config_path.read_text())

        assert config["telemetry"]["enabled"] is True
        assert config["telemetry"]["db_path"] == str(env.telemetry_path)
        assert config["traces"]["db_path"] == str(env.traces_path)
        assert config["skills"]["enabled"] is False
        assert config["agent"]["max_turns"] == 10
        assert config["agent"]["default_agent"] == "orchestrator"
        assert config["intelligence"]["default_model"] == "qwen3.5:4b"

        [server] = json.loads(env.mcp_config_path.read_text())

        assert server["include_tools"] == list(TOOLS)
        assert server["args"] == SERVER["args"]

        assert env.probe_environment() == {
            "OPENJARVIS_HOME": str(env.home),
            "OPENJARVIS_CONFIG": str(env.config_path),
        }
        assert env.environment() == {
            "OPENJARVIS_HOME": str(env.home),
            "OPENJARVIS_CONFIG": str(env.config_path),
            "DEVTOOLKIT_TOOL_EVENT_LOG": str(env.event_log_path),
        }


def test_original_files_unchanged(original_home):
    before = {p.name: p.read_bytes() for p in original_home.iterdir()}

    with isolated_environment(original_home, TOOLS):
        pass

    after = {p.name: p.read_bytes() for p in original_home.iterdir()}

    assert before == after


def test_cleanup(original_home):
    with isolated_environment(original_home, TOOLS) as env:
        directory = env.home
        assert directory.exists()

    assert not directory.exists()


def test_cleanup_on_exception(original_home):
    with (
        pytest.raises(RuntimeError, match="test failure"),
        isolated_environment(original_home, TOOLS) as env,
    ):
        directory = env.home
        raise RuntimeError("test failure")

    assert not directory.exists()


def test_unique_environments(original_home):
    with (
        isolated_environment(original_home, TOOLS) as first,
        isolated_environment(original_home, TOOLS) as second,
    ):
        assert first.home != second.home
        assert first.telemetry_path != second.telemetry_path


def test_private_file_permissions(original_home):
    with isolated_environment(original_home, TOOLS) as env:
        assert env.config_path.stat().st_mode & 0o777 == 0o600

        mcp = env.home / "developer-toolkit-mcp.json"
        assert mcp.stat().st_mode & 0o777 == 0o600


def test_missing_config(original_home):
    (original_home / "config.toml").unlink()

    with (
        pytest.raises(TelemetryError, match="config not found"),
        isolated_environment(original_home, TOOLS),
    ):
        pass


def test_missing_mcp(original_home):
    (original_home / "developer-toolkit-mcp.json").unlink()

    with (
        pytest.raises(TelemetryError, match="MCP configuration"),
        isolated_environment(original_home, TOOLS),
    ):
        pass


def test_existing_telemetry_section(original_home):
    config = original_home / "config.toml"

    config.write_text(config.read_text() + "\n[telemetry]\nenabled = true\n")

    with (
        pytest.raises(TelemetryError, match="Existing telemetry"),
        isolated_environment(original_home, TOOLS),
    ):
        pass


def test_read_valid_records(tmp_path, record):
    second = replace(record, id=2)

    path = create_database(
        tmp_path / "telemetry.db",
        [second, record],
    )

    result = read_telemetry(
        path,
        expected_model="qwen3.5:4b",
    )

    assert result == [record, second]


def test_missing_database(tmp_path):
    path = tmp_path / "missing.db"

    with pytest.raises(TelemetryError, match="not found"):
        read_telemetry(
            path,
            expected_model="qwen3.5:4b",
        )

    assert not path.exists()


def test_empty_database(tmp_path):
    path = create_database(
        tmp_path / "telemetry.db",
        [],
    )

    with pytest.raises(TelemetryError, match="No inference"):
        read_telemetry(
            path,
            expected_model="qwen3.5:4b",
        )


def test_invalid_database(tmp_path):
    path = tmp_path / "telemetry.db"
    path.write_text("not a database")

    with pytest.raises(TelemetryError, match="Could not read"):
        read_telemetry(
            path,
            expected_model="qwen3.5:4b",
        )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"model_id": "other-model"}, "Unexpected model"),
        ({"engine": "other-engine"}, "Unexpected engine"),
        ({"token_counting_version": 1}, "Unexpected token"),
        ({"token_counting_version": None}, "Unexpected token"),
        ({"prompt_tokens": -1}, "Invalid token counts"),
        ({"prompt_tokens_evaluated": -1}, "Invalid token counts"),
        ({"completion_tokens": -1}, "Invalid token counts"),
        ({"total_tokens": -1}, "Invalid token counts"),
        ({"prompt_tokens": 1.5}, "Invalid token counts"),
        ({"prompt_tokens": None}, "Invalid token counts"),
        ({"total_tokens": 999}, "Inconsistent token total"),
        ({"latency_seconds": -1}, "Invalid inference latency"),
        ({"latency_seconds": float("inf")}, "Invalid inference latency"),
        ({"latency_seconds": None}, "Invalid inference latency"),
    ],
)
def test_invalid_records(
    tmp_path,
    record,
    changes,
    message,
):
    path = create_database(
        tmp_path / "telemetry.db",
        [replace(record, **changes)],
    )

    with pytest.raises(TelemetryError, match=message):
        read_telemetry(
            path,
            expected_model="qwen3.5:4b",
        )


def test_read_does_not_modify_database(tmp_path, record):
    path = create_database(
        tmp_path / "telemetry.db",
        [record],
    )

    before = path.read_bytes()

    read_telemetry(
        path,
        expected_model="qwen3.5:4b",
    )

    assert path.read_bytes() == before


def test_summary(record):
    second = replace(
        record,
        id=2,
        prompt_tokens=500,
        prompt_tokens_evaluated=450,
        completion_tokens=30,
        total_tokens=530,
        latency_seconds=0.75,
    )

    summary = summarize_telemetry(
        [record, second],
        context_window=1000,
    )

    assert summary.inference_count == 2
    assert summary.prompt_tokens == 927
    assert summary.prompt_tokens_evaluated == 850
    assert summary.completion_tokens == 45
    assert summary.total_tokens == 972
    assert summary.inference_seconds == 1.25
    assert summary.max_prompt_tokens == 500
    assert summary.max_evaluated_prompt_tokens == 450
    assert summary.reported_context_overflow_count == 0
    assert summary.peak_reported_context_ratio == 0.5
    assert summary.token_counting_version == 2


def test_reported_context_overflow(record):
    summary = summarize_telemetry(
        [record],
        context_window=400,
    )

    assert summary.reported_context_overflow_count == 1
    assert summary.peak_reported_context_ratio > 1


def test_exact_context_boundary(record):
    summary = summarize_telemetry(
        [record],
        context_window=427,
    )

    assert summary.reported_context_overflow_count == 0
    assert summary.peak_reported_context_ratio == 1


def test_empty_summary():
    with pytest.raises(TelemetryError, match="No inference"):
        summarize_telemetry([])


@pytest.mark.parametrize("window", [0, -1])
def test_invalid_context_window(record, window):
    with pytest.raises(ValueError, match="positive"):
        summarize_telemetry(
            [record],
            context_window=window,
        )


def test_mixed_token_versions(record):
    second = replace(
        record,
        id=2,
        token_counting_version=1,
    )

    with pytest.raises(TelemetryError, match="Mixed"):
        summarize_telemetry([record, second])


def build_config(source, tmp_path, **kwargs):
    return build_benchmark_config(
        source,
        telemetry_path=tmp_path / "telemetry.db",
        traces_path=tmp_path / "traces.db",
        **kwargs,
    )


def test_config_without_agent_section(tmp_path):
    source = CONFIG.replace('[agent]\ndefault_agent = "orchestrator"\n', "")

    config = tomllib.loads(build_config(source, tmp_path))

    assert config["agent"]["max_turns"] == 10


def test_config_with_matching_max_turns(tmp_path):
    source = CONFIG.replace("[agent]\n", "[agent]\nmax_turns = 10\n")

    config = tomllib.loads(build_config(source, tmp_path))

    assert config["agent"]["max_turns"] == 10


def test_config_with_disabled_skills(tmp_path):
    config = tomllib.loads(
        build_config(CONFIG + "\n[skills]\nenabled = false\n", tmp_path)
    )

    assert config["skills"]["enabled"] is False


@pytest.mark.parametrize(
    ("source", "message"),
    [
        (CONFIG.replace("[agent]\n", "[agent]\nmax_turns = 5\n"), "max_turns"),
        (CONFIG + "\n[skills]\nenabled = true\n", "skills"),
        (CONFIG + '\n[skills]\nskills_dir = "/x"\n', "skills"),
        (CONFIG + "\n[traces]\nenabled = true\n", "traces"),
        (CONFIG.replace("enabled = true", "enabled = false"), "tools.mcp"),
        (
            CONFIG.replace('"developer-toolkit-mcp.json"', '"/abs/other.json"'),
            "tools.mcp",
        ),
        ("not = [valid", "TOML"),
    ],
)
def test_conflicting_config_rejected(tmp_path, source, message):
    with pytest.raises(TelemetryError, match=message):
        build_config(source, tmp_path)


def test_mcp_include_tools_rewritten():
    server = {**SERVER, "exclude_tools": ["calculate_hash"]}

    [result] = json.loads(build_benchmark_mcp_config(json.dumps(server), TOOLS))

    assert result["include_tools"] == ["search_code", "extract_source"]
    assert result["exclude_tools"] == ["calculate_hash"]


@pytest.mark.parametrize(
    ("servers", "tools", "message"),
    [
        ([], TOOLS, "Exactly one"),
        ([SERVER, SERVER], TOOLS, "Exactly one"),
        ([{**SERVER, "name": "other"}], TOOLS, "Unexpected MCP server"),
        ([{**SERVER, "url": "http://remote"}], TOOLS, "Remote"),
        ([{**SERVER, "command": ""}], TOOLS, "command"),
        ([{**SERVER, "exclude_tools": ["search_code"]}], TOOLS, "conflicts"),
        ([SERVER], ("search_code", "search_code"), "Duplicate"),
        ([SERVER], (), "Explicit tools"),
        ([SERVER], ("bad,name",), "Invalid tool"),
    ],
)
def test_invalid_mcp_config_rejected(servers, tools, message):
    with pytest.raises(TelemetryError, match=message):
        build_benchmark_mcp_config(json.dumps(servers), tools)


def test_invalid_mcp_json_rejected():
    with pytest.raises(TelemetryError, match="valid JSON"):
        build_benchmark_mcp_config("{", TOOLS)


def create_trace_database(path, steps):
    with closing(sqlite3.connect(path)) as conn:
        conn.execute(
            """
            CREATE TABLE trace_steps (
                id INTEGER PRIMARY KEY,
                trace_id TEXT,
                step_index INTEGER,
                step_type TEXT,
                timestamp REAL,
                duration_seconds REAL,
                input TEXT,
                output TEXT,
                metadata TEXT
            )
            """
        )

        for index, (step_type, data_in, data_out) in enumerate(steps):
            conn.execute(
                "INSERT INTO trace_steps VALUES (NULL, 't', ?, ?, 0, 0.5, ?, ?, '{}')",
                (index, step_type, json.dumps(data_in), json.dumps(data_out)),
            )

        conn.commit()


def test_read_tool_trace_summarizes_arguments(tmp_path):
    path = tmp_path / "traces.db"
    create_trace_database(
        path,
        [
            ("generate", {"model": "m"}, {"content": "x"}),
            (
                "tool_call",
                {
                    "tool": "search_code",
                    "arguments": {
                        "query": "secret text",
                        "path": "src/pkg",
                        "max_results": 5,
                        "case_sensitive": False,
                        "extra": ["a"],
                    },
                },
                {"success": True, "result": "source code here"},
            ),
        ],
    )

    [step] = read_tool_trace(path)

    assert step["tool"] == "search_code"
    assert step["arguments"] == {
        "case_sensitive": False,
        "extra_type": "list",
        "max_results": 5,
        "path": "src/pkg",
        "query_chars": 11,
    }
    assert step["success"] is True
    assert step["result_chars"] == 16
    assert step["duration_seconds"] == 0.5


def test_read_tool_trace_missing(tmp_path):
    assert read_tool_trace(tmp_path / "missing.db") == []


def test_read_tool_events(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text('{"tool": "a"}\nnot json\n')

    assert read_tool_events(path) == [{"tool": "a"}, {"invalid_line_chars": 8}]
    assert read_tool_events(tmp_path / "missing.jsonl") == []
