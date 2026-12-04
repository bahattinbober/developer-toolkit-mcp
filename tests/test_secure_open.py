"""Tests for race-resistant workspace file access."""

import os

import pytest

from developer_toolkit.security.paths import WorkspaceAccessError
from developer_toolkit.security.secure_open import open_workspace_file


def test_open_regular_file(tmp_path):
    (tmp_path / "main.py").write_text("print('hello')")

    with open_workspace_file(tmp_path, "main.py") as fd:
        assert os.read(fd, 100) == b"print('hello')"


def test_open_nested_file(tmp_path):
    nested = tmp_path / "src"
    nested.mkdir()
    (nested / "main.py").write_text("pass")

    with open_workspace_file(tmp_path, "src/main.py") as fd:
        assert os.read(fd, 100) == b"pass"


def test_reject_parent_traversal(tmp_path):
    with (
        pytest.raises(WorkspaceAccessError),
        open_workspace_file(tmp_path, "../outside.py"),
    ):
        pass


def test_reject_external_symlink(tmp_path):
    external = tmp_path / "external.py"
    external.write_text("secret")

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    (workspace / "main.py").symlink_to(external)

    with pytest.raises(OSError), open_workspace_file(workspace, "main.py"):
        pass


def test_reject_symlink_directory(tmp_path):
    external = tmp_path / "external"
    external.mkdir()
    (external / "main.py").write_text("secret")

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    (workspace / "linked").symlink_to(external)

    with pytest.raises(OSError), open_workspace_file(workspace, "linked/main.py"):
        pass


def test_reject_directory_as_file(tmp_path):
    (tmp_path / "folder").mkdir()

    with (
        pytest.raises(WorkspaceAccessError),
        open_workspace_file(tmp_path, "folder"),
    ):
        pass


def test_open_file_survives_path_replacement(tmp_path):
    original = tmp_path / "main.py"
    original.write_text("original content")

    with open_workspace_file(tmp_path, "main.py") as fd:
        original.rename(tmp_path / "renamed.py")
        original.write_text("replacement content")

        assert os.read(fd, 100) == b"original content"
