import os

import pytest

from developer_toolkit.security.paths import WorkspaceAccessError
from developer_toolkit.security.secure_open import read_workspace_bytes


def test_reads_regular_file(tmp_path):
    (tmp_path / "a.py").write_bytes(b"x = 1\n")
    assert read_workspace_bytes(tmp_path, "a.py", 100) == b"x = 1\n"


def test_oversized_returns_none(tmp_path):
    (tmp_path / "a.py").write_bytes(b"x" * 101)
    assert read_workspace_bytes(tmp_path, "a.py", 100) is None


def test_symlink_rejected(tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("SECRET = 1\n")
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "link.py").symlink_to(outside)
    with pytest.raises(OSError):
        read_workspace_bytes(workspace, "link.py", 100)


def test_symlinked_parent_rejected(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "m.py").write_text("SECRET = 1\n")
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "pkg").symlink_to(outside, target_is_directory=True)
    with pytest.raises(OSError):
        read_workspace_bytes(workspace, "pkg/m.py", 100)


def test_fifo_does_not_block(tmp_path):
    os.mkfifo(tmp_path / "pipe.py")
    with pytest.raises(WorkspaceAccessError):
        read_workspace_bytes(tmp_path, "pipe.py", 100)


def test_analyze_project_total_bytes_bound(tmp_path, monkeypatch):
    import json

    from developer_toolkit.config import ToolkitConfig
    from developer_toolkit.tools import project

    for index in range(5):
        (tmp_path / f"m{index}.py").write_text("x = 1\n" * 100)
    monkeypatch.setattr(project, "MAX_TOTAL_BYTES", 1000)
    result = json.loads(project.analyze_project(ToolkitConfig(workspace=tmp_path)))
    assert result["truncated"] is True
    assert result["total_files"] < 5
