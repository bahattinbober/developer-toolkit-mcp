"""Tests for bounded context packing."""

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.budget import (
    pack_context,
    subtract_ranges,
)


@pytest.fixture
def config(tmp_path):
    (tmp_path / "main.py").write_text(
        "def first():\n    return 1\n\ndef second():\n    return 2\n"
    )

    (tmp_path / "other.py").write_text("def third():\n    return 3\n")

    return ToolkitConfig(workspace=tmp_path)


def candidate(
    file="main.py",
    start=1,
    end=2,
    score=100,
):
    return {
        "file": file,
        "line": start,
        "end_line": end,
        "score": score,
        "qualified_name": "example",
    }


def test_empty_candidates(config):
    result = pack_context(config, [])
    assert result["used_chars"] == 0
    assert result["chunks"] == []


def test_extract_candidate(config):
    result = pack_context(config, [candidate()])
    assert result["total_chunks"] == 1
    assert "def first():" in result["chunks"][0]["content"]


def test_character_budget(config):
    result = pack_context(config, [candidate()], max_chars=15)
    assert result["used_chars"] <= 15


def test_remaining_budget(config):
    result = pack_context(config, [candidate()])
    assert result["used_chars"] + result["remaining_chars"] == result["max_chars"]


def test_chunk_limit(config):
    result = pack_context(
        config,
        [
            candidate(),
            candidate(start=4, end=5),
        ],
        max_chunks=1,
    )
    assert result["total_chunks"] == 1
    assert result["limited"]


def test_score_priority(config):
    result = pack_context(
        config,
        [
            candidate(score=10),
            candidate(start=4, end=5, score=100),
        ],
        max_chunks=1,
    )
    assert result["chunks"][0]["start_line"] == 4


def test_duplicate_range(config):
    result = pack_context(config, [candidate(), candidate()])
    assert result["total_chunks"] == 1


def test_partial_overlap(config):
    result = pack_context(
        config,
        [
            candidate(start=1, end=3),
            candidate(start=2, end=5, score=80),
        ],
    )
    assert result["total_lines"] == 5


def test_per_file_budget(config):
    result = pack_context(
        config,
        [
            candidate(),
            candidate(start=4, end=5),
        ],
        max_chars_per_file=30,
    )
    assert result["used_chars"] <= 30


def test_multiple_files(config):
    result = pack_context(
        config,
        [
            candidate(),
            candidate(file="other.py"),
        ],
    )
    assert result["total_files"] == 2


def test_line_limit(config):
    result = pack_context(
        config,
        [candidate(start=1, end=5)],
        max_lines_per_chunk=2,
    )
    assert result["total_lines"] == 2
    assert result["limited"]


def test_missing_file(config):
    result = pack_context(
        config,
        [candidate(file="missing.py")],
    )
    assert result["extraction_errors"] == 1


def test_traversal_rejected(config):
    result = pack_context(
        config,
        [candidate(file="../outside.py")],
    )
    assert result["extraction_errors"] == 1
    assert result["total_chunks"] == 0


def test_subtract_no_overlap():
    assert subtract_ranges(1, 10, [(20, 30)]) == [(1, 10)]


def test_subtract_full_overlap():
    assert subtract_ranges(1, 10, [(1, 10)]) == []


def test_subtract_middle():
    assert subtract_ranges(1, 10, [(4, 6)]) == [(1, 3), (7, 10)]


def test_subtract_multiple():
    assert subtract_ranges(1, 10, [(2, 3), (6, 8)]) == [(1, 1), (4, 5), (9, 10)]


def test_deterministic_output(config):
    candidates = [candidate()]
    assert pack_context(config, candidates) == pack_context(config, candidates)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_chars": 0},
        {"max_chars": 200001},
        {"max_chunks": 0},
        {"max_chunks": 101},
        {"max_lines_per_chunk": 0},
        {"max_lines_per_chunk": 501},
        {"max_chars_per_file": 0},
        {"max_chars_per_file": 100001},
    ],
)
def test_invalid_limits(config, kwargs):
    with pytest.raises(ValueError):
        pack_context(config, [candidate()], **kwargs)
