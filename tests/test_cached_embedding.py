"""Tests for cache-aware embedding generation."""

from dataclasses import replace
from unittest.mock import Mock

import pytest

from developer_toolkit.retrieval.cached_embedding import (
    CachedEmbeddingService,
)
from developer_toolkit.retrieval.embedding import (
    EmbeddingConfig,
    EmbeddingError,
    OllamaEmbeddingClient,
)
from developer_toolkit.retrieval.embedding_cache import (
    CacheIdentity,
    EmbeddingCache,
)


@pytest.fixture
def identity():
    return CacheIdentity(
        model="test-model",
        digest="a" * 64,
        dimensions=3,
    )


@pytest.fixture
def service(tmp_path, identity, monkeypatch):
    client = OllamaEmbeddingClient(
        EmbeddingConfig(
            model=identity.model,
            dimensions=3,
            batch_size=2,
        )
    )

    monkeypatch.setattr(
        "developer_toolkit.retrieval.cached_embedding.resolve_model_identity",
        Mock(return_value=identity),
    )

    monkeypatch.setattr(
        client,
        "embed_documents",
        Mock(side_effect=lambda texts: [[1.0, 0.0, 0.0] for _ in texts]),
    )

    with EmbeddingCache(
        tmp_path / "cache.sqlite3",
        identity,
    ) as cache:
        yield CachedEmbeddingService(client, cache)


def test_cold_cache(service):
    result = service.embed_documents(["first", "second"])

    assert result.cache_hits == 0
    assert result.cache_misses == 2
    assert result.generated_vectors == 2
    assert result.api_batches == 1


def test_warm_cache(service):
    service.embed_documents(["first", "second"])
    service.client.embed_documents.reset_mock()

    result = service.embed_documents(["first", "second"])

    assert result.cache_hits == 2
    assert result.cache_misses == 0
    assert result.api_batches == 0

    service.client.embed_documents.assert_not_called()


def test_partial_cache(service):
    service.embed_documents(["first"])

    result = service.embed_documents(["first", "second"])

    assert result.cache_hits == 1
    assert result.cache_misses == 1
    assert result.generated_vectors == 1


def test_duplicate_documents(service):
    result = service.embed_documents(["first", "first", "second"])

    assert result.total_documents == 3
    assert result.unique_documents == 2
    assert result.generated_vectors == 2
    assert len(result.vectors) == 3


def test_batching(service):
    result = service.embed_documents(["one", "two", "three", "four", "five"])

    assert result.api_batches == 3
    assert service.cache.count() == 5


def test_empty_documents(service):
    result = service.embed_documents([])

    assert result.vectors == []
    assert result.api_batches == 0


def test_empty_document(service):
    with pytest.raises(ValueError):
        service.embed_documents(["valid", " "])

    assert service.cache.count() == 0


def test_input_limit(service):
    with pytest.raises(ValueError):
        service.embed_documents(["x" * 13000])


def test_whitespace_normalization(service):
    result = service.embed_documents(["first", " first "])

    assert result.unique_documents == 1
    assert result.generated_vectors == 1


def test_model_change(service, identity, monkeypatch):
    changed = replace(identity, digest="b" * 64)

    monkeypatch.setattr(
        "developer_toolkit.retrieval.cached_embedding.resolve_model_identity",
        Mock(return_value=changed),
    )

    with pytest.raises(EmbeddingError, match="identity mismatch"):
        service.embed_documents(["first"])


def test_completed_batches_survive_failure(service):
    service.client.embed_documents.side_effect = [
        [[1, 0, 0], [0, 1, 0]],
        EmbeddingError("API failure"),
    ]

    with pytest.raises(EmbeddingError):
        service.embed_documents(["one", "two", "three"])

    assert service.cache.count() == 2


def test_preserve_input_order(service):
    service.cache.put("search_document: first", [1, 0, 0])
    service.cache.put("search_document: second", [0, 1, 0])

    result = service.embed_documents(["second", "first"])

    assert result.vectors == [
        [0, 1, 0],
        [1, 0, 0],
    ]


def test_duplicate_vectors_are_independent(service):
    result = service.embed_documents(["first", "first"])

    result.vectors[0][0] = 99

    assert result.vectors[1][0] == 1


def test_corrupt_cached_vector_is_regenerated(service):
    service.embed_documents(["first", "second"])

    with service.cache._connection:
        service.cache._connection.execute(
            "UPDATE embeddings SET vector = ? WHERE rowid = 1",
            (b"invalid",),
        )

    service.client.embed_documents.reset_mock()

    result = service.embed_documents(["first", "second"])

    assert result.cache_hits == 1
    assert result.cache_misses == 1
    assert service.client.embed_documents.call_count == 1
    assert all(vector == [1.0, 0.0, 0.0] for vector in result.vectors)

    service.client.embed_documents.reset_mock()

    assert service.embed_documents(["first", "second"]).cache_hits == 2
