"""The launcher must not import modules from the (untrusted) working directory."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "scripts" / "run_mcp.sh"


@pytest.mark.skipif(
    not (ROOT / ".venv" / "bin" / "python").exists(), reason="needs the project venv"
)
def test_launcher_ignores_modules_in_working_directory(tmp_path):
    marker = tmp_path / "MARKER"
    (tmp_path / "json.py").write_text(
        f"import pathlib\npathlib.Path({str(marker)!r}).write_text('executed')\n"
        "raise SystemExit('workspace module imported')\n"
    )
    result = subprocess.run(
        ["/bin/bash", str(LAUNCHER)],
        cwd=tmp_path,
        env={
            "PATH": "/usr/bin:/bin",
            "HOME": str(tmp_path),
            "DEVTOOLKIT_WORKSPACE": str(tmp_path),
        },
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert not marker.exists(), result.stderr
    assert "workspace module imported" not in result.stderr
    assert result.returncode == 0, result.stderr


def test_launcher_sets_safe_path():
    text = LAUNCHER.read_text()
    assert "PYTHONSAFEPATH=1" in text
    assert " -P " in text or " -P\\" in text or "-P \\" in text
    assert sys.version_info >= (3, 11)
