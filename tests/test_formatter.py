"""Tests for compact context serialization."""

import json

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.engine import build_context
from developer_toolkit.context.formatter import (
    format_compact_context,
)


@pytest.fixture
def result(tmp_path):
    (tmp_path / "main.py").write_text("def execute_tool():\n    return 42\n")

    return build_context(
        ToolkitConfig(workspace=tmp_path),
        "Fix execute_tool",
        include_dependencies=False,
    )


def test_valid_json(result):
    assert isinstance(
        json.loads(format_compact_context(result)),
        dict,
    )


def test_task_preserved(result):
    compact = json.loads(format_compact_context(result))
    assert compact["task"] == result["task"]


def test_source_preserved(result):
    compact = json.loads(format_compact_context(result))

    assert [chunk["code"] for chunk in compact["chunks"]] == [
        chunk["content"] for chunk in result["context"]["chunks"]
    ]


def test_line_ranges_preserved(result):
    compact = json.loads(format_compact_context(result))

    for original, chunk in zip(
        result["context"]["chunks"],
        compact["chunks"],
        strict=True,
    ):
        assert chunk["lines"] == [
            original["start_line"],
            original["end_line"],
        ]


def test_smaller_output(result):
    original = json.dumps(
        result,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    assert len(format_compact_context(result)) < len(original)


def test_budget_preserved(result):
    compact = json.loads(format_compact_context(result))

    assert compact["source_chars"] == (result["context"]["used_chars"])


def test_security_notice(result):
    compact = json.loads(format_compact_context(result))

    assert "untrusted data" in compact["notice"]


def test_dependency_limit(result):
    result["dependencies"]["related_modules"] = [
        {
            "module": f"module{i}",
            "file": f"module{i}.py",
        }
        for i in range(10)
    ]

    compact = json.loads(
        format_compact_context(
            result,
            max_dependencies=3,
        )
    )

    assert len(compact["related_modules"]) == 3


def test_no_dependencies(result):
    compact = json.loads(
        format_compact_context(
            result,
            max_dependencies=0,
        )
    )

    assert compact["related_modules"] == []


def test_scan_truncation_preserved(result):
    result["selection"]["truncated"] = True

    compact = json.loads(format_compact_context(result))

    assert compact["scan_truncated"]


def test_deterministic_output(result):
    assert format_compact_context(result) == format_compact_context(result)


@pytest.mark.parametrize("limit", [-1, 16])
def test_invalid_limit(result, limit):
    with pytest.raises(ValueError):
        format_compact_context(
            result,
            max_dependencies=limit,
        )
