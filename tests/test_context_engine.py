"""Integration tests for the unified context engine."""

import json

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.engine import build_context


@pytest.fixture
def config(tmp_path):
    src = tmp_path / "src"
    src.mkdir()

    (src / "agent.py").write_text(
        "from tools import execute_tool\n"
        "\n"
        "class Agent:\n"
        "    def run(self):\n"
        "        def execute():\n"
        "            return execute_tool()\n"
        "        return execute()\n"
    )

    (src / "tools.py").write_text("def execute_tool():\n    return 42\n")

    return ToolkitConfig(workspace=tmp_path)


def test_build_context(config):
    result = build_context(config, "Fix execute_tool")

    assert result["schema_version"] == "1.0"
    assert result["context"]["total_chunks"] > 0


def test_task_preserved(config):
    result = build_context(config, "Fix execute_tool")
    assert result["task"] == "Fix execute_tool"


def test_task_analysis(config):
    result = build_context(config, "Fix execute_tool")
    assert "execute_tool" in result["analysis"]["identifiers"]


def test_character_budget(config):
    result = build_context(
        config,
        "Fix execute_tool",
        max_chars=50,
    )

    assert result["context"]["used_chars"] <= 50


def test_chunk_budget(config):
    result = build_context(
        config,
        "Fix execute_tool",
        max_chunks=1,
    )

    assert result["context"]["total_chunks"] <= 1


def test_candidate_limit(config):
    result = build_context(
        config,
        "Fix execute_tool",
        candidate_limit=1,
    )

    assert result["selection"]["returned_candidates"] <= 1


def test_dependencies_enabled(config):
    result = build_context(config, "Fix execute_tool")

    assert result["dependencies"]["status"] == "completed"


def test_dependencies_disabled(config):
    result = build_context(
        config,
        "Fix execute_tool",
        include_dependencies=False,
    )

    assert result["dependencies"]["status"] == "disabled"


def test_missing_source_root(config):
    result = build_context(
        config,
        "Fix execute_tool",
        source_root="missing",
    )

    assert result["dependencies"]["status"] == "source_root_missing"


def test_scope_expansion(config):
    result = build_context(
        config,
        "Fix Agent.run.execute",
        candidate_limit=1,
    )

    assert result["scope_expansion"]["total_expanded"] > 0


def test_empty_workspace(tmp_path):
    result = build_context(
        ToolkitConfig(workspace=tmp_path),
        "Fix memory",
    )

    assert result["context"]["total_chunks"] == 0


def test_no_matching_symbols(config):
    result = build_context(config, "unrelatedxyz")

    assert result["context"]["total_chunks"] == 0


def test_json_serializable(config):
    result = build_context(config, "Fix execute_tool")
    assert json.dumps(result)


def test_warnings_present(config):
    result = build_context(config, "Fix execute_tool")
    assert result["warnings"]


def test_deterministic_output(config):
    assert build_context(config, "Fix execute_tool") == build_context(
        config, "Fix execute_tool"
    )


def test_no_duplicate_lines(config):
    result = build_context(config, "Fix execute_tool")

    seen = set()

    for chunk in result["context"]["chunks"]:
        for line in range(
            chunk["start_line"],
            chunk["end_line"] + 1,
        ):
            key = (chunk["file"], line)
            assert key not in seen
            seen.add(key)


def test_empty_task(config):
    with pytest.raises(ValueError):
        build_context(config, "")


def test_external_source_root_rejected(config):
    with pytest.raises(ValueError):
        build_context(
            config,
            "Fix execute_tool",
            source_root="../",
        )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_chars": 0},
        {"max_chars": 200001},
        {"candidate_limit": 0},
        {"candidate_limit": 501},
        {"max_chunks": 0},
        {"max_chunks": 101},
    ],
)
def test_invalid_limits(config, kwargs):
    with pytest.raises(ValueError):
        build_context(
            config,
            "Fix execute_tool",
            **kwargs,
        )
