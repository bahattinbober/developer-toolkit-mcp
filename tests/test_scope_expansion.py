"""Tests for lexical scope expansion."""

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.scope_expansion import expand_scopes
from developer_toolkit.tools.symbols import extract_symbols


@pytest.fixture
def workspace(tmp_path):
    source = (
        "class Agent:\n"
        "    def run(self):\n"
        "        def execute():\n"
        "            return 1\n"
        "        return execute()\n"
    )

    (tmp_path / "agent.py").write_text(source)

    candidates = [
        {
            "file": "agent.py",
            **symbol,
            "score": 100,
        }
        for symbol in extract_symbols(source)
    ]

    return ToolkitConfig(workspace=tmp_path), candidates


def test_direct_parent(workspace):
    config, candidates = workspace

    result = expand_scopes(config, [candidates[-1]], max_parents=1)

    assert result["total_expanded"] == 1
    assert result["candidates"][0]["qualified_name"] == "Agent.run"


def test_multiple_parents(workspace):
    config, candidates = workspace

    result = expand_scopes(config, [candidates[-1]])

    assert result["total_expanded"] == 2


def test_parent_priority(workspace):
    config, candidates = workspace

    result = expand_scopes(config, [candidates[-1]])

    assert result["candidates"][0]["score"] == 90
    assert result["candidates"][1]["score"] == 45


def test_no_duplicate_candidates(workspace):
    config, candidates = workspace

    result = expand_scopes(config, candidates)

    assert result["total_expanded"] == 0


def test_top_level_symbol(workspace):
    config, candidates = workspace

    result = expand_scopes(config, [candidates[0]])

    assert result["total_expanded"] == 0


def test_empty_candidates(workspace):
    config, _ = workspace

    assert expand_scopes(config, [])["candidates"] == []


def test_missing_file(workspace):
    config, candidates = workspace

    candidate = {
        **candidates[-1],
        "file": "missing.py",
    }

    result = expand_scopes(config, [candidate])

    assert result["extraction_errors"] == 1


def test_traversal_rejected(workspace):
    config, candidates = workspace

    candidate = {
        **candidates[-1],
        "file": "../outside.py",
    }

    result = expand_scopes(config, [candidate])

    assert result["extraction_errors"] == 1


def test_deterministic_output(workspace):
    config, candidates = workspace

    assert expand_scopes(config, [candidates[-1]]) == expand_scopes(
        config, [candidates[-1]]
    )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_seeds": 0},
        {"max_seeds": 21},
        {"max_parents": 0},
        {"max_parents": 6},
    ],
)
def test_invalid_limits(workspace, kwargs):
    config, candidates = workspace

    with pytest.raises(ValueError):
        expand_scopes(config, candidates, **kwargs)
