"""Tests for bounded context dependency expansion."""

import pytest

from developer_toolkit.context.dependency_expansion import (
    build_reverse_graph,
    expand_dependencies,
    walk_relationships,
)


@pytest.fixture
def graph():
    return {
        "modules": {
            "agent": "src/agent.py",
            "tools": "src/tools.py",
            "config": "src/config.py",
            "cli": "src/cli.py",
            "types": "src/types.py",
        },
        "adjacency": {
            "agent": ["tools", "config"],
            "tools": ["types"],
            "config": [],
            "cli": ["agent"],
            "types": [],
        },
        "truncated": False,
        "parse_errors": 0,
    }


def candidate(file="src/agent.py", score=100):
    return {
        "file": file,
        "score": score,
        "line": 1,
    }


def names(result):
    return {item["module"] for item in result["related_modules"]}


def test_reverse_graph(graph):
    reverse = build_reverse_graph(graph["adjacency"])
    assert reverse["agent"] == ["cli"]
    assert reverse["tools"] == ["agent"]


def test_direct_dependencies(graph):
    result = expand_dependencies(graph, [candidate()])
    assert {"tools", "config"} <= names(result)


def test_direct_dependents(graph):
    result = expand_dependencies(graph, [candidate()])
    assert "cli" in names(result)


def test_depth_one(graph):
    result = expand_dependencies(graph, [candidate()], max_depth=1)
    assert "types" not in names(result)


def test_depth_two(graph):
    result = expand_dependencies(graph, [candidate()], max_depth=2)
    assert "types" in names(result)


def test_disable_dependents(graph):
    result = expand_dependencies(
        graph,
        [candidate()],
        include_dependents=False,
    )
    assert "cli" not in names(result)


def test_seed_not_returned_as_dependency(graph):
    result = expand_dependencies(graph, [candidate()])
    assert "agent" not in names(result)


def test_duplicate_seeds(graph):
    result = expand_dependencies(
        graph,
        [candidate(score=100), candidate(score=80)],
    )
    assert len(result["seed_modules"]) == 1


def test_result_limit(graph):
    result = expand_dependencies(graph, [candidate()], limit=1)
    assert result["returned_modules"] == 1
    assert result["results_limited"]


def test_seed_limit(graph):
    result = expand_dependencies(
        graph,
        [
            candidate("src/agent.py", 100),
            candidate("src/tools.py", 80),
        ],
        max_seeds=1,
    )
    assert len(result["seed_modules"]) == 1


def test_unmapped_file(graph):
    result = expand_dependencies(graph, [candidate("tests/test_agent.py")])
    assert result["related_modules"] == []
    assert result["unmapped_files"] == ["tests/test_agent.py"]


def test_empty_candidates(graph):
    result = expand_dependencies(graph, [])
    assert result["related_modules"] == []


def test_cycle_handling():
    adjacency = {
        "a": ["b"],
        "b": ["c"],
        "c": ["a"],
    }

    assert walk_relationships(adjacency, "a", 3) == {"b": 1, "c": 2}


def test_shortest_distance():
    adjacency = {
        "a": ["b", "c"],
        "b": ["c"],
        "c": [],
    }

    assert walk_relationships(adjacency, "a", 3)["c"] == 1


def test_distance_penalty(graph):
    result = expand_dependencies(graph, [candidate()], max_depth=2)

    scores = {item["module"]: item["score"] for item in result["related_modules"]}

    assert scores["tools"] > scores["types"]


def test_dependency_priority(graph):
    result = expand_dependencies(graph, [candidate()])

    scores = {item["module"]: item["score"] for item in result["related_modules"]}

    assert scores["tools"] > scores["cli"]


def test_deterministic_output(graph):
    assert expand_dependencies(graph, [candidate()]) == expand_dependencies(
        graph, [candidate()]
    )


def test_graph_truncation_preserved(graph):
    graph["truncated"] = True
    result = expand_dependencies(graph, [candidate()])
    assert result["graph_truncated"]


def test_parse_errors_preserved(graph):
    graph["parse_errors"] = 2
    result = expand_dependencies(graph, [candidate()])
    assert result["graph_parse_errors"] == 2


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_depth": 0},
        {"max_depth": 4},
        {"max_seeds": 0},
        {"max_seeds": 21},
        {"limit": 0},
        {"limit": 101},
    ],
)
def test_invalid_limits(graph, kwargs):
    with pytest.raises(ValueError):
        expand_dependencies(graph, [candidate()], **kwargs)
