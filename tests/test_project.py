"""Tests for source code analysis."""

import json

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.project import analyze_project


def test_empty_project(tmp_path):
    result = json.loads(
        analyze_project(ToolkitConfig(workspace=tmp_path))
    )

    assert result["total_files"] == 0
    assert result["total_lines"] == 0


def test_python_project(tmp_path):
    (tmp_path / "main.py").write_text("import os\nprint('hello')\n")

    result = json.loads(
        analyze_project(ToolkitConfig(workspace=tmp_path))
    )

    assert result["total_files"] == 1
    assert result["total_lines"] == 2
    assert result["languages"]["Python"]["files"] == 1


def test_multiple_languages(tmp_path):
    (tmp_path / "main.py").write_text("print('hello')")
    (tmp_path / "app.ts").write_text("const x = 1;")
    (tmp_path / "main.rs").write_text("fn main() {}")

    result = json.loads(
        analyze_project(ToolkitConfig(workspace=tmp_path))
    )

    assert result["total_files"] == 3
    assert set(result["languages"]) == {
        "Python", "TypeScript", "Rust"
    }


def test_ignored_directories(tmp_path):
    (tmp_path / "main.py").write_text("print('hello')")

    for name in [".git", ".venv", "node_modules", "build"]:
        directory = tmp_path / name
        directory.mkdir()
        (directory / "ignored.py").write_text("ignored")

    result = json.loads(
        analyze_project(ToolkitConfig(workspace=tmp_path))
    )

    assert result["total_files"] == 1


def test_sensitive_files_skipped(tmp_path):
    (tmp_path / "main.py").write_text("print('hello')")
    (tmp_path / "secrets.py").write_text("SECRET = 'private'")
    (tmp_path / ".env").write_text("TOKEN=private")

    result = json.loads(
        analyze_project(ToolkitConfig(workspace=tmp_path))
    )

    assert result["total_files"] == 1
    assert result["skipped_files"] == 2


def test_large_file_skipped(tmp_path):
    (tmp_path / "large.py").write_text("x" * 200)

    config = ToolkitConfig(
        workspace=tmp_path,
        max_file_size=100,
    )

    result = json.loads(analyze_project(config))

    assert result["total_files"] == 0
    assert result["skipped_files"] == 1


def test_scan_limit(tmp_path):
    for index in range(10):
        (tmp_path / f"file_{index}.py").write_text("x = 1")

    config = ToolkitConfig(
        workspace=tmp_path,
        max_files=3,
    )

    result = json.loads(analyze_project(config))

    assert result["total_files"] == 3
    assert result["truncated"] is True


def test_symlink_skipped(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    external = tmp_path / "external.py"
    external.write_text("private")

    (workspace / "link.py").symlink_to(external)

    result = json.loads(
        analyze_project(ToolkitConfig(workspace=workspace))
    )

    assert result["total_files"] == 0
    assert result["skipped_files"] == 1


def test_binary_file_skipped(tmp_path):
    (tmp_path / "binary.py").write_bytes(b"\x00\x01\x02")

    result = json.loads(
        analyze_project(ToolkitConfig(workspace=tmp_path))
    )

    assert result["total_files"] == 0
