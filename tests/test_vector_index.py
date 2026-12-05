"""Tests for exact vector similarity search."""

from dataclasses import replace

import pytest

from developer_toolkit.retrieval.document_preparation import (
    PreparedChunk,
)
from developer_toolkit.retrieval.embedding import EmbeddingError
from developer_toolkit.retrieval.vector_index import VectorIndex


def make_chunk(name, document_id=None, index=0):
    return PreparedChunk(
        chunk_id=f"{name}-{index}",
        document_id=document_id or name,
        file=f"src/{name}.py",
        qualified_name=name,
        kind="function",
        chunk_index=index,
        total_chunks=1,
        start_offset=0,
        end_offset=len(name),
        text=name,
    )


@pytest.fixture
def chunks():
    return [
        make_chunk("amd"),
        make_chunk("nvidia"),
        make_chunk("email"),
    ]


@pytest.fixture
def index(chunks):
    return VectorIndex(
        chunks,
        [
            [1, 0, 0],
            [0.8, 0.6, 0],
            [0, 0, 1],
        ],
        dimensions=3,
    )


def test_index_size(index):
    assert index.size == 3


def test_memory_size(index):
    assert index.memory_bytes == 3 * 3 * 4


def test_search_ranking(index):
    results = index.search([1, 0, 0])

    assert [hit.chunk.qualified_name for hit in results] == ["amd", "nvidia", "email"]


def test_similarity_scores(index):
    results = index.search([1, 0, 0])

    assert [hit.score for hit in results] == pytest.approx([1, 0.8, 0])


def test_query_normalization(index):
    first = index.search([1, 0, 0])
    second = index.search([10, 0, 0])

    assert first == second


def test_document_normalization(chunks):
    index = VectorIndex(
        chunks[:1],
        [[3, 4, 0]],
        dimensions=3,
    )

    assert index.search([3, 4, 0])[0].score == pytest.approx(1)


def test_limit(index):
    assert len(index.search([1, 0, 0], limit=1)) == 1


def test_large_limit(index):
    assert len(index.search([1, 0, 0], limit=100)) == 3


def test_empty_index():
    index = VectorIndex([], [], dimensions=3)

    assert index.search([1, 0, 0]) == []
    assert index.size == 0
    assert index.memory_bytes == 0


def test_count_mismatch(chunks):
    with pytest.raises(ValueError):
        VectorIndex(chunks, [], dimensions=3)


def test_dimension_mismatch(chunks):
    with pytest.raises(ValueError):
        VectorIndex(chunks[:1], [[1, 0]], dimensions=3)


def test_query_dimension_mismatch(index):
    with pytest.raises(ValueError):
        index.search([1, 0])


def test_duplicate_chunk_ids(chunks):
    with pytest.raises(ValueError):
        VectorIndex(
            [chunks[0], chunks[0]],
            [[1, 0, 0], [0, 1, 0]],
            dimensions=3,
        )


def test_unique_documents():
    first = make_chunk("amd", "shared", 0)
    second = make_chunk("amd", "shared", 1)
    third = make_chunk("email")

    index = VectorIndex(
        [first, second, third],
        [[1, 0, 0], [0.8, 0.6, 0], [0, 0, 1]],
        dimensions=3,
    )

    results = index.search([1, 0, 0])

    assert len(results) == 2
    assert results[0].chunk == first


def test_chunk_level_search():
    first = make_chunk("amd", "shared", 0)
    second = make_chunk("amd", "shared", 1)

    index = VectorIndex(
        [first, second],
        [[1, 0, 0], [0.8, 0.6, 0]],
        dimensions=3,
    )

    results = index.search(
        [1, 0, 0],
        unique_documents=False,
    )

    assert len(results) == 2


def test_best_chunk_selected():
    first = make_chunk("amd", "shared", 0)
    second = make_chunk("amd", "shared", 1)

    index = VectorIndex(
        [first, second],
        [[0, 1, 0], [1, 0, 0]],
        dimensions=3,
    )

    assert index.search([1, 0, 0])[0].chunk == second


def test_negative_similarity():
    index = VectorIndex(
        [make_chunk("opposite")],
        [[-1, 0, 0]],
        dimensions=3,
    )

    assert index.search([1, 0, 0])[0].score == -1


def test_deterministic_ties(chunks):
    index = VectorIndex(
        list(reversed(chunks)),
        [[1, 0, 0]] * 3,
        dimensions=3,
    )

    results = index.search([1, 0, 0])

    assert [hit.chunk.qualified_name for hit in results] == ["amd", "email", "nvidia"]


@pytest.mark.parametrize("limit", [0, -1, 501])
def test_invalid_limit(index, limit):
    with pytest.raises(ValueError):
        index.search([1, 0, 0], limit=limit)


@pytest.mark.parametrize("dimensions", [0, 8193])
def test_invalid_dimensions(dimensions):
    with pytest.raises(ValueError):
        VectorIndex([], [], dimensions=dimensions)


@pytest.mark.parametrize(
    "vector",
    [
        [0, 0, 0],
        [float("nan"), 0, 0],
        [float("inf"), 0, 0],
    ],
)
def test_invalid_vectors(vector):
    with pytest.raises(EmbeddingError):
        VectorIndex(
            [make_chunk("invalid")],
            [vector],
            dimensions=3,
        )


def test_invalid_query(index):
    with pytest.raises(EmbeddingError):
        index.search([0, 0, 0])


def test_input_vectors_not_modified(chunks):
    vectors = [[3, 4, 0]]

    VectorIndex(
        chunks[:1],
        vectors,
        dimensions=3,
    )

    assert vectors == [[3, 4, 0]]


def test_duplicate_id_different_document():
    first = make_chunk("first")

    second = replace(
        make_chunk("second"),
        chunk_id=first.chunk_id,
    )

    with pytest.raises(ValueError):
        VectorIndex(
            [first, second],
            [[1, 0, 0], [0, 1, 0]],
            dimensions=3,
        )
