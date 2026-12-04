"""Tests for workspace-wide complexity analysis."""

import json

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.project_complexity import (
    analyze_project_complexity,
)


def analyze(path, top_n=20, **kwargs):
    config = ToolkitConfig(workspace=path, **kwargs)

    return json.loads(analyze_project_complexity(config, top_n))


def test_empty_workspace(tmp_path):
    result = analyze(tmp_path)

    assert result["total_functions"] == 0
    assert result["average_complexity"] == 0
    assert result["max_complexity"] == 0
    assert result["top_functions"] == []


def test_single_function(tmp_path):
    (tmp_path / "main.py").write_text("def simple():\n    return 1\n")

    result = analyze(tmp_path)

    assert result["total_functions"] == 1
    assert result["average_complexity"] == 1
    assert result["max_complexity"] == 1


def test_multiple_files(tmp_path):
    (tmp_path / "a.py").write_text("def first(): pass\n")
    (tmp_path / "b.py").write_text("def second(): pass\n")

    result = analyze(tmp_path)

    assert result["analyzed_files"] == 2
    assert result["total_functions"] == 2


def test_complexity_ranking(tmp_path):
    (tmp_path / "main.py").write_text(
        "def simple():\n"
        "    return 1\n"
        "def complex_function():\n"
        "    if x:\n"
        "        if y:\n"
        "            pass\n"
    )

    result = analyze(tmp_path)

    assert result["top_functions"][0]["name"] == ("complex_function")
    assert result["max_complexity"] == 3
    assert result["average_complexity"] == 2


def test_top_n_limit(tmp_path):
    (tmp_path / "main.py").write_text(
        "\n".join(f"def function_{i}(): pass" for i in range(10))
    )

    result = analyze(tmp_path, top_n=3)

    assert result["total_functions"] == 10
    assert len(result["top_functions"]) == 3


def test_invalid_top_n(tmp_path):
    with pytest.raises(ValueError):
        analyze(tmp_path, top_n=0)

    with pytest.raises(ValueError):
        analyze(tmp_path, top_n=101)


def test_distribution(tmp_path):
    (tmp_path / "main.py").write_text(
        "def simple(): pass\ndef moderate():\n" + "    if x: pass\n" * 5
    )

    result = analyze(tmp_path)

    assert result["distribution"]["low"] == 1
    assert result["distribution"]["moderate"] == 1


def test_invalid_python(tmp_path):
    (tmp_path / "broken.py").write_text("def ???")

    result = analyze(tmp_path)

    assert result["parse_errors"] == 1
    assert result["total_functions"] == 0


def test_ignored_directory(tmp_path):
    ignored = tmp_path / ".venv"
    ignored.mkdir()

    (ignored / "main.py").write_text("def hidden(): pass")

    assert analyze(tmp_path)["total_functions"] == 0


def test_external_symlink(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    external = tmp_path / "external.py"
    external.write_text("def external(): pass")

    (workspace / "linked.py").symlink_to(external)

    assert analyze(workspace)["total_functions"] == 0


def test_file_size_limit(tmp_path):
    (tmp_path / "large.py").write_text("def example(): pass\n" * 100)

    result = analyze(tmp_path, max_file_size=10)

    assert result["total_functions"] == 0
    assert result["skipped_files"] == 1


def test_scan_limit(tmp_path):
    for index in range(5):
        (tmp_path / f"file_{index}.py").write_text("def example(): pass")

    result = analyze(tmp_path, max_files=2)

    assert result["total_functions"] == 2
    assert result["truncated"] is True


def test_file_location(tmp_path):
    nested = tmp_path / "src"
    nested.mkdir()

    (nested / "main.py").write_text("\ndef example(): pass\n")

    result = analyze(tmp_path)

    function = result["top_functions"][0]

    assert function["file"] == "src/main.py"
    assert function["line"] == 2


def test_source_not_executed(tmp_path):
    marker = tmp_path / "executed.txt"

    (tmp_path / "main.py").write_text(
        f"open({str(marker)!r}, 'w').write('executed')\ndef example(): pass\n"
    )

    analyze(tmp_path)

    assert not marker.exists()
