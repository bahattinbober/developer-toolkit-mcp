"""Tests for candidate-level evaluation metrics."""

import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1] / "benchmarks"),
)

from retrieval_metrics import (
    evaluate_retrieval,
    summarize_retrieval,
)


def test_first_rank():
    result = evaluate_retrieval(
        [("a.py", "target")],
        [("a.py", "target")],
    )

    assert result["hit_at_1"]
    assert result["reciprocal_rank"] == 1
    assert result["recall_at_50"] == 1


def test_missing_target():
    result = evaluate_retrieval(
        [("a.py", "other")],
        [("a.py", "target")],
    )

    assert result["ranks"] == [None]
    assert not result["hit_at_10"]
    assert result["reciprocal_rank"] == 0


def test_second_rank():
    result = evaluate_retrieval(
        [("a.py", "other"), ("a.py", "target")],
        [("a.py", "target")],
    )

    assert not result["hit_at_1"]
    assert result["hit_at_5"]
    assert result["reciprocal_rank"] == 0.5


def test_partial_recall():
    result = evaluate_retrieval(
        [("a.py", "first")],
        [("a.py", "first"), ("b.py", "second")],
    )

    assert result["recall_at_50"] == 0.5
    assert not result["all_targets_at_50"]


def test_all_targets():
    result = evaluate_retrieval(
        [("a.py", "first"), ("b.py", "second")],
        [("a.py", "first"), ("b.py", "second")],
    )

    assert result["all_targets_at_10"]
    assert result["all_targets_at_50"]


def test_file_identity():
    result = evaluate_retrieval(
        [("wrong.py", "target")],
        [("right.py", "target")],
    )

    assert result["ranks"] == [None]


def test_duplicate_results():
    result = evaluate_retrieval(
        [("a.py", "target")] * 3,
        [("a.py", "target")],
    )

    assert result["ranks"] == [1]


def test_rank_cutoff():
    results = [("a.py", f"other_{i}") for i in range(50)]

    results.append(("a.py", "target"))

    result = evaluate_retrieval(
        results,
        [("a.py", "target")],
    )

    assert result["ranks"] == [None]


def test_empty_results():
    result = evaluate_retrieval(
        [],
        [("a.py", "target")],
    )

    assert result["recall_at_50"] == 0


def test_empty_targets():
    with pytest.raises(ValueError):
        evaluate_retrieval([], [])


@pytest.mark.parametrize("limit", [0, -1, 501])
def test_invalid_limit(limit):
    with pytest.raises(ValueError):
        evaluate_retrieval(
            [],
            [("a.py", "target")],
            limit=limit,
        )


def test_summary():
    first = evaluate_retrieval(
        [("a.py", "target")],
        [("a.py", "target")],
    )

    second = evaluate_retrieval(
        [],
        [("a.py", "target")],
    )

    first["latency_ms"] = 10
    second["latency_ms"] = 20

    summary = summarize_retrieval([first, second])

    assert summary["cases"] == 2
    assert summary["hit_at_1"] == 0.5
    assert summary["recall_at_50"] == 0.5
    assert summary["latency_ms"] == 15


def test_empty_summary():
    with pytest.raises(ValueError):
        summarize_retrieval([])
