"""Tests for the reusable semantic retrieval engine."""

from unittest.mock import patch

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.embedding import (
    EmbeddingConfig,
    EmbeddingError,
)
from developer_toolkit.retrieval.embedding_cache import (
    CacheIdentity,
)
from developer_toolkit.retrieval.semantic_engine import (
    SemanticRetrievalEngine,
)

MODULE = "developer_toolkit.retrieval.semantic_engine"

IDENTITY = CacheIdentity(
    model="nomic-embed-text:latest",
    digest="a" * 64,
    dimensions=3,
)


def fake_vector(text):
    if "gpu" in text.lower():
        return [1.0, 0.0, 0.0]

    if "email" in text.lower():
        return [0.0, 1.0, 0.0]

    return [0.0, 0.0, 1.0]


@pytest.fixture
def engine(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    (workspace / "hardware.py").write_text(
        'def detect_gpu():\n    """Detect GPU hardware."""\n    return True\n'
    )

    (workspace / "mail.py").write_text(
        'def receive_email():\n    """Receive email messages."""\n    return []\n'
    )

    (workspace / "test_hardware.py").write_text("def test_gpu():\n    assert True\n")

    instance = SemanticRetrievalEngine(
        ToolkitConfig(workspace=workspace),
        cache_path=tmp_path / "embeddings.sqlite3",
        embedding_config=EmbeddingConfig(
            dimensions=3,
            batch_size=2,
        ),
    )

    with (
        patch(
            f"{MODULE}.resolve_model_identity",
            return_value=IDENTITY,
        ),
        patch(
            "developer_toolkit.retrieval.cached_embedding.resolve_model_identity",
            return_value=IDENTITY,
        ),
        patch.object(
            instance.client,
            "embed_documents",
            side_effect=lambda texts: [fake_vector(text) for text in texts],
        ),
        patch.object(
            instance.client,
            "embed_query",
            side_effect=fake_vector,
        ),
    ):
        yield instance


def test_initial_state(engine):
    assert not engine.ready
    assert engine.status()["generation"] == 0
    assert engine.status()["statistics"] is None


def test_search_before_refresh(engine):
    with pytest.raises(RuntimeError, match="not ready"):
        engine.search("gpu")


def test_refresh(engine):
    stats = engine.refresh()

    assert engine.ready
    assert stats.documents == 2
    assert stats.chunks == 2
    assert stats.cache_misses == 2
    assert stats.cache_hits == 0
    assert stats.matrix_bytes == 24
    assert engine.status()["generation"] == 1


def test_search_gpu(engine):
    engine.refresh()

    hits = engine.search("gpu")

    assert hits[0].document.name == "detect_gpu"
    assert hits[0].rank == 1
    assert hits[0].score == pytest.approx(1.0)


def test_search_email(engine):
    engine.refresh()

    hits = engine.search("email")

    assert hits[0].document.name == "receive_email"


def test_search_limit(engine):
    engine.refresh()

    assert len(engine.search("gpu", limit=1)) == 1


def test_search_without_rescan(engine):
    engine.refresh()

    with patch(
        f"{MODULE}.collect_documents",
        side_effect=AssertionError("Unexpected scan"),
    ):
        engine.search("gpu")
        engine.search("email")


def test_warm_refresh(engine):
    engine.refresh()

    stats = engine.refresh()

    assert stats.cache_hits == 2
    assert stats.cache_misses == 0
    assert stats.api_batches == 0
    assert engine.status()["generation"] == 2


def test_incremental_refresh(engine):
    engine.refresh()

    (engine.workspace / "scheduler.py").write_text(
        "def scheduled_task():\n    return True\n"
    )

    stats = engine.refresh()

    assert stats.documents == 3
    assert stats.cache_hits == 2
    assert stats.cache_misses == 1


def test_deleted_file(engine):
    engine.refresh()

    (engine.workspace / "mail.py").unlink()

    stats = engine.refresh()

    assert stats.documents == 1
    assert len(engine.search("email")) == 1


def test_include_tests(engine):
    engine.include_tests = True

    stats = engine.refresh()

    assert stats.documents == 3


def test_exclude_tests(engine):
    engine.refresh()

    hits = engine.search("gpu")

    assert all(not hit.document.file.startswith("test_") for hit in hits)


def test_failed_refresh_preserves_index(engine):
    engine.refresh()

    with (
        patch(
            f"{MODULE}.collect_documents",
            side_effect=RuntimeError("Scan failed"),
        ),
        pytest.raises(RuntimeError, match="Scan failed"),
    ):
        engine.refresh()

    assert engine.ready
    assert engine.status()["generation"] == 1
    assert engine.search("gpu")[0].document.name == "detect_gpu"


def test_failed_initial_refresh(engine):
    with (
        patch(
            f"{MODULE}.collect_documents",
            side_effect=RuntimeError("Scan failed"),
        ),
        pytest.raises(RuntimeError),
    ):
        engine.refresh()

    assert not engine.ready


def test_model_change(engine):
    engine.refresh()

    changed = CacheIdentity(
        model=IDENTITY.model,
        digest="b" * 64,
        dimensions=3,
    )

    with (
        patch(
            f"{MODULE}.resolve_model_identity",
            return_value=changed,
        ),
        pytest.raises(EmbeddingError, match="changed"),
    ):
        engine.search("gpu")


def test_model_change_during_search(engine):
    engine.refresh()

    changed = CacheIdentity(
        model=IDENTITY.model,
        digest="b" * 64,
        dimensions=3,
    )

    with (
        patch(
            f"{MODULE}.resolve_model_identity",
            side_effect=[IDENTITY, changed],
        ),
        pytest.raises(EmbeddingError, match="during search"),
    ):
        engine.search("gpu")


def test_candidate_conversion(engine):
    engine.refresh()

    result = engine.select_candidates("gpu")

    assert result["method"] == "semantic"
    assert result["returned_candidates"] == 2

    candidate = result["candidates"][0]

    assert candidate["file"] == "hardware.py"
    assert candidate["name"] == "detect_gpu"
    assert candidate["qualified_name"] == "detect_gpu"
    assert candidate["line"] == 1
    assert candidate["end_line"] == 3
    assert candidate["rank"] == 1
    assert candidate["semantic_score"] == pytest.approx(1.0)
    assert candidate["score"] > result["candidates"][1]["score"]


def test_nested_symbol_metadata(engine):
    (engine.workspace / "worker.py").write_text(
        "class Worker:\n    async def execute(self):\n        return True\n"
    )

    engine.refresh()

    result = engine.select_candidates("worker")

    candidate = next(
        item
        for item in result["candidates"]
        if item["qualified_name"] == "Worker.execute"
    )

    assert candidate["parent"] == "Worker"
    assert candidate["is_async"] is True
    assert candidate["kind"] == "method"


def test_status(engine):
    engine.refresh()

    status = engine.status()

    assert status["ready"]
    assert status["model_digest"] == IDENTITY.digest
    assert status["statistics"]["documents"] == 2


@pytest.mark.parametrize("query", ["", " ", None])
def test_invalid_query(engine, query):
    with pytest.raises(ValueError):
        engine.search(query)


@pytest.mark.parametrize("limit", [0, -1, 501])
def test_invalid_limit(engine, limit):
    with pytest.raises(ValueError):
        engine.search("gpu", limit=limit)


def test_empty_workspace(engine):
    for file in engine.workspace.glob("*.py"):
        file.unlink()

    with pytest.raises(RuntimeError, match="No searchable"):
        engine.refresh()


def test_truncated_collection(engine):
    with patch(f"{MODULE}.collect_documents") as collect:
        collect.return_value.truncated = True

        with pytest.raises(RuntimeError, match="truncated"):
            engine.refresh()
