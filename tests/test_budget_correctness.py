"""Regression tests for context packing correctness (Stage 30.3.9).

The packer used to append zero-character chunks for blank lines left between
already packed class members; those chunks consumed chunk slots and coverage.
"""

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.budget import pack_context

BOX = (
    "class Box:\n"  # 1
    "    def first(self):\n"  # 2
    "        return 1\n"  # 3
    "\n"  # 4 blank
    "    def second(self):\n"  # 5
    "        return 2\n"  # 6
)

SPACES = (
    "class Spaces:\n"  # 1
    "    def a(self):\n"  # 2
    "        return 1\n"  # 3
    "    \n"  # 4 whitespace only
    "\t\n"  # 5 whitespace only
    "    def b(self):\n"  # 6
    "        return 2\n"  # 7
)

MAIN = "def first():\n    return 1\n\ndef second():\n    return 2\n"


@pytest.fixture
def config(tmp_path):
    (tmp_path / "box.py").write_text(BOX)
    (tmp_path / "spaces.py").write_text(SPACES)
    (tmp_path / "main.py").write_text(MAIN)
    (tmp_path / "short.py").write_text("x = 1\n")
    (tmp_path / "guard.py").write_text(
        "def check(user):\n    if not user.admin:\n        raise PermissionError\n"
    )
    return ToolkitConfig(workspace=tmp_path)


def candidate(file, start, end, score, name="symbol"):
    return {
        "file": file,
        "line": start,
        "end_line": end,
        "score": score,
        "qualified_name": name,
    }


def box_candidates():
    return [
        candidate("box.py", 2, 3, 100, "Box.first"),
        candidate("box.py", 5, 6, 90, "Box.second"),
        candidate("box.py", 1, 6, 80, "Box"),
    ]


def source_lines(config, file):
    return (config.workspace / file).read_text().splitlines()


def assert_chunks_match_source(config, result):
    for chunk in result["chunks"]:
        lines = source_lines(config, chunk["file"])
        expected = lines[chunk["start_line"] - 1 : chunk["end_line"]]

        assert chunk["content"].split("\n") == expected
        assert chunk["returned_lines"] == len(expected)
        assert chunk["character_count"] == len(chunk["content"])


def test_blank_residue_is_not_packed(config):
    result = pack_context(config, box_candidates())

    assert [(c["start_line"], c["end_line"]) for c in result["chunks"]] == [
        (2, 3),
        (5, 6),
        (1, 1),
    ]
    assert all(c["content"].strip() for c in result["chunks"])
    assert result["empty_ranges"] == 1
    assert_chunks_match_source(config, result)


def test_whitespace_only_residue_is_not_packed(config):
    result = pack_context(
        config,
        [
            candidate("spaces.py", 2, 3, 100),
            candidate("spaces.py", 6, 7, 90),
            candidate("spaces.py", 1, 7, 80),
        ],
    )

    assert [(c["start_line"], c["end_line"]) for c in result["chunks"]] == [
        (2, 3),
        (6, 7),
        (1, 1),
    ]
    assert result["empty_ranges"] == 1
    assert result["used_chars"] == sum(len(c["content"]) for c in result["chunks"])


def test_empty_residue_does_not_consume_chunk_limit(config):
    candidates = [*box_candidates(), candidate("short.py", 1, 1, 70)]

    result = pack_context(config, candidates, max_chunks=4)

    assert result["total_chunks"] == 4
    assert result["chunks"][-1]["file"] == "short.py"


def test_empty_residue_is_not_marked_covered(config):
    # The blank line 4 is not returned as a chunk, so a later candidate whose
    # range is exactly that line is still evaluated (and again yields nothing).
    candidates = [*box_candidates(), candidate("box.py", 4, 4, 70)]

    result = pack_context(config, candidates)

    assert result["empty_ranges"] == 2
    assert result["skipped_ranges"] == 0
    assert all(c["content"].strip() for c in result["chunks"])


def test_meaningful_short_lines_are_kept(config):
    result = pack_context(
        config,
        [
            candidate("short.py", 1, 1, 100),
            candidate("guard.py", 3, 3, 90),
            candidate("box.py", 3, 3, 80),
        ],
    )

    assert [c["content"] for c in result["chunks"]] == [
        "x = 1",
        "        raise PermissionError",
        "        return 1",
    ]
    assert result["empty_ranges"] == 0


def test_insufficient_budget_for_next_line_continues_with_others(config):
    # "def first():\n    return 1" is 25 chars; 5 remain, too few for
    # "def second():" (13) but enough for "x = 1" (5).
    result = pack_context(
        config,
        [
            candidate("main.py", 1, 2, 100),
            candidate("main.py", 4, 5, 90),
            candidate("short.py", 1, 1, 80),
        ],
        max_chars=30,
    )

    assert [(c["file"], c["start_line"]) for c in result["chunks"]] == [
        ("main.py", 1),
        ("short.py", 1),
    ]
    assert result["used_chars"] == 30
    assert result["limited"]
    assert result["skipped_ranges"] == 1


def test_zero_remaining_file_budget_continues_with_other_files(config):
    result = pack_context(
        config,
        [
            candidate("main.py", 1, 2, 100),
            candidate("main.py", 4, 5, 90),
            candidate("short.py", 1, 1, 80),
        ],
        max_chars_per_file=25,
    )

    assert [(c["file"], c["start_line"]) for c in result["chunks"]] == [
        ("main.py", 1),
        ("short.py", 1),
    ]
    assert result["limited"]


def test_only_returned_lines_are_covered(config):
    # The first extraction is line-limited to 1-2; the remaining 3-5 must stay
    # available to the next candidate and be packed without overlap.
    result = pack_context(
        config,
        [
            candidate("main.py", 1, 5, 100),
            candidate("main.py", 1, 5, 90),
        ],
        max_lines_per_chunk=2,
    )

    spans = [(c["start_line"], c["end_line"]) for c in result["chunks"]]
    assert spans == [(1, 2), (3, 4)]
    assert_chunks_match_source(config, result)


def test_overlapping_candidates_do_not_duplicate_lines(config):
    result = pack_context(
        config,
        [
            candidate("box.py", 1, 6, 100),
            candidate("box.py", 2, 3, 90),
            candidate("box.py", 3, 5, 80),
        ],
    )

    lines = [
        (c["file"], n)
        for c in result["chunks"]
        for n in range(c["start_line"], c["end_line"] + 1)
    ]
    assert len(lines) == len(set(lines))
    assert result["total_chunks"] == 1
    assert result["skipped_ranges"] == 2


def test_chunk_limit_with_meaningful_chunks(config):
    result = pack_context(config, box_candidates(), max_chunks=2)

    assert result["total_chunks"] == 2
    assert result["limited"]


def test_deterministic_with_empty_residue(config):
    first = pack_context(config, box_candidates(), max_chars=40)
    second = pack_context(config, list(reversed(box_candidates())), max_chars=40)

    assert first == second


@pytest.mark.parametrize("max_chars", range(1, 120))
@pytest.mark.parametrize("per_file", [1, 10, 30, 1000])
def test_budgets_never_violated(config, max_chars, per_file):
    candidates = [
        *box_candidates(),
        candidate("spaces.py", 1, 7, 75),
        candidate("main.py", 1, 5, 70),
        candidate("short.py", 1, 1, 60),
    ]

    result = pack_context(
        config,
        candidates,
        max_chars=max_chars,
        max_chars_per_file=per_file,
    )

    assert result["used_chars"] <= max_chars
    assert result["used_chars"] == sum(c["character_count"] for c in result["chunks"])

    usage = {}
    for chunk in result["chunks"]:
        usage[chunk["file"]] = usage.get(chunk["file"], 0) + chunk["character_count"]
        assert chunk["content"].strip()

    assert all(value <= per_file for value in usage.values())
    assert_chunks_match_source(config, result)
