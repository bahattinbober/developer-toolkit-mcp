"""Tests for reciprocal rank fusion."""

import math

import pytest

from developer_toolkit.retrieval.fusion import (
    reciprocal_rank_fusion,
)

A = ("a.py", "alpha")
B = ("b.py", "beta")
C = ("c.py", "gamma")


def test_single_ranking():
    hits = reciprocal_rank_fusion({"semantic": [A, B, C]})

    assert [hit.file for hit in hits] == ["a.py", "b.py", "c.py"]


def test_score_formula():
    hits = reciprocal_rank_fusion(
        {
            "semantic": [A],
            "bm25": [B, A],
        }
    )

    assert hits[0].file == "a.py"
    assert hits[0].score == pytest.approx(1 / 61 + 1 / 62)


def test_consensus():
    hits = reciprocal_rank_fusion(
        {
            "semantic": [A, B],
            "bm25": [C, B],
            "ranked": [B],
        }
    )

    assert hits[0].file == "b.py"


def test_weighted_ranking():
    hits = reciprocal_rank_fusion(
        {
            "semantic": [A],
            "bm25": [B],
        },
        weights={"semantic": 2.0},
    )

    assert hits[0].file == "a.py"
    assert hits[0].score == pytest.approx(2 / 61)


def test_zero_weight():
    hits = reciprocal_rank_fusion(
        {"semantic": [A], "bm25": [B]},
        weights={"bm25": 0},
    )

    assert len(hits) == 1
    assert hits[0].file == "a.py"


def test_duplicate_symbol():
    hits = reciprocal_rank_fusion(
        {
            "semantic": [A, A, A],
        }
    )

    assert len(hits) == 1
    assert hits[0].score == pytest.approx(1 / 61)


def test_duplicate_keeps_original_rank():
    hits = reciprocal_rank_fusion(
        {
            "semantic": [A, A, B],
        }
    )

    assert hits[1].ranks["semantic"] == 3


def test_symbol_file_identity():
    hits = reciprocal_rank_fusion(
        {
            "semantic": [
                ("a.py", "run"),
                ("b.py", "run"),
            ]
        }
    )

    assert len(hits) == 2


def test_rank_metadata():
    hits = reciprocal_rank_fusion(
        {
            "semantic": [A, B],
            "bm25": [B, A],
        }
    )

    alpha = next(hit for hit in hits if hit.file == "a.py")

    assert alpha.ranks == {
        "bm25": 2,
        "semantic": 1,
    }


def test_deterministic_ties():
    first = reciprocal_rank_fusion(
        {
            "semantic": [A],
            "bm25": [B],
        }
    )

    second = reciprocal_rank_fusion(
        {
            "bm25": [B],
            "semantic": [A],
        }
    )

    assert first == second
    assert first[0].file == "a.py"


def test_limit():
    hits = reciprocal_rank_fusion(
        {"semantic": [A, B, C]},
        limit=2,
    )

    assert len(hits) == 2


def test_empty_rankings():
    assert reciprocal_rank_fusion({}) == []


def test_empty_method():
    hits = reciprocal_rank_fusion(
        {
            "semantic": [],
            "bm25": [A],
        }
    )

    assert len(hits) == 1


def test_all_weights_zero():
    assert (
        reciprocal_rank_fusion(
            {"semantic": [A]},
            weights={"semantic": 0},
        )
        == []
    )


def test_custom_k():
    hits = reciprocal_rank_fusion(
        {"semantic": [A]},
        k=10,
    )

    assert hits[0].score == pytest.approx(1 / 11)


def test_input_unchanged():
    rankings = {"semantic": [A, B]}

    reciprocal_rank_fusion(rankings)

    assert rankings == {"semantic": [A, B]}


@pytest.mark.parametrize("k", [0, -1, 10001])
def test_invalid_k(k):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion({}, k=k)


@pytest.mark.parametrize("limit", [0, -1, 501])
def test_invalid_limit(limit):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion({}, limit=limit)


@pytest.mark.parametrize("weight", [-1, math.inf, -math.inf, math.nan])
def test_invalid_weight(weight):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion(
            {"semantic": [A]},
            weights={"semantic": weight},
        )


def test_unknown_weight():
    with pytest.raises(ValueError):
        reciprocal_rank_fusion(
            {"semantic": [A]},
            weights={"unknown": 1},
        )


@pytest.mark.parametrize(
    "key",
    [
        ("a.py",),
        ("", "alpha"),
        ("a.py", ""),
        ("a.py", 123),
        "alpha",
    ],
)
def test_invalid_symbol_key(key):
    with pytest.raises(ValueError):
        reciprocal_rank_fusion({"semantic": [key]})
