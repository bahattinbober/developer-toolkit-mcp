"""Tests for toolkit runtime configuration."""

from dataclasses import FrozenInstanceError

import pytest

from developer_toolkit.config import ToolkitConfig


def test_workspace_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "DEVTOOLKIT_WORKSPACE", str(tmp_path)
    )

    config = ToolkitConfig.from_env()

    assert config.workspace == tmp_path.resolve()


def test_missing_workspace_env(monkeypatch):
    monkeypatch.delenv(
        "DEVTOOLKIT_WORKSPACE", raising=False
    )

    with pytest.raises(ValueError):
        ToolkitConfig.from_env()


def test_invalid_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv(
        "DEVTOOLKIT_WORKSPACE",
        str(tmp_path / "missing"),
    )

    with pytest.raises(FileNotFoundError):
        ToolkitConfig.from_env()


def test_default_limits(tmp_path):
    config = ToolkitConfig(workspace=tmp_path)

    assert config.max_file_size == 2 * 1024 * 1024
    assert config.max_files == 20000


def test_config_is_immutable(tmp_path):
    config = ToolkitConfig(workspace=tmp_path)

    with pytest.raises(FrozenInstanceError):
        config.workspace = tmp_path.parent
