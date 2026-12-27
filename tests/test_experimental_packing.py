"""Tests for experimental packing options and the availability report
(Stages 30.3.10-30.3.12). Production defaults must stay unchanged."""

import json
import random

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.availability import (
    REPORT_NOTICE,
    build_availability_report,
)
from developer_toolkit.context.budget import DiversityConfig, pack_context
from developer_toolkit.context.engine import build_context
from developer_toolkit.context.formatter import format_compact_context


def body(name, count):
    return f"def {name}():\n" + "".join(
        f"    step_{i} = run('{name}', {i})\n" for i in range(count)
    )


@pytest.fixture
def config(tmp_path):
    (tmp_path / "a.py").write_text(
        body("a1", 4) + "\n" + body("a2", 4) + "\n" + body("a3", 4)
    )
    (tmp_path / "b.py").write_text(body("b1", 4))
    (tmp_path / "big.py").write_text(body("big", 60))
    (tmp_path / "klass.py").write_text(
        "class K:\n    def m1(self):\n        return 1\n\n"
        "    def m2(self):\n        return 2\n"
    )
    return ToolkitConfig(workspace=tmp_path)


def cand(file, line, end, rank, name, **extra):
    return {
        "file": file,
        "line": line,
        "end_line": end,
        "score": 1000 - rank,
        "rank": rank,
        "qualified_name": name,
        **extra,
    }


def multi_file():
    return [
        cand("a.py", 1, 5, 1, "a1"),
        cand("a.py", 7, 11, 2, "a2"),
        cand("a.py", 13, 17, 3, "a3"),
        cand("b.py", 1, 5, 4, "b1"),
    ]


def lines_of(config, file):
    return (config.workspace / file).read_text().splitlines()


def assert_exact(config, result):
    for chunk in result["chunks"]:
        expected = lines_of(config, chunk["file"])[
            chunk["start_line"] - 1 : chunk["end_line"]
        ]
        assert chunk["content"].split("\n") == expected
        assert chunk["content"].strip()


# --- matched-window packing ------------------------------------------------


def window_candidate(rank=1, **overrides):
    values = {"match_start_line": 41, "match_end_line": 50}
    values.update(overrides)
    return cand("big.py", 1, 61, rank, "big", **values)


def test_match_windows_packs_the_matched_window(config):
    result = pack_context(config, [window_candidate()], match_windows=True)

    (chunk,) = result["chunks"]
    assert (chunk["start_line"], chunk["end_line"]) == (41, 50)
    assert chunk["partial_symbol"] is True
    assert chunk["symbol_lines"] == [1, 61]
    assert_exact(config, result)


def test_symbol_head_packing_ignores_match_fields(config):
    plain = pack_context(config, [cand("big.py", 1, 61, 1, "big")])
    with_fields = pack_context(config, [window_candidate()])

    assert plain == with_fields
    assert with_fields["chunks"][0]["start_line"] == 1
    assert "partial_symbol" not in with_fields["chunks"][0]


def test_match_outside_symbol_falls_back_to_symbol(config):
    result = pack_context(
        config,
        [window_candidate(match_start_line=70, match_end_line=80)],
        match_windows=True,
    )

    assert result["chunks"][0]["start_line"] == 1
    assert "partial_symbol" not in result["chunks"][0]


def test_whole_symbol_match_is_not_partial(config):
    result = pack_context(
        config,
        [cand("b.py", 1, 5, 1, "b1", match_start_line=1, match_end_line=5)],
        match_windows=True,
    )

    assert "partial_symbol" not in result["chunks"][0]


def test_matched_window_and_symbol_candidate_do_not_duplicate(config):
    result = pack_context(
        config,
        [window_candidate(), cand("big.py", 1, 61, 2, "big")],
        match_windows=True,
    )

    seen = [
        n for c in result["chunks"] for n in range(c["start_line"], c["end_line"] + 1)
    ]
    assert len(seen) == len(set(seen))


# --- diversity-aware packing ------------------------------------------------


def order(result):
    return [c["symbol"] for c in result["chunks"]]


def test_default_strategy_is_unchanged(config):
    baseline = pack_context(config, multi_file())

    assert baseline == pack_context(config, multi_file(), strategy="rank")
    assert order(baseline) == ["a1", "a2", "a3", "b1"]


def test_diverse_promotes_other_file_without_dropping_same_file(config):
    result = pack_context(
        config,
        multi_file(),
        strategy="diverse",
        diversity=DiversityConfig(file_penalty=3, family_penalty=0, residue_penalty=0),
    )

    # a2: position 1 + 3 = 4 > b1: position 3, so b1 moves up; a2 and a3 stay.
    assert order(result) == ["a1", "b1", "a2", "a3"]
    assert_exact(config, result)


def test_diverse_has_no_quota_for_single_file_tasks(config):
    single = multi_file()[:3]
    rank = pack_context(config, single)
    diverse = pack_context(config, single, strategy="diverse")

    assert order(diverse) == order(rank)
    assert diverse["used_chars"] == rank["used_chars"]


def test_position_gap_larger_than_penalty_keeps_rank_order(config):
    # Penalties are in positions: a2 (position 1 + 0.5) still precedes b1 (2).
    candidates = [*multi_file()[:2], cand("b.py", 1, 5, 30, "b1")]
    result = pack_context(
        config,
        candidates,
        strategy="diverse",
        diversity=DiversityConfig(
            file_penalty=0.5, family_penalty=0, residue_penalty=0
        ),
    )

    assert order(result) == ["a1", "a2", "b1"]


def test_residue_penalty_defers_mostly_covered_parent(config):
    candidates = [
        cand("klass.py", 2, 3, 1, "K.m1"),
        cand("klass.py", 1, 6, 2, "K"),
        cand("klass.py", 5, 6, 3, "K.m2"),
        cand("b.py", 1, 5, 4, "b1"),
    ]
    result = pack_context(
        config,
        candidates,
        strategy="diverse",
        diversity=DiversityConfig(file_penalty=0, family_penalty=0, residue_penalty=10),
    )

    # Without the penalty K's residue would come second.
    assert order(result)[:2] == ["K.m1", "K.m2"]


def test_diverse_is_deterministic(config):
    candidates = multi_file()
    first = pack_context(config, candidates, strategy="diverse")
    shuffled = candidates[:]
    random.Random(7).shuffle(shuffled)

    assert pack_context(config, shuffled, strategy="diverse") == first


@pytest.mark.parametrize("max_chars", [1, 30, 75, 160, 400])
@pytest.mark.parametrize("per_file", [20, 90, 1000])
@pytest.mark.parametrize("strategy", ["rank", "diverse"])
@pytest.mark.parametrize("match_windows", [False, True])
def test_experimental_options_respect_budgets(
    config, max_chars, per_file, strategy, match_windows
):
    candidates = [*multi_file(), window_candidate(rank=5)]
    result = pack_context(
        config,
        candidates,
        max_chars=max_chars,
        max_chars_per_file=per_file,
        max_chunks=4,
        strategy=strategy,
        match_windows=match_windows,
    )

    assert result["used_chars"] <= max_chars
    assert result["total_chunks"] <= 4
    usage = {}
    for chunk in result["chunks"]:
        usage[chunk["file"]] = usage.get(chunk["file"], 0) + chunk["character_count"]
    assert all(value <= per_file for value in usage.values())
    assert_exact(config, result)


def test_invalid_strategy_options(config):
    with pytest.raises(ValueError):
        pack_context(config, multi_file(), strategy="random")

    with pytest.raises(ValueError):
        pack_context(config, multi_file(), diversity=DiversityConfig())

    with pytest.raises(ValueError):
        DiversityConfig(file_penalty=-1)


# --- availability report ----------------------------------------------------


def report_for(config, candidates, **kwargs):
    package = pack_context(config, candidates, **kwargs)
    report = build_availability_report(
        package,
        candidates,
        method="semantic",
        max_chunks=kwargs.get("max_chunks", 20),
        index_info={
            "representation": "symbol",
            "generation": 3,
            "built_at": 1_000_000.0,
        },
        now=1_000_090.0,
        max_omitted=2,
    )
    return package, report


def scored(candidates):
    for index, candidate in enumerate(candidates):
        candidate["semantic_score"] = 0.8 - index * 0.01234567
    return candidates


def test_report_selected_matches_chunks(config):
    candidates = scored(multi_file())
    package, report = report_for(config, candidates)

    assert [e["lines"] for e in report["selected"]] == [
        [c["start_line"], c["end_line"]] for c in package["chunks"]
    ]
    assert [e["rank"] for e in report["selected"]] == [1, 2, 3, 4]
    assert report["selected"][1]["similarity"] == round(0.8 - 0.01234567, 4)
    assert report["omitted"] == [] and report["omitted_total"] == 0
    assert report["index"]["age_seconds"] == 90
    assert report["index"]["generation"] == 3
    assert report["notice"] == REPORT_NOTICE
    assert "not calibrated" in report["similarity_note"]


def test_report_lists_bounded_omitted_candidates_in_rank_order(config):
    candidates = scored(multi_file())
    package, report = report_for(config, candidates, max_chunks=1)

    assert package["total_chunks"] == 1
    assert report["omitted_total"] == 3
    assert [o["rank"] for o in report["omitted"]] == [2, 3]  # bounded to 2
    assert report["omitted"][0] == {
        "file": "a.py",
        "symbol": "a2",
        "lines": [7, 11],
        "rank": 2,
        "similarity": round(0.8 - 0.01234567, 4),
    }
    assert report["limits"]["chunk_limit_reached"] is True
    assert report["limits"]["limited"] is True


def test_fully_covered_candidates_are_not_omitted(config):
    candidates = [cand("klass.py", 1, 6, 1, "K"), cand("klass.py", 2, 3, 2, "K.m1")]
    _, report = report_for(config, candidates)

    assert report["omitted_total"] == 0


def test_partial_window_is_reported(config):
    _, report = report_for(config, [window_candidate()], match_windows=True)

    assert report["selected"][0]["symbol_lines"] == [1, 61]


def test_report_without_similarity_has_no_similarity_note(config):
    package = pack_context(config, multi_file(), max_chunks=1)
    report = build_availability_report(
        package, multi_file(), method="bm25", max_chunks=1
    )

    assert "similarity_note" not in report
    assert report["omitted"][0]["similarity"] is None
    assert report["index"] == {"method": "bm25"}


def test_report_names_are_truncated_and_list_is_bounded(config):
    long = [cand("a.py", 7, 11, r, "x" * 500) for r in range(2, 40)]
    package = pack_context(config, multi_file()[:1], max_chunks=1)
    report = build_availability_report(
        package, [multi_file()[0], *long], method="semantic", max_chunks=1
    )

    assert len(report["omitted"]) == 10
    assert all(len(o["symbol"]) == 160 for o in report["omitted"])
    assert len(json.dumps(report["omitted"])) < 10 * 300

    with pytest.raises(ValueError):
        build_availability_report(
            package, long, method="semantic", max_chunks=1, max_omitted=26
        )


def test_report_makes_no_sufficiency_or_confidence_claims(config):
    _, report = report_for(config, scored(multi_file()), max_chunks=1)
    keys = json.dumps(report).lower()

    assert '"confidence"' not in keys
    assert '"sufficient"' not in keys
    assert "is not a confidence" in report["similarity_note"]


def test_formatter_and_build_context_defaults_are_unchanged(config):
    default = build_context(config, "run step", include_dependencies=False)
    explicit = build_context(
        config,
        "run step",
        include_dependencies=False,
        match_windows=False,
        packing_strategy="rank",
        availability_report=False,
    )

    assert "availability" not in default
    assert default["context"] == explicit["context"]
    assert format_compact_context(default) == format_compact_context(explicit)
    assert "availability" not in json.loads(format_compact_context(default))


def test_build_context_attaches_report_when_requested(config):
    result = build_context(
        config, "run step", include_dependencies=False, availability_report=True
    )
    compact = json.loads(format_compact_context(result))

    assert compact["availability"]["index"] == {"method": "lexical"}
    assert len(compact["availability"]["selected"]) == len(compact["chunks"])
