"""Isolated telemetry collection for agent benchmarks."""

from __future__ import annotations

import json
import math
import shutil
import sqlite3
import tempfile
import tomllib
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path


class TelemetryError(RuntimeError):
    """Telemetry initialization or validation failed."""


@dataclass(frozen=True)
class IsolatedEnvironment:
    home: Path
    config_path: Path
    telemetry_path: Path

    def environment(self) -> dict[str, str]:
        return {
            "OPENJARVIS_HOME": str(self.home),
            "OPENJARVIS_CONFIG": str(self.config_path),
        }


@contextmanager
def isolated_environment(
    original_home: Path,
) -> Iterator[IsolatedEnvironment]:
    original_home = original_home.expanduser().resolve()

    original_config = original_home / "config.toml"
    original_mcp = original_home / "developer-toolkit-mcp.json"

    if not original_config.is_file():
        raise TelemetryError("Original config not found")

    if not original_mcp.is_file():
        raise TelemetryError("MCP configuration not found")

    source = original_config.read_text(encoding="utf-8")
    parsed = tomllib.loads(source)

    if "telemetry" in parsed:
        raise TelemetryError("Existing telemetry section requires explicit handling")

    with tempfile.TemporaryDirectory(prefix="devtoolkit-benchmark-") as directory:
        home = Path(directory)
        config_path = home / "config.toml"
        telemetry_path = home / "telemetry.db"

        mcp_path = home / original_mcp.name

        shutil.copyfile(original_mcp, mcp_path)
        mcp_path.chmod(0o600)

        source += (
            "\n\n[telemetry]\n"
            "enabled = true\n"
            f"db_path = {json.dumps(str(telemetry_path))}\n"
        )

        tomllib.loads(source)

        config_path.write_text(source, encoding="utf-8")
        config_path.chmod(0o600)

        yield IsolatedEnvironment(
            home=home,
            config_path=config_path,
            telemetry_path=telemetry_path,
        )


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
