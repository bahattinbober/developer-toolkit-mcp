"""Tests for workspace-wide symbol search."""

import json

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.symbol_search import search_symbols


def search(path, query, **kwargs):
    config = ToolkitConfig(workspace=path)
    return json.loads(search_symbols(config, query, **kwargs))


def test_empty_workspace(tmp_path):
    result = search(tmp_path, "hello")
    assert result["total_matches"] == 0
    assert result["results"] == []


def test_function_search(tmp_path):
    (tmp_path / "main.py").write_text("def hello(): pass")

    result = search(tmp_path, "hello")

    assert result["total_matches"] == 1
    assert result["results"][0]["kind"] == "function"


def test_partial_search(tmp_path):
    (tmp_path / "main.py").write_text(
        "def initialize_agent(): pass\ndef execute_agent(): pass\n"
    )

    assert search(tmp_path, "agent")["total_matches"] == 2


def test_exact_search(tmp_path):
    (tmp_path / "main.py").write_text("def run(): pass\ndef run_agent(): pass\n")

    result = search(tmp_path, "run", exact=True)

    assert result["total_matches"] == 1
    assert result["results"][0]["name"] == "run"


def test_case_insensitive_search(tmp_path):
    (tmp_path / "main.py").write_text("class Agent: pass")

    assert search(tmp_path, "agent")["total_matches"] == 1


def test_case_sensitive_search(tmp_path):
    (tmp_path / "main.py").write_text("class Agent: pass")

    result = search(tmp_path, "agent", case_sensitive=True)

    assert result["total_matches"] == 0


def test_class_filter(tmp_path):
    (tmp_path / "main.py").write_text("class Agent: pass\ndef agent(): pass\n")

    result = search(tmp_path, "agent", kind="class")

    assert result["total_matches"] == 1
    assert result["results"][0]["kind"] == "class"


def test_method_filter(tmp_path):
    (tmp_path / "main.py").write_text(
        "class Agent:\n    def run(self): pass\ndef run(): pass\n"
    )

    result = search(tmp_path, "run", kind="method")

    assert result["total_matches"] == 1
    assert result["results"][0]["qualified_name"] == "Agent.run"


def test_qualified_name(tmp_path):
    (tmp_path / "main.py").write_text("class Agent:\n    def execute(self): pass\n")

    result = search(tmp_path, "Agent.execute", exact=True)

    assert result["total_matches"] == 1


def test_multiple_files(tmp_path):
    (tmp_path / "a.py").write_text("def run(): pass")
    (tmp_path / "b.py").write_text("def run(): pass")

    assert search(tmp_path, "run")["total_matches"] == 2


def test_result_limit(tmp_path):
    (tmp_path / "main.py").write_text(
        "\n".join(f"def agent_{i}(): pass" for i in range(10))
    )

    result = search(tmp_path, "agent", limit=3)

    assert result["total_matches"] == 10
    assert result["returned_matches"] == 3
    assert result["results_limited"] is True


def test_empty_query(tmp_path):
    with pytest.raises(ValueError):
        search(tmp_path, " ")


def test_invalid_kind(tmp_path):
    with pytest.raises(ValueError):
        search(tmp_path, "agent", kind="invalid")


def test_invalid_limit(tmp_path):
    with pytest.raises(ValueError):
        search(tmp_path, "agent", limit=0)

    with pytest.raises(ValueError):
        search(tmp_path, "agent", limit=201)


def test_invalid_source(tmp_path):
    (tmp_path / "broken.py").write_text("def ???")

    result = search(tmp_path, "agent")

    assert result["parse_errors"] == 1


def test_ignored_directory(tmp_path):
    ignored = tmp_path / ".venv"
    ignored.mkdir()

    (ignored / "main.py").write_text("class Agent: pass")

    assert search(tmp_path, "Agent")["total_matches"] == 0


def test_external_symlink(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    external = tmp_path / "external.py"
    external.write_text("class Agent: pass")

    (workspace / "linked.py").symlink_to(external)

    assert search(workspace, "Agent")["total_matches"] == 0


def test_file_location(tmp_path):
    nested = tmp_path / "src"
    nested.mkdir()

    (nested / "main.py").write_text("\nclass Agent: pass")

    result = search(tmp_path, "Agent")

    assert result["results"][0]["file"] == "src/main.py"
    assert result["results"][0]["line"] == 2


def test_scan_limit(tmp_path):
    for index in range(5):
        (tmp_path / f"file_{index}.py").write_text("class Agent: pass")

    config = ToolkitConfig(
        workspace=tmp_path,
        max_files=2,
    )

    result = json.loads(search_symbols(config, "Agent"))

    assert result["total_matches"] == 2
    assert result["truncated"] is True


def test_source_not_executed(tmp_path):
    marker = tmp_path / "executed.txt"

    (tmp_path / "main.py").write_text(
        f"open({str(marker)!r}, 'w').write('executed')\nclass Agent: pass\n"
    )

    search(tmp_path, "Agent")

    assert not marker.exists()
