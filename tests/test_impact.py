"""Tests for static change impact analysis."""

import json

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.impact import (
    analyze_change_impact,
    find_impacted_modules,
)


def test_isolated_module():
    assert find_impacted_modules({"a": []}, "a") == {}


def test_direct_dependency():
    graph = {"a": ["b"], "b": []}

    assert find_impacted_modules(graph, "b") == {"a": 1}


def test_indirect_dependency():
    graph = {
        "a": ["b"],
        "b": ["c"],
        "c": [],
    }

    assert find_impacted_modules(graph, "c") == {"b": 1, "a": 2}


def test_multiple_dependents():
    graph = {
        "a": ["c"],
        "b": ["c"],
        "c": [],
    }

    assert find_impacted_modules(graph, "c") == {"a": 1, "b": 1}


def test_shortest_distance():
    graph = {
        "a": ["b", "c"],
        "b": ["c"],
        "c": [],
    }

    assert find_impacted_modules(graph, "c") == {"a": 1, "b": 1}


def test_cycle():
    graph = {
        "a": ["b"],
        "b": ["c"],
        "c": ["a"],
    }

    result = find_impacted_modules(graph, "a")

    assert result == {"c": 1, "b": 2}
    assert "a" not in result


def test_depth_limit():
    graph = {
        "a": ["b"],
        "b": ["c"],
        "c": [],
    }

    assert find_impacted_modules(graph, "c", max_depth=1) == {"b": 1}


def test_unknown_target():
    with pytest.raises(ValueError):
        find_impacted_modules({"a": []}, "missing")


def test_invalid_depth():
    with pytest.raises(ValueError):
        find_impacted_modules({"a": []}, "a", max_depth=0)


def test_disconnected_module():
    graph = {
        "a": ["b"],
        "b": [],
        "c": [],
    }

    assert find_impacted_modules(graph, "b") == {"a": 1}


def test_large_graph():
    graph = {str(i): [str(i + 1)] for i in range(5000)}

    graph["5000"] = []

    result = find_impacted_modules(graph, "5000")

    assert len(result) == 5000
    assert result["0"] == 5000


def create_project(path):
    source = path / "src"
    source.mkdir()

    (source / "a.py").write_text("import b")
    (source / "b.py").write_text("import c")
    (source / "c.py").write_text("pass")

    return ToolkitConfig(workspace=path)


def test_workspace_impact(tmp_path):
    config = create_project(tmp_path)

    result = json.loads(analyze_change_impact(config, "c"))

    assert result["direct_dependents"] == 1
    assert result["indirect_dependents"] == 1
    assert result["total_impacted_modules"] == 2
    assert result["impact_percentage"] == 100
    assert result["maximum_distance"] == 2


def test_target_file_path(tmp_path):
    config = create_project(tmp_path)

    result = json.loads(analyze_change_impact(config, "src/c.py"))

    assert result["target_module"] == "c"


def test_result_limit(tmp_path):
    config = create_project(tmp_path)

    result = json.loads(analyze_change_impact(config, "c", limit=1))

    assert result["total_impacted_modules"] == 2
    assert result["returned_modules"] == 1
    assert result["results_limited"] is True


def test_invalid_limit(tmp_path):
    config = create_project(tmp_path)

    with pytest.raises(ValueError):
        analyze_change_impact(config, "c", limit=0)


def test_workspace_depth_limit(tmp_path):
    config = create_project(tmp_path)

    result = json.loads(analyze_change_impact(config, "c", max_depth=1))

    assert result["total_impacted_modules"] == 1
    assert result["indirect_dependents"] == 0


def test_workspace_unknown_module(tmp_path):
    config = create_project(tmp_path)

    with pytest.raises(ValueError):
        analyze_change_impact(config, "missing")


def test_input_not_modified():
    graph = {"a": ["b"], "b": []}

    find_impacted_modules(graph, "b")

    assert graph == {"a": ["b"], "b": []}
