"""Command-line behaviour of the developer-toolkit-mcp entry point."""

import pytest

from developer_toolkit import server


def test_help_does_not_start_server(capsys, monkeypatch):
    monkeypatch.delenv("DEVTOOLKIT_WORKSPACE", raising=False)
    with pytest.raises(SystemExit) as exc:
        server.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "DEVTOOLKIT_WORKSPACE" in out and "stdio" in out


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        server.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.startswith("developer-toolkit-mcp ")


def test_missing_workspace_is_a_clear_error(capsys, monkeypatch):
    monkeypatch.delenv("DEVTOOLKIT_WORKSPACE", raising=False)
    assert server.main([]) == 2
    err = capsys.readouterr().err
    assert "configuration error" in err and "DEVTOOLKIT_WORKSPACE" in err
    assert "Traceback" not in err


def test_invalid_workspace_is_a_clear_error(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("DEVTOOLKIT_WORKSPACE", str(tmp_path / "missing"))
    assert server.main([]) == 2
    assert "configuration error" in capsys.readouterr().err


def test_unknown_tool_selection_is_a_clear_error(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv("DEVTOOLKIT_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("DEVTOOLKIT_TOOLS", "no_such_tool")
    assert server.main([]) == 2
    assert "configuration error" in capsys.readouterr().err


def test_unknown_argument_is_rejected():
    with pytest.raises(SystemExit) as exc:
        server.main(["--bogus"])
    assert exc.value.code == 2
