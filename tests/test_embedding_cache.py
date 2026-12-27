"""Tests for persistent embedding storage."""

from dataclasses import replace

import pytest

from developer_toolkit.retrieval.embedding import EmbeddingError
from developer_toolkit.retrieval.embedding_cache import (
    CacheIdentity,
    EmbeddingCache,
    make_cache_key,
)


@pytest.fixture
def identity():
    return CacheIdentity(
        model="test-model",
        digest="a" * 64,
        dimensions=3,
    )


@pytest.fixture
def cache(tmp_path, identity):
    with EmbeddingCache(
        tmp_path / "embeddings.sqlite3",
        identity,
    ) as instance:
        yield instance


def test_deterministic_key(identity):
    assert make_cache_key(identity, "example") == make_cache_key(identity, "example")


def test_content_changes_key(identity):
    assert make_cache_key(identity, "first") != make_cache_key(identity, "second")


def test_model_digest_changes_key(identity):
    changed = replace(identity, digest="b" * 64)

    assert make_cache_key(identity, "example") != make_cache_key(changed, "example")


def test_schema_changes_key(identity):
    changed = replace(identity, schema_version="2")

    assert make_cache_key(identity, "example") != make_cache_key(changed, "example")


def test_dimensions_change_key(identity):
    changed = replace(identity, dimensions=4)

    assert make_cache_key(identity, "example") != make_cache_key(changed, "example")


def test_model_name_changes_key(identity):
    changed = replace(identity, model="other-model")

    assert make_cache_key(identity, "example") != make_cache_key(changed, "example")


def test_cache_miss(cache):
    assert cache.get("missing") is None


def test_cache_hit(cache):
    cache.put("example", [1, 0, 0])

    assert cache.get("example") == pytest.approx([1, 0, 0])


def test_normalized_storage(cache):
    cache.put("example", [3, 4, 0])

    assert cache.get("example") == pytest.approx([0.6, 0.8, 0])


def test_persistence(tmp_path, identity):
    path = tmp_path / "cache.sqlite3"

    with EmbeddingCache(path, identity) as first:
        first.put("example", [1, 0, 0])

    with EmbeddingCache(path, identity) as second:
        assert second.get("example") == pytest.approx([1, 0, 0])


def test_overwrite(cache):
    cache.put("example", [1, 0, 0])
    cache.put("example", [0, 1, 0])

    assert cache.count() == 1

    assert cache.get("example") == pytest.approx([0, 1, 0])


def test_batch_storage(cache):
    cache.put_many(
        [
            ("first", [1, 0, 0]),
            ("second", [0, 1, 0]),
            ("third", [0, 0, 1]),
        ]
    )

    assert cache.count() == 3

    assert cache.get("third") == pytest.approx([0, 0, 1])


def test_empty_batch(cache):
    cache.put_many([])
    assert cache.count() == 0


def test_dimension_mismatch(cache):
    with pytest.raises(ValueError):
        cache.put("example", [1, 0])


def test_invalid_vector(cache):
    with pytest.raises(EmbeddingError):
        cache.put("example", [0, 0, 0])


def test_invalid_batch_is_not_written(cache):
    with pytest.raises(ValueError):
        cache.put_many(
            [
                ("valid", [1, 0, 0]),
                ("invalid", [1]),
            ]
        )

    assert cache.count() == 0


def test_model_isolation(tmp_path, identity):
    path = tmp_path / "cache.sqlite3"

    with EmbeddingCache(path, identity) as first:
        first.put("example", [1, 0, 0])

    changed = replace(identity, digest="b" * 64)

    with EmbeddingCache(path, changed) as second:
        assert second.get("example") is None
        assert second.count() == 0


def test_float32_storage(cache):
    cache.put("example", [1, 0, 0])

    row = cache._connection.execute("SELECT length(vector) FROM embeddings").fetchone()

    assert row[0] == 12


def test_corrupted_vector(cache):
    cache.put("example", [1, 0, 0])

    with cache._connection:
        cache._connection.execute(
            "UPDATE embeddings SET vector = ?",
            (b"invalid",),
        )

    with pytest.raises(ValueError):
        cache.get("example")


def test_empty_input(identity):
    with pytest.raises(ValueError):
        make_cache_key(identity, " ")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"model": ""},
        {"digest": "invalid"},
        {"dimensions": 0},
        {"dimensions": 8193},
        {"schema_version": ""},
    ],
)
def test_invalid_identity(identity, kwargs):
    with pytest.raises(ValueError):
        replace(identity, **kwargs)


def test_corrupt_database_file_reports_clear_error(tmp_path, identity):
    path = tmp_path / "embeddings.sqlite3"
    path.write_bytes(b"not a database" * 512)

    with pytest.raises(EmbeddingError, match="Delete the file"):
        EmbeddingCache(path, identity)
