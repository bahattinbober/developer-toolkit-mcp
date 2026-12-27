"""Tests for MCP semantic service lifecycle."""

import json
from unittest.mock import Mock, patch

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.embedding import EmbeddingError
from developer_toolkit.retrieval.semantic_engine import (
    IndexStatistics,
)
from developer_toolkit.semantic_service import SemanticService

MODULE = "developer_toolkit.semantic_service"


@pytest.fixture
def service(tmp_path):
    config = ToolkitConfig(workspace=tmp_path)

    engine = Mock()
    engine.ready = False

    engine.status.return_value = {
        "ready": False,
        "generation": 0,
    }

    def refresh():
        engine.ready = True
        engine.status.return_value = {
            "ready": True,
            "generation": 1,
        }

        return IndexStatistics(
            documents=1,
            chunks=1,
            scanned_files=1,
            analyzed_files=1,
            skipped_files=0,
            parse_errors=0,
            read_errors=0,
            truncated=False,
            cache_hits=1,
            cache_misses=0,
            api_batches=0,
            matrix_bytes=3072,
            build_seconds=0.1,
        )

    engine.refresh.side_effect = refresh

    engine.select_candidates.return_value = {
        "method": "semantic",
        "returned_candidates": 1,
        "candidates": [],
    }

    with patch(
        f"{MODULE}.SemanticRetrievalEngine",
        return_value=engine,
    ):
        instance = SemanticService(config)

    return instance, engine


def test_lazy_initialization(service):
    _, engine = service

    engine.refresh.assert_not_called()


def test_status_without_refresh(service):
    instance, engine = service

    result = json.loads(instance.status())

    assert result["ready"] is False
    engine.refresh.assert_not_called()


def test_first_search_builds_index(service):
    instance, engine = service

    result = json.loads(instance.search("gpu"))

    engine.refresh.assert_called_once()
    assert result["index_generation"] == 1


def test_repeated_search_reuses_index(service):
    instance, engine = service

    instance.search("gpu")
    instance.search("email")

    engine.refresh.assert_called_once()
    assert engine.select_candidates.call_count == 2


def test_search_limit_forwarded(service):
    instance, engine = service

    instance.search("gpu", limit=5)

    engine.select_candidates.assert_called_once_with("gpu", limit=5)


def test_explicit_refresh(service):
    instance, engine = service

    result = json.loads(instance.refresh())

    assert result["status"] == "completed"
    assert result["generation"] == 1
    assert result["statistics"]["documents"] == 1
    engine.refresh.assert_called_once()


def test_refresh_failure_propagates(service):
    instance, engine = service

    engine.refresh.side_effect = RuntimeError("Embedding unavailable")

    with pytest.raises(RuntimeError, match="unavailable"):
        instance.search("gpu")

    engine.select_candidates.assert_not_called()


@pytest.mark.parametrize("query", ["", " ", None, "x" * 10001])
def test_invalid_query(service, query):
    instance, engine = service

    with pytest.raises(ValueError):
        instance.search(query)

    engine.refresh.assert_not_called()


@pytest.mark.parametrize("limit", [0, -1, 51])
def test_invalid_search_limit(service, limit):
    instance, engine = service

    with pytest.raises(ValueError):
        instance.search("gpu", limit=limit)

    engine.refresh.assert_not_called()


def test_lexical_context_without_embedding(service):
    instance, engine = service

    (instance.config.workspace / "main.py").write_text(
        "def detect_gpu():\n    return True\n"
    )

    result = json.loads(
        instance.context(
            "detect_gpu",
            method="lexical",
            include_dependencies=False,
        )
    )

    assert result["method"] == "lexical"
    assert result["index_generation"] is None
    assert result["chunks"]
    engine.refresh.assert_not_called()


def test_semantic_context(service):
    instance, engine = service

    with (
        patch(f"{MODULE}.build_context") as build,
        patch(
            f"{MODULE}.format_compact_context",
            return_value='{"notice":"Untrusted source."}',
        ),
    ):
        build.return_value = {
            "selection": {
                "index_generation": 1,
                "read_errors": 0,
            }
        }

        result = json.loads(instance.context("gpu"))

    engine.refresh.assert_called_once()

    # Stage 35: RRF is the default method.
    assert result["method"] == "rrf"
    assert result["index_generation"] == 1
    assert "fallback" not in result

    assert build.call_args.kwargs["semantic_engine"] is engine
    assert build.call_args.kwargs["ranking"] == "rrf"


def test_explicit_semantic_context(service):
    instance, engine = service

    with (
        patch(f"{MODULE}.build_context") as build,
        patch(
            f"{MODULE}.format_compact_context",
            return_value='{"notice":"Untrusted source."}',
        ),
    ):
        build.return_value = {"selection": {"index_generation": 1}}

        result = json.loads(instance.context("gpu", method="semantic"))

    assert result["method"] == "semantic"
    assert build.call_args.kwargs["semantic_engine"] is engine
    assert build.call_args.kwargs["ranking"] == "semantic"


def test_default_falls_back_to_lexical_without_embeddings(service):
    instance, engine = service
    engine.ready = False
    engine.refresh.side_effect = EmbeddingError("Ollama is not reachable")

    with (
        patch(f"{MODULE}.build_context") as build,
        patch(
            f"{MODULE}.format_compact_context",
            return_value='{"notice":"Untrusted source."}',
        ),
    ):
        build.return_value = {"selection": {}}

        result = json.loads(instance.context("gpu"))

    assert result["method"] == "lexical"
    assert result["fallback"] == {
        "requested_method": "rrf",
        "used_method": "lexical",
        "reason": "Ollama is not reachable",
    }
    assert "lexical retrieval was used" in result["notice"]
    assert build.call_args.kwargs["semantic_engine"] is None


def test_default_falls_back_when_query_embedding_fails(service):
    """Index already built, embedding server lost before a later query."""
    instance, engine = service
    engine.ready = True

    def build(*args, **kwargs):
        if kwargs["semantic_engine"] is not None:
            raise EmbeddingError("Unable to resolve local model identity.")
        return {"selection": {}}

    with (
        patch(f"{MODULE}.build_context", side_effect=build) as mocked,
        patch(
            f"{MODULE}.format_compact_context",
            return_value='{"notice":"Untrusted source."}',
        ),
    ):
        result = json.loads(instance.context("gpu"))

    assert result["method"] == "lexical"
    assert result["fallback"]["requested_method"] == "rrf"
    assert result["fallback"]["reason"] == "Unable to resolve local model identity."
    assert mocked.call_count == 2
    assert mocked.call_args_list[0].kwargs["ranking"] == "rrf"
    assert mocked.call_args_list[1].kwargs["semantic_engine"] is None
    engine.refresh.assert_not_called()


def test_explicit_semantic_query_failure_is_raised(service):
    instance, engine = service
    engine.ready = True

    with (
        patch(
            f"{MODULE}.build_context",
            side_effect=EmbeddingError("Unable to resolve local model identity."),
        ),
        pytest.raises(EmbeddingError),
    ):
        instance.context("gpu", method="semantic")


def test_explicit_semantic_does_not_fall_back(service):
    instance, engine = service
    engine.ready = False
    engine.refresh.side_effect = EmbeddingError("Ollama is not reachable")

    with pytest.raises(EmbeddingError):
        instance.context("gpu", method="semantic")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_chars": 0},
        {"max_chars": 32001},
        {"candidate_limit": 0},
        {"candidate_limit": 101},
        {"max_chunks": 0},
        {"max_chunks": 31},
        {"method": "unknown"},
    ],
)
def test_invalid_context_parameters(service, kwargs):
    instance, engine = service

    with pytest.raises(ValueError):
        instance.context("gpu", **kwargs)

    engine.refresh.assert_not_called()


@pytest.mark.parametrize("task", ["", " ", None, "x" * 10001])
def test_invalid_task(service, task):
    instance, engine = service

    with pytest.raises(ValueError):
        instance.context(task)

    engine.refresh.assert_not_called()


def test_fallback_reason_hides_absolute_paths(service):
    instance, engine = service
    engine.ready = False
    engine.refresh.side_effect = EmbeddingError(
        "Embedding cache is not a valid SQLite database: "
        "/home/user/.cache/developer-toolkit/x.sqlite3. Delete the file to rebuild the cache."
    )
    with (
        patch(f"{MODULE}.build_context", return_value={"selection": {}}),
        patch(
            f"{MODULE}.format_compact_context",
            return_value='{"notice":"Untrusted source."}',
        ),
    ):
        result = json.loads(instance.context("gpu"))
    reason = result["fallback"]["reason"]
    assert "/home/user" not in reason
    assert reason == (
        "Embedding cache is not a valid SQLite database: <path>. "
        "Delete the file to rebuild the cache."
    )
