"""Tests for read-only Git analysis."""

import json
import subprocess

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.git_tools import analyze_git


def git(path, *args):
    return subprocess.run(
        ["git", "-C", str(path), *args],
        capture_output=True,
        text=True,
        check=True,
    )


def analyze(path):
    return json.loads(analyze_git(ToolkitConfig(workspace=path)))


@pytest.fixture
def repository(tmp_path):
    git(tmp_path, "init", "-b", "main")
    git(tmp_path, "config", "user.name", "Test User")
    git(tmp_path, "config", "user.email", "test@example.com")
    git(tmp_path, "config", "commit.gpgsign", "false")

    return tmp_path


@pytest.fixture
def committed_repository(repository):
    (repository / "main.py").write_text("print('hello')")
    git(repository, "add", "main.py")
    git(repository, "commit", "-m", "Initial commit")

    return repository


def test_non_git_workspace(tmp_path):
    assert analyze(tmp_path)["is_git_repository"] is False


def test_empty_repository(repository):
    result = analyze(repository)

    assert result["is_git_repository"] is True
    assert result["total_commits"] == 0
    assert result["branch"] == "main"
    assert result["head"] is None


def test_commit_detection(committed_repository):
    result = analyze(committed_repository)

    assert result["total_commits"] == 1
    assert result["recent_commits"][0]["subject"] == "Initial commit"


def test_clean_repository(committed_repository):
    assert analyze(committed_repository)["is_clean"] is True


def test_modified_file(committed_repository):
    (committed_repository / "main.py").write_text("modified")

    result = analyze(committed_repository)

    assert result["is_clean"] is False
    assert result["changed_files"][0]["path"] == "main.py"


def test_untracked_file(committed_repository):
    (committed_repository / "new.py").touch()

    result = analyze(committed_repository)

    assert result["untracked_files"] == ["new.py"]
    assert result["is_clean"] is False


def test_detached_head(committed_repository):
    git(committed_repository, "checkout", "--detach", "HEAD")

    result = analyze(committed_repository)

    assert result["detached_head"] is True
    assert result["branch"] is None


def test_parent_repository_not_analyzed(committed_repository):
    nested = committed_repository / "nested"
    nested.mkdir()

    assert analyze(nested)["is_git_repository"] is False


def test_renamed_file(committed_repository):
    git(committed_repository, "mv", "main.py", "renamed.py")

    result = analyze(committed_repository)
    change = result["changed_files"][0]

    assert change["path"] == "renamed.py"
    assert change["original_path"] == "main.py"
