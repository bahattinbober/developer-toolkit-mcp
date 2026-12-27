"""Semantic retrieval and context integration tests."""

from unittest.mock import Mock, patch

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.engine import build_context
from developer_toolkit.context.formatter import (
    format_compact_context,
)

MODULE = "developer_toolkit.context.engine"


@pytest.fixture
def setup(tmp_path):
    (tmp_path / "hardware.py").write_text(
        "def detect_gpu():\n    return 'AMD Radeon'\n"
    )

    config = ToolkitConfig(workspace=tmp_path)

    engine = Mock()
    engine.workspace = tmp_path.resolve()
    engine.ready = True

    engine.status.return_value = {
        "generation": 1,
        "statistics": {
            "scanned_files": 1,
            "analyzed_files": 1,
            "skipped_files": 0,
            "parse_errors": 0,
            "read_errors": 0,
            "truncated": False,
        },
    }

    engine.select_candidates.return_value = {
        "workspace": str(tmp_path),
        "task": "Recognize Radeon hardware",
        "method": "semantic",
        "returned_candidates": 1,
        "candidates": [
            {
                "file": "hardware.py",
                "name": "detect_gpu",
                "qualified_name": "detect_gpu",
                "kind": "function",
                "line": 1,
                "end_line": 2,
                "parent": None,
                "is_async": False,
                "score": 999,
                "semantic_score": 0.9,
                "rank": 1,
                "reasons": ["semantic_similarity"],
            },
        ],
    }

    return config, engine


def test_semantic_context(setup):
    config, engine = setup

    result = build_context(
        config,
        "Recognize Radeon hardware",
        semantic_engine=engine,
        include_dependencies=False,
    )

    assert result["selection"]["method"] == "semantic"
    assert result["context"]["total_chunks"] == 1

    chunk = result["context"]["chunks"][0]

    assert chunk["symbol"] == "detect_gpu"
    assert "AMD Radeon" in chunk["content"]


def test_lexical_compatibility(setup):
    config, _ = setup

    result = build_context(
        config,
        "detect_gpu",
        include_dependencies=False,
    )

    assert result["selection"]["method"] == "lexical"
    assert result["context"]["total_chunks"] >= 1


def test_semantic_skips_lexical_scan(setup):
    config, engine = setup

    with patch(
        f"{MODULE}.select_candidates",
        side_effect=AssertionError("Lexical scan"),
    ):
        build_context(
            config,
            "Recognize Radeon hardware",
            semantic_engine=engine,
            include_dependencies=False,
        )


def test_workspace_mismatch(setup):
    config, engine = setup
    engine.workspace = config.workspace / "other"

    with pytest.raises(ValueError, match="workspace mismatch"):
        build_context(
            config,
            "gpu",
            semantic_engine=engine,
        )


def test_engine_not_ready(setup):
    config, engine = setup
    engine.ready = False

    with pytest.raises(RuntimeError, match="refreshed"):
        build_context(
            config,
            "gpu",
            semantic_engine=engine,
        )


def test_candidate_limit_forwarded(setup):
    config, engine = setup

    build_context(
        config,
        "gpu",
        candidate_limit=7,
        semantic_engine=engine,
        include_dependencies=False,
    )

    engine.select_candidates.assert_called_once_with(
        "gpu",
        limit=7,
        ranking="semantic",
    )


def test_ranking_forwarded(setup):
    config, engine = setup

    build_context(
        config,
        "gpu",
        candidate_limit=7,
        semantic_engine=engine,
        include_dependencies=False,
        ranking="rrf",
    )

    engine.select_candidates.assert_called_once_with(
        "gpu",
        limit=7,
        ranking="rrf",
    )


def test_character_budget(setup):
    config, engine = setup

    result = build_context(
        config,
        "gpu",
        max_chars=20,
        semantic_engine=engine,
        include_dependencies=False,
    )

    assert result["context"]["used_chars"] <= 20


def test_compact_formatter(setup):
    config, engine = setup

    result = build_context(
        config,
        "gpu",
        semantic_engine=engine,
        include_dependencies=False,
    )

    compact = format_compact_context(result)

    assert "detect_gpu" in compact
    assert "AMD Radeon" in compact


def test_index_metadata(setup):
    config, engine = setup

    result = build_context(
        config,
        "gpu",
        semantic_engine=engine,
        include_dependencies=False,
    )

    selection = result["selection"]

    assert selection["index_generation"] == 1
    assert selection["parse_errors"] == 0
    assert selection["truncated"] is False


def test_search_failure_is_not_hidden(setup):
    config, engine = setup

    engine.select_candidates.side_effect = RuntimeError("Embedding unavailable")

    with pytest.raises(RuntimeError, match="Embedding unavailable"):
        build_context(
            config,
            "gpu",
            semantic_engine=engine,
        )


def test_empty_semantic_results(setup):
    config, engine = setup

    engine.select_candidates.return_value["candidates"] = []
    engine.select_candidates.return_value["returned_candidates"] = 0

    result = build_context(
        config,
        "gpu",
        semantic_engine=engine,
        include_dependencies=False,
    )

    assert result["context"]["total_chunks"] == 0
