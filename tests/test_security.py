"""Tests for workspace path restrictions."""

import pytest

from developer_toolkit.security.paths import (
    WorkspaceAccessError,
    resolve_safe_path,
    resolve_workspace,
)


def test_valid_workspace(tmp_path):
    assert resolve_workspace(tmp_path) == tmp_path.resolve()


def test_workspace_cannot_be_file(tmp_path):
    file = tmp_path / "example.py"
    file.write_text("print('hello')")

    with pytest.raises(WorkspaceAccessError):
        resolve_workspace(file)


def test_missing_workspace(tmp_path):
    with pytest.raises(FileNotFoundError):
        resolve_workspace(tmp_path / "missing")


def test_valid_file_inside_workspace(tmp_path):
    file = tmp_path / "main.py"
    file.write_text("print('hello')")

    assert resolve_safe_path(tmp_path, "main.py") == file.resolve()


def test_path_traversal_blocked(tmp_path):
    with pytest.raises(WorkspaceAccessError):
        resolve_safe_path(tmp_path, "../secret.txt")


def test_absolute_external_path_blocked(tmp_path):
    with pytest.raises(WorkspaceAccessError):
        resolve_safe_path(tmp_path, "/etc/passwd")


def test_symlink_escape_blocked(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    secret = tmp_path / "secret.txt"
    secret.write_text("private")

    link = workspace / "link.txt"
    link.symlink_to(secret)

    with pytest.raises(WorkspaceAccessError):
        resolve_safe_path(workspace, "link.txt")


def test_nested_path_allowed(tmp_path):
    folder = tmp_path / "src"
    folder.mkdir()

    file = folder / "main.py"
    file.write_text("print('hello')")

    assert resolve_safe_path(
        tmp_path, "src/main.py"
    ) == file.resolve()
