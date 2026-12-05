"""Tests for embedding document preparation."""

from dataclasses import replace
from itertools import pairwise

import pytest

from developer_toolkit.retrieval.document_preparation import (
    PreparationConfig,
    prepare_document,
    prepare_documents,
)
from developer_toolkit.retrieval.documents import build_documents


@pytest.fixture
def document():
    return build_documents(
        "def detect_gpu():\n    return 'AMD'\n",
        "src/hardware.py",
    )[0]


def test_small_document(document):
    chunks = prepare_document(document)

    assert len(chunks) == 1
    assert chunks[0].text == document.text
    assert chunks[0].chunk_index == 0
    assert chunks[0].total_chunks == 1


def test_metadata_preserved(document):
    chunk = prepare_document(document)[0]

    assert chunk.document_id == document.document_id
    assert chunk.file == document.file
    assert chunk.qualified_name == document.qualified_name
    assert chunk.kind == document.kind


def test_long_document(document):
    document = replace(
        document,
        text="source code content\n" * 500,
    )

    chunks = prepare_document(document)

    assert len(chunks) > 1

    assert all(len(chunk.text) + len("search_document: ") <= 4000 for chunk in chunks)


def test_overlap(document):
    document = replace(
        document,
        text="x" * 10000,
    )

    chunks = prepare_document(document)

    for first, second in pairwise(chunks):
        assert first.end_offset - second.start_offset == 300


def test_complete_coverage(document):
    document = replace(
        document,
        text="source line\n" * 1000,
    )

    chunks = prepare_document(document)

    covered = set()

    for chunk in chunks:
        covered.update(range(chunk.start_offset, chunk.end_offset))

    assert covered == set(range(len(document.text)))


def test_chunk_metadata(document):
    document = replace(
        document,
        text="x" * 10000,
    )

    chunks = prepare_document(document)

    for chunk in chunks:
        assert document.file in chunk.text
        assert document.qualified_name in chunk.text
        assert chunk.total_chunks == len(chunks)


def test_deterministic_ids(document):
    first = prepare_document(document)
    second = prepare_document(document)

    assert first == second


def test_unique_chunk_ids(document):
    document = replace(
        document,
        text="x" * 10000,
    )

    chunks = prepare_document(document)

    assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_changed_content_changes_id(document):
    first = prepare_document(document)[0]

    changed = replace(
        document,
        text=document.text + "\nnew content",
    )

    second = prepare_document(changed)[0]

    assert first.chunk_id != second.chunk_id


def test_empty_document(document):
    document = replace(document, text=" ")

    with pytest.raises(ValueError):
        prepare_document(document)


def test_zero_overlap(document):
    document = replace(
        document,
        text="x" * 10000,
    )

    chunks = prepare_document(
        document,
        PreparationConfig(overlap_chars=0),
    )

    for first, second in pairwise(chunks):
        assert first.end_offset == second.start_offset


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_chars": 100},
        {"max_chars": 13000},
        {"overlap_chars": -1},
        {"overlap_chars": 2000},
    ],
)
def test_invalid_config(kwargs):
    with pytest.raises(ValueError):
        PreparationConfig(**kwargs)


def test_metadata_too_long(document):
    document = replace(
        document,
        file="x" * 5000,
        text="y" * 10000,
    )

    with pytest.raises(ValueError):
        prepare_document(document)


def test_prepare_multiple_documents(document):
    second = replace(
        document,
        document_id="second",
    )

    chunks = prepare_documents([document, second])

    assert len(chunks) == 2
    assert chunks[0].document_id == document.document_id
    assert chunks[1].document_id == "second"


def test_empty_collection():
    assert prepare_documents([]) == []
