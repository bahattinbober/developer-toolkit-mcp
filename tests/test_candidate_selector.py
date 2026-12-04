"""Tests for single-pass context candidate selection."""

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.candidate_selector import (
    select_candidates,
)
from developer_toolkit.context.task_analyzer import analyze_task


def select(root, task, limit=100, **kwargs):
    config = ToolkitConfig(workspace=root, **kwargs)
    return select_candidates(
        config,
        analyze_task(task),
        limit=limit,
    )


def test_empty_workspace(tmp_path):
    result = select(tmp_path, "Fix memory")
    assert result["candidates"] == []


def test_exact_identifier(tmp_path):
    (tmp_path / "main.py").write_text("def execute_tool():\n    pass\n")
    result = select(tmp_path, "Fix execute_tool")
    assert result["total_matches"] == 1
    assert result["candidates"][0]["name"] == "execute_tool"


def test_class_matching(tmp_path):
    (tmp_path / "memory.py").write_text("class MemoryManager:\n    pass\n")
    result = select(tmp_path, "Improve MemoryManager")
    assert result["candidates"][0]["kind"] == "class"


def test_qualified_name(tmp_path):
    (tmp_path / "agent.py").write_text(
        "class Agent:\n    def execute(self):\n        pass\n"
    )
    result = select(tmp_path, "Fix Agent.execute")
    assert result["candidates"][0]["qualified_name"] == "Agent.execute"


def test_explicit_file(tmp_path):
    (tmp_path / "main.py").write_text("def unrelated():\n    pass\n")
    result = select(tmp_path, "Refactor main.py")
    assert "explicit_file" in result["candidates"][0]["reasons"]


def test_unrelated_symbol(tmp_path):
    (tmp_path / "main.py").write_text("def calculate_price():\n    pass\n")
    result = select(tmp_path, "Fix memory")
    assert result["total_matches"] == 0


def test_exact_match_ranked_first(tmp_path):
    (tmp_path / "main.py").write_text(
        "def execute():\n    pass\ndef execute_tool():\n    pass\n"
    )
    result = select(tmp_path, "Fix execute_tool")
    assert result["candidates"][0]["name"] == "execute_tool"


def test_candidate_limit(tmp_path):
    (tmp_path / "main.py").write_text(
        "def memory_read():\n    pass\n"
        "def memory_write():\n    pass\n"
        "def memory_clear():\n    pass\n"
    )
    result = select(tmp_path, "memory", limit=2)
    assert result["total_matches"] == 3
    assert result["returned_candidates"] == 2
    assert result["results_limited"]


def test_ignored_directory(tmp_path):
    directory = tmp_path / ".venv"
    directory.mkdir()
    (directory / "main.py").write_text("def memory():\n    pass\n")
    result = select(tmp_path, "memory")
    assert result["total_matches"] == 0


def test_sensitive_file(tmp_path):
    (tmp_path / "secrets.py").write_text("def memory():\n    pass\n")
    result = select(tmp_path, "memory")
    assert result["total_matches"] == 0


def test_parse_error(tmp_path):
    (tmp_path / "broken.py").write_text("def invalid(")
    result = select(tmp_path, "memory")
    assert result["parse_errors"] == 1


def test_oversized_file(tmp_path):
    (tmp_path / "main.py").write_text("def memory():\n    pass\n")
    result = select(tmp_path, "memory", max_file_size=5)
    assert result["skipped_files"] == 1


def test_scan_limit(tmp_path):
    for name in ("a.py", "b.py", "c.py"):
        (tmp_path / name).write_text("def memory():\n    pass\n")
    result = select(tmp_path, "memory", max_files=1)
    assert result["scanned_files"] == 1
    assert result["truncated"]


def test_symlink_rejected(tmp_path):
    target = tmp_path / "secrets.py"
    target.write_text("def memory():\n    pass\n")
    (tmp_path / "alias.py").symlink_to(target)
    result = select(tmp_path, "memory")
    assert result["total_matches"] == 0


def test_deterministic_results(tmp_path):
    (tmp_path / "main.py").write_text("def memory():\n    pass\n")
    assert select(tmp_path, "memory") == select(tmp_path, "memory")


@pytest.mark.parametrize("limit", [0, -1, 501])
def test_invalid_limit(tmp_path, limit):
    with pytest.raises(ValueError):
        select(tmp_path, "memory", limit=limit)
