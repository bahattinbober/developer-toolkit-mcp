"""Tests for conventional literal code search."""

import json
import os

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools import code_search as code_search_module
from developer_toolkit.tools.code_search import MAX_LINE_CHARS, search_code


def search(workspace, query="target", config=None, **kwargs):
    config = config or ToolkitConfig(workspace=workspace)
    output = search_code(config, query, **kwargs)
    return json.loads(output), output


def locations(result):
    return [(item["file"], item["line"]) for item in result["matches"]]


def test_returns_relative_paths_lines_and_text(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "mod.py").write_text("a = 1\n    value = target()\n")

    result, _ = search(tmp_path)

    assert result["matches"] == [
        {"file": "pkg/mod.py", "line": 2, "text": "value = target()"}
    ]
    assert result["files_with_matches"] == 1
    assert result["truncated"] is False
    assert result["truncation_reasons"] == []


def test_deterministic_order(tmp_path):
    for name in ("b.py", "a.py"):
        (tmp_path / name).write_text("target\nx\ntarget\n")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "c.py").write_text("target\n")

    first, _ = search(tmp_path)
    second, _ = search(tmp_path)

    assert locations(first) == [
        ("a.py", 1),
        ("a.py", 3),
        ("b.py", 1),
        ("b.py", 3),
        ("sub/c.py", 1),
    ]
    assert first == second


def test_case_insensitive_by_default(tmp_path):
    (tmp_path / "m.py").write_text("TARGET = 1\ntarget = 2\nother = 3\n")

    result, _ = search(tmp_path)

    assert locations(result) == [("m.py", 1), ("m.py", 2)]


def test_case_sensitive(tmp_path):
    (tmp_path / "m.py").write_text("TARGET = 1\ntarget = 2\n")

    result, _ = search(tmp_path, case_sensitive=True)

    assert locations(result) == [("m.py", 2)]
    assert result["case_sensitive"] is True


def test_literal_not_regex(tmp_path):
    (tmp_path / "m.py").write_text("x = a.b(c)\nx = aXb(c)\n")

    result, _ = search(tmp_path, query="a.b(")

    assert locations(result) == [("m.py", 1)]


def test_path_scope(tmp_path):
    (tmp_path / "inside").mkdir()
    (tmp_path / "inside" / "a.py").write_text("target\n")
    (tmp_path / "outside.py").write_text("target\n")

    result, _ = search(tmp_path, path="inside/")

    assert locations(result) == [("inside/a.py", 1)]
    assert result["path"] == "inside"


def test_dot_path_is_workspace(tmp_path):
    (tmp_path / "a.py").write_text("target\n")

    result, _ = search(tmp_path, path="./")

    assert result["path"] == "."
    assert locations(result) == [("a.py", 1)]


@pytest.mark.parametrize(
    ("path", "message"),
    [
        ("../", "workspace-relative"),
        ("/etc", "workspace-relative"),
        ("a/../../b", "workspace-relative"),
        (".git", "ignored"),
        ("node_modules", "ignored"),
        ("missing", "not found"),
        ("notes.txt", "Python source"),
        (".env", "ignored"),
        ("secrets.py", "sensitive"),
        ("file.py/x", "directory or a Python file"),
        ("", "directory or file"),
    ],
)
def test_invalid_paths(tmp_path, path, message):
    (tmp_path / "file.py").write_text("target\n")
    (tmp_path / "notes.txt").write_text("target\n")
    (tmp_path / ".env").write_text("target\n")
    (tmp_path / "secrets.py").write_text("target\n")

    with pytest.raises(ValueError, match=message):
        search(tmp_path, path=path)


def test_symlinked_scope_rejected(tmp_path):
    workspace = tmp_path / "ws"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    (outside / "secret.py").write_text("target\n")
    (workspace / "link").symlink_to(outside, target_is_directory=True)

    with pytest.raises(ValueError, match="Symbolic links"):
        search(workspace, path="link")


def test_symlinks_excluded_from_walk(tmp_path):
    workspace = tmp_path / "ws"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    (outside / "x.py").write_text("target\n")
    (workspace / "linked_dir").symlink_to(outside, target_is_directory=True)
    (workspace / "linked.py").symlink_to(outside / "x.py")
    (workspace / "real.py").write_text("target\n")

    result, _ = search(workspace)

    assert locations(result) == [("real.py", 1)]
    assert result["files_skipped"] == 1


def test_excludes_ignored_hidden_sensitive_and_non_python(tmp_path):
    for directory in (".git", "__pycache__", "node_modules", ".hidden", "venv"):
        (tmp_path / directory).mkdir()
        (tmp_path / directory / "a.py").write_text("target\n")

    (tmp_path / ".hidden.py").write_text("target\n")
    (tmp_path / "secrets.py").write_text("target\n")
    (tmp_path / "Credentials.PY").write_text("target\n")
    (tmp_path / "SECRETS.py").write_text("target\n")
    (tmp_path / "notes.txt").write_text("target\n")
    (tmp_path / ".env").write_text("target\n")
    (tmp_path / "ok.py").write_text("target\n")

    result, _ = search(tmp_path)

    assert locations(result) == [("ok.py", 1)]
    assert result["files_searched"] == 1


def test_binary_and_oversized_files_skipped(tmp_path):
    (tmp_path / "bin.py").write_bytes(b"target\x00\n")
    (tmp_path / "big.py").write_text("target\n" + "x" * 200)
    (tmp_path / "ok.py").write_text("target\n")

    config = ToolkitConfig(workspace=tmp_path, max_file_size=100)
    result, _ = search(tmp_path, config=config)

    assert locations(result) == [("ok.py", 1)]
    assert result["files_skipped"] == 2


def test_declared_encoding(tmp_path):
    (tmp_path / "latin.py").write_bytes(
        b"# -*- coding: latin-1 -*-\nname = 'caf\xe9 target'\n"
    )

    result, _ = search(tmp_path, query="café")

    assert result["matches"][0]["text"] == "name = 'café target'"


def test_undecodable_file_reported(tmp_path):
    (tmp_path / "bad.py").write_bytes(b"x = '\xff\xfe target'\n")
    (tmp_path / "ok.py").write_text("target\n")

    result, _ = search(tmp_path)

    assert locations(result) == [("ok.py", 1)]
    assert result["read_errors"] == 1
    assert result["error_files"] == ["bad.py"]


def test_unreadable_file_reported(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("root bypasses file permissions")

    locked = tmp_path / "locked.py"
    locked.write_text("target\n")
    locked.chmod(0)

    try:
        result, _ = search(tmp_path)
    finally:
        locked.chmod(0o600)

    assert result["read_errors"] == 1
    assert result["matches"] == []


def test_result_limit(tmp_path):
    (tmp_path / "m.py").write_text("target\n" * 10)

    result, _ = search(tmp_path, max_results=3)

    assert locations(result) == [("m.py", 1), ("m.py", 2), ("m.py", 3)]
    assert result["truncated"] is True
    assert result["truncation_reasons"] == ["max_results"]
    assert "notice" in result


def test_exact_result_count_is_not_truncated(tmp_path):
    (tmp_path / "m.py").write_text("target\n" * 3)

    result, _ = search(tmp_path, max_results=3)

    assert result["returned_matches"] == 3
    assert result["truncated"] is False


def test_output_budget_includes_metadata(tmp_path):
    lines = "".join(f"target_{i} = '{'x' * 150}'\n" for i in range(200))
    (tmp_path / "m.py").write_text(lines)

    result, output = search(tmp_path, max_results=200, max_output_chars=2000)

    assert len(output) <= 2000
    assert 0 < result["returned_matches"] < 200
    assert result["returned_matches"] == len(result["matches"])
    assert "max_output_chars" in result["truncation_reasons"]
    assert result["truncated"] is True


def test_file_limit(tmp_path):
    for index in range(5):
        (tmp_path / f"f{index}.py").write_text("target\n")

    config = ToolkitConfig(workspace=tmp_path, max_files=2)
    result, _ = search(tmp_path, config=config)

    assert result["files_searched"] == 2
    assert result["truncation_reasons"] == ["max_files"]


def test_total_byte_limit(tmp_path, monkeypatch):
    for index in range(3):
        (tmp_path / f"f{index}.py").write_text("target\n" + "x" * 40)

    monkeypatch.setattr(code_search_module, "MAX_TOTAL_BYTES", 100)
    result, _ = search(tmp_path)

    assert result["files_searched"] == 2
    assert result["truncation_reasons"] == ["max_total_bytes"]


def test_long_line_keeps_match_visible(tmp_path):
    line = "a" * 1000 + "target" + "b" * 1000
    (tmp_path / "m.py").write_text(line + "\n")

    result, _ = search(tmp_path)
    match = result["matches"][0]

    assert match["line_shortened"] is True
    assert "target" in match["text"]
    assert len(match["text"]) <= MAX_LINE_CHARS
    assert match["text"].startswith("...")
    assert match["text"].endswith("...")


def test_long_line_match_at_end(tmp_path):
    (tmp_path / "m.py").write_text("a" * 1000 + "target\n")

    result, _ = search(tmp_path)
    text = result["matches"][0]["text"]

    assert text.endswith("target")
    assert len(text) <= MAX_LINE_CHARS


def test_no_matches(tmp_path):
    (tmp_path / "m.py").write_text("nothing\n")

    result, _ = search(tmp_path)

    assert result["matches"] == []
    assert result["returned_matches"] == 0
    assert result["truncated"] is False


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"query": ""}, "non-empty"),
        ({"query": "   "}, "non-empty"),
        ({"query": "a\nb"}, "single line"),
        ({"query": "x" * 501}, "exceed"),
        ({"max_results": 0}, "max_results"),
        ({"max_results": 201}, "max_results"),
        ({"max_output_chars": 999}, "max_output_chars"),
        ({"max_output_chars": 32001}, "max_output_chars"),
    ],
)
def test_invalid_arguments(tmp_path, kwargs, message):
    arguments = {"query": "target", **kwargs}

    with pytest.raises(ValueError, match=message):
        search(tmp_path, **arguments)


def test_single_file_scope(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("target\nother\ntarget again\n")
    (tmp_path / "pkg" / "b.py").write_text("target\n")

    result, _ = search(tmp_path, path="pkg/a.py")

    assert result["path"] == "pkg/a.py"
    assert locations(result) == [("pkg/a.py", 1), ("pkg/a.py", 3)]
    assert result["files_searched"] == 1
    assert result["truncated"] is False


def test_single_file_scope_respects_max_results(tmp_path):
    (tmp_path / "a.py").write_text("target\n" * 5)

    result, _ = search(tmp_path, path="a.py", max_results=2)

    assert len(result["matches"]) == 2
    assert result["truncation_reasons"] == ["max_results"]


def test_single_file_scope_rejects_symlink(tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (tmp_path / "outside.py").write_text("target\n")
    (workspace / "link.py").symlink_to(tmp_path / "outside.py")

    with pytest.raises(ValueError, match="Symbolic links"):
        search(workspace, path="link.py")


@pytest.mark.parametrize(
    ("content", "message"),
    [(b"target\x00\n", "Binary"), (b"x" * 64, "size limit")],
)
def test_single_file_scope_reports_unreadable_file(tmp_path, content, message):
    (tmp_path / "a.py").write_bytes(content)
    config = ToolkitConfig(workspace=tmp_path, max_file_size=32)

    if message == "Binary":
        config = ToolkitConfig(workspace=tmp_path)

    with pytest.raises(ValueError, match=message):
        search(tmp_path, path="a.py", config=config)
