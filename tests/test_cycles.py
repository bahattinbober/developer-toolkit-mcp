"""Tests for circular dependency detection."""

import json

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.cycles import (
    analyze_circular_dependencies,
    find_circular_dependencies,
    find_strongly_connected_components,
)


def test_empty_graph():
    assert find_circular_dependencies({}) == []


def test_single_node():
    assert (
        find_circular_dependencies(
            {
                "a": [],
            }
        )
        == []
    )


def test_acyclic_graph():
    graph = {
        "a": ["b"],
        "b": ["c"],
        "c": [],
    }

    assert find_circular_dependencies(graph) == []


def test_two_node_cycle():
    graph = {
        "a": ["b"],
        "b": ["a"],
    }

    assert find_circular_dependencies(graph) == [
        ["a", "b"],
    ]


def test_three_node_cycle():
    graph = {
        "a": ["b"],
        "b": ["c"],
        "c": ["a"],
    }

    assert find_circular_dependencies(graph) == [
        ["a", "b", "c"],
    ]


def test_disconnected_cycles():
    graph = {
        "a": ["b"],
        "b": ["a"],
        "c": ["d"],
        "d": ["c"],
    }

    assert find_circular_dependencies(graph) == [
        ["a", "b"],
        ["c", "d"],
    ]


def test_self_loop():
    assert find_circular_dependencies(
        {
            "a": ["a"],
        }
    ) == [["a"]]


def test_cycle_with_outgoing_dependency():
    graph = {
        "a": ["b"],
        "b": ["a", "c"],
        "c": [],
    }

    assert find_circular_dependencies(graph) == [
        ["a", "b"],
    ]


def test_overlapping_cycles():
    graph = {
        "a": ["b"],
        "b": ["a", "c"],
        "c": ["b"],
    }

    assert find_circular_dependencies(graph) == [
        ["a", "b", "c"],
    ]


def test_missing_target_node():
    graph = {"a": ["b"]}

    components = find_strongly_connected_components(graph)

    assert {frozenset(group) for group in components} == {
        frozenset(["a"]),
        frozenset(["b"]),
    }


def test_large_graph_without_recursion():
    graph = {str(i): [str(i + 1)] for i in range(5000)}

    graph["5000"] = []

    assert find_circular_dependencies(graph) == []


def test_large_cycle():
    graph = {str(i): [str((i + 1) % 3000)] for i in range(3000)}

    result = find_circular_dependencies(graph)

    assert len(result) == 1
    assert len(result[0]) == 3000


def test_input_not_modified():
    graph = {"a": ["b"], "b": ["a"]}

    find_circular_dependencies(graph)

    assert graph == {
        "a": ["b"],
        "b": ["a"],
    }


def create_project(path, files):
    source = path / "src"
    source.mkdir()

    for name, content in files.items():
        (source / name).write_text(content)

    return ToolkitConfig(workspace=path)


def test_workspace_cycle(tmp_path):
    config = create_project(
        tmp_path,
        {
            "a.py": "import b",
            "b.py": "import a",
            "c.py": "pass",
        },
    )

    result = json.loads(analyze_circular_dependencies(config))

    assert result["circular_groups"] == 1
    assert result["affected_modules"] == 2
    assert result["largest_group_size"] == 2
    assert result["affected_percentage"] == 66.67
    assert result["groups"][0]["internal_edges"] == 2


def test_workspace_without_cycles(tmp_path):
    config = create_project(
        tmp_path,
        {
            "a.py": "import b",
            "b.py": "pass",
        },
    )

    result = json.loads(analyze_circular_dependencies(config))

    assert result["circular_groups"] == 0
    assert result["affected_modules"] == 0


def test_group_limit(tmp_path):
    config = create_project(
        tmp_path,
        {
            "a.py": "import b",
            "b.py": "import a",
            "c.py": "import d",
            "d.py": "import c",
        },
    )

    result = json.loads(analyze_circular_dependencies(config, limit=1))

    assert result["circular_groups"] == 2
    assert result["returned_groups"] == 1
    assert result["results_limited"] is True


def test_member_limit(tmp_path):
    config = create_project(
        tmp_path,
        {
            "a.py": "import b",
            "b.py": "import c",
            "c.py": "import a",
        },
    )

    result = json.loads(analyze_circular_dependencies(config, max_members=2))

    group = result["groups"][0]

    assert group["size"] == 3
    assert len(group["members"]) == 2
    assert group["members_limited"] is True


def test_invalid_limit(tmp_path):
    config = ToolkitConfig(workspace=tmp_path)

    with pytest.raises(ValueError):
        analyze_circular_dependencies(config, limit=0)


def test_invalid_member_limit(tmp_path):
    config = ToolkitConfig(workspace=tmp_path)

    with pytest.raises(ValueError):
        analyze_circular_dependencies(config, max_members=101)


def test_self_import_reported_separately(tmp_path):
    config = create_project(
        tmp_path,
        {
            "a.py": "import a",
        },
    )

    result = json.loads(analyze_circular_dependencies(config))

    assert result["self_import_records"] == 1
    assert result["circular_groups"] == 0
