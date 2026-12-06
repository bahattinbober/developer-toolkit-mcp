"""Tests for isolated agent telemetry collection."""

import sqlite3
import tomllib
from contextlib import closing
from dataclasses import replace

import pytest

from benchmarks.agent.telemetry import (
    InferenceRecord,
    TelemetryError,
    isolated_environment,
    read_telemetry,
    summarize_telemetry,
)


@pytest.fixture
def original_home(tmp_path):
    home = tmp_path / "original"
    home.mkdir()

    (home / "config.toml").write_text('[intelligence]\ndefault_model = "qwen3.5:4b"\n')

    (home / "developer-toolkit-mcp.json").write_text("[]")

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
    with isolated_environment(original_home) as env:
        assert env.home != original_home
        assert env.config_path.is_file()
        assert not env.telemetry_path.exists()

        config = tomllib.loads(env.config_path.read_text())

        assert config["telemetry"]["enabled"] is True
        assert config["telemetry"]["db_path"] == str(env.telemetry_path)

        assert config["intelligence"]["default_model"] == "qwen3.5:4b"

        assert (env.home / "developer-toolkit-mcp.json").read_text() == "[]"

        assert env.environment() == {
            "OPENJARVIS_HOME": str(env.home),
            "OPENJARVIS_CONFIG": str(env.config_path),
        }


def test_original_files_unchanged(original_home):
    before = {p.name: p.read_bytes() for p in original_home.iterdir()}

    with isolated_environment(original_home):
        pass

    after = {p.name: p.read_bytes() for p in original_home.iterdir()}

    assert before == after


def test_cleanup(original_home):
    with isolated_environment(original_home) as env:
        directory = env.home
        assert directory.exists()

    assert not directory.exists()


def test_cleanup_on_exception(original_home):
    with (
        pytest.raises(RuntimeError, match="test failure"),
        isolated_environment(original_home) as env,
    ):
        directory = env.home
        raise RuntimeError("test failure")

    assert not directory.exists()


def test_unique_environments(original_home):
    with (
        isolated_environment(original_home) as first,
        isolated_environment(original_home) as second,
    ):
        assert first.home != second.home
        assert first.telemetry_path != second.telemetry_path


def test_private_file_permissions(original_home):
    with isolated_environment(original_home) as env:
        assert env.config_path.stat().st_mode & 0o777 == 0o600

        mcp = env.home / "developer-toolkit-mcp.json"
        assert mcp.stat().st_mode & 0o777 == 0o600


def test_missing_config(original_home):
    (original_home / "config.toml").unlink()

    with (
        pytest.raises(TelemetryError, match="config not found"),
        isolated_environment(original_home),
    ):
        pass


def test_missing_mcp(original_home):
    (original_home / "developer-toolkit-mcp.json").unlink()

    with (
        pytest.raises(TelemetryError, match="MCP configuration"),
        isolated_environment(original_home),
    ):
        pass


def test_existing_telemetry_section(original_home):
    config = original_home / "config.toml"

    config.write_text(config.read_text() + "\n[telemetry]\nenabled = true\n")

    with (
        pytest.raises(TelemetryError, match="Existing telemetry"),
        isolated_environment(original_home),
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
