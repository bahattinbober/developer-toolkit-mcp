"""Tests for bounded source extraction."""

import json

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.source_extraction import (
    extract_source,
)


def extract(path, file="main.py", **kwargs):
    return json.loads(
        extract_source(
            ToolkitConfig(workspace=path),
            file,
            **kwargs,
        )
    )


def test_full_source(tmp_path):
    (tmp_path / "main.py").write_text("a = 1\nb = 2\n")

    result = extract(tmp_path)

    assert result["content"] == "a = 1\nb = 2"
    assert result["returned_lines"] == 2


def test_line_range(tmp_path):
    (tmp_path / "main.py").write_text("a\nb\nc\nd")

    result = extract(tmp_path, start_line=2, end_line=3)

    assert result["content"] == "b\nc"
    assert result["start_line"] == 2
    assert result["end_line"] == 3


def test_line_limit(tmp_path):
    (tmp_path / "main.py").write_text("a\nb\nc")

    result = extract(tmp_path, max_lines=2)

    assert result["returned_lines"] == 2
    assert result["line_limited"] is True
    assert result["truncated"] is True


def test_character_limit(tmp_path):
    (tmp_path / "main.py").write_text("abc\ndef")

    result = extract(tmp_path, max_chars=4)

    assert result["content"] == "abc"
    assert result["character_limited"] is True


def test_character_limit_exact(tmp_path):
    (tmp_path / "main.py").write_text("abc\ndef")

    result = extract(tmp_path, max_chars=7)

    assert result["content"] == "abc\ndef"
    assert result["truncated"] is False


def test_oversized_single_line(tmp_path):
    (tmp_path / "main.py").write_text("a" * 100)

    result = extract(tmp_path, max_chars=10)

    assert result["returned_lines"] == 0
    assert result["end_line"] is None
    assert result["character_limited"] is True


def test_empty_file(tmp_path):
    (tmp_path / "main.py").write_text("")

    result = extract(tmp_path)

    assert result["returned_lines"] == 0
    assert result["content"] == ""


def test_unicode_source(tmp_path):
    (tmp_path / "main.py").write_text("message = 'Türkçe karakterler'")

    assert "Türkçe" in extract(tmp_path)["content"]


def test_declared_encoding(tmp_path):
    (tmp_path / "main.py").write_bytes(b"# coding: latin-1\nname = 'caf\xe9'")

    assert "café" in extract(tmp_path)["content"]


def test_invalid_start_line(tmp_path):
    with pytest.raises(ValueError):
        extract(tmp_path, start_line=0)


def test_invalid_end_line(tmp_path):
    with pytest.raises(ValueError):
        extract(tmp_path, start_line=5, end_line=2)


def test_start_beyond_file(tmp_path):
    (tmp_path / "main.py").write_text("pass")

    with pytest.raises(ValueError):
        extract(tmp_path, start_line=2)


def test_invalid_line_limit(tmp_path):
    with pytest.raises(ValueError):
        extract(tmp_path, max_lines=501)


def test_invalid_character_limit(tmp_path):
    with pytest.raises(ValueError):
        extract(tmp_path, max_chars=32001)


def test_path_traversal(tmp_path):
    with pytest.raises(ValueError):
        extract(tmp_path, file="../external.py")


def test_absolute_path(tmp_path):
    with pytest.raises(ValueError):
        extract(tmp_path, file="/tmp/external.py")


def test_external_symlink(tmp_path):
    external = tmp_path / "external.py"
    external.write_text("secret = 1")

    workspace = tmp_path / "workspace"
    workspace.mkdir()

    (workspace / "main.py").symlink_to(external)

    with pytest.raises(ValueError):
        extract(workspace)


def test_internal_symlink(tmp_path):
    (tmp_path / "target.py").write_text("pass")

    (tmp_path / "main.py").symlink_to(tmp_path / "target.py")

    with pytest.raises(ValueError):
        extract(tmp_path)


def test_ignored_directory(tmp_path):
    with pytest.raises(ValueError):
        extract(tmp_path, file=".venv/main.py")


def test_sensitive_filename(tmp_path):
    with pytest.raises(ValueError):
        extract(tmp_path, file="secrets.py")


def test_unsupported_extension(tmp_path):
    with pytest.raises(ValueError):
        extract(tmp_path, file="config.json")


def test_binary_source(tmp_path):
    (tmp_path / "main.py").write_bytes(b"abc\x00def")

    with pytest.raises(ValueError):
        extract(tmp_path)


def test_file_size_limit(tmp_path):
    (tmp_path / "main.py").write_text("a" * 100)

    config = ToolkitConfig(
        workspace=tmp_path,
        max_file_size=10,
    )

    with pytest.raises(ValueError):
        extract_source(config, "main.py")


def test_source_not_executed(tmp_path):
    marker = tmp_path / "executed.txt"

    (tmp_path / "main.py").write_text(f"open({str(marker)!r}, 'w').write('executed')")

    extract(tmp_path)

    assert not marker.exists()
