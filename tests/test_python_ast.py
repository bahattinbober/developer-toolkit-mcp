"""Tests for static Python structure analysis."""

import json

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.python_ast import (
    analyze_python_structure,
)


def analyze(path, **kwargs):
    config = ToolkitConfig(workspace=path, **kwargs)
    return json.loads(analyze_python_structure(config))


def test_empty_workspace(tmp_path):
    result = analyze(tmp_path)
    assert result["totals"]["files"] == 0


def test_function_detection(tmp_path):
    (tmp_path / "main.py").write_text("def hello():\n    return 1\n")
    assert analyze(tmp_path)["totals"]["functions"] == 1


def test_async_function_detection(tmp_path):
    (tmp_path / "main.py").write_text("async def hello():\n    return 1\n")
    result = analyze(tmp_path)
    assert result["totals"]["async_functions"] == 1
    assert result["totals"]["functions"] == 0


def test_class_detection(tmp_path):
    (tmp_path / "main.py").write_text(
        "class Example:\n    def method(self):\n        pass\n"
    )
    result = analyze(tmp_path)
    assert result["totals"]["classes"] == 1
    assert result["totals"]["functions"] == 1


def test_import_detection(tmp_path):
    (tmp_path / "main.py").write_text("import os\nfrom pathlib import Path\n")
    assert analyze(tmp_path)["totals"]["import_statements"] == 2


def test_invalid_python(tmp_path):
    (tmp_path / "broken.py").write_text("def ???")
    result = analyze(tmp_path)
    assert result["parse_errors"] == 1
    assert result["totals"]["files"] == 0


def test_source_is_not_executed(tmp_path):
    marker = tmp_path / "executed.txt"

    (tmp_path / "main.py").write_text(f"open({str(marker)!r}, 'w').write('executed')\n")

    result = analyze(tmp_path)

    assert result["totals"]["files"] == 1
    assert not marker.exists()


def test_external_symlink(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    external = tmp_path / "external.py"
    external.write_text("def secret(): pass")

    (workspace / "linked.py").symlink_to(external)

    assert analyze(workspace)["totals"]["files"] == 0


def test_ignored_directory(tmp_path):
    ignored = tmp_path / ".venv"
    ignored.mkdir()
    (ignored / "main.py").write_text("def hello(): pass")

    assert analyze(tmp_path)["totals"]["files"] == 0


def test_large_file(tmp_path):
    (tmp_path / "large.py").write_text("#" * 100)

    result = analyze(tmp_path, max_file_size=10)

    assert result["totals"]["files"] == 0


def test_scan_limit(tmp_path):
    for index in range(5):
        (tmp_path / f"file_{index}.py").write_text("pass")

    result = analyze(tmp_path, max_files=2)

    assert result["totals"]["files"] == 2
    assert result["truncated"] is True


def test_nested_functions(tmp_path):
    (tmp_path / "main.py").write_text("def outer():\n    def inner():\n        pass\n")

    assert analyze(tmp_path)["totals"]["functions"] == 2
