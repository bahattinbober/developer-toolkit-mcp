"""Tests for dependency manifest analysis."""

import json

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.dependencies import analyze_dependencies


def analyze(path, **kwargs):
    config = ToolkitConfig(workspace=path, **kwargs)
    return json.loads(analyze_dependencies(config))


def test_empty_workspace(tmp_path):
    result = analyze(tmp_path)

    assert result["total_manifests"] == 0
    assert result["errors"] == []


def test_python_dependencies(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\ndependencies = ["fastapi>=0.100", "uvicorn"]\n'
    )

    result = analyze(tmp_path)
    dependencies = result["manifests"][0]["dependencies"]

    assert dependencies["runtime"] == ["fastapi>=0.100", "uvicorn"]


def test_python_development_dependencies(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        '[dependency-groups]\ndev = ["pytest", "ruff"]\n'
    )

    result = analyze(tmp_path)
    dependencies = result["manifests"][0]["dependencies"]

    assert dependencies["development"]["dev"] == ["pytest", "ruff"]


def test_requirements_dependencies(tmp_path):
    (tmp_path / "requirements.txt").write_text(
        "# Dependencies\nrequests==2.32.0\n\nnumpy>=2\n"
    )

    result = analyze(tmp_path)

    assert result["manifests"][0]["dependencies"]["runtime"] == [
        "requests==2.32.0",
        "numpy>=2",
    ]


def test_requirements_directives_not_followed(tmp_path):
    (tmp_path / "requirements.txt").write_text("-r ../external.txt\nrequests\n")

    result = analyze(tmp_path)
    dependencies = result["manifests"][0]["dependencies"]

    assert dependencies["runtime"] == ["requests"]
    assert dependencies["unresolved_directives"] == ["-r ../external.txt"]


def test_node_dependencies(tmp_path):
    (tmp_path / "package.json").write_text(
        json.dumps(
            {
                "dependencies": {"react": "^19.0.0"},
                "devDependencies": {"typescript": "^5.0.0"},
            }
        )
    )

    result = analyze(tmp_path)
    dependencies = result["manifests"][0]["dependencies"]

    assert dependencies["runtime"]["react"] == "^19.0.0"
    assert dependencies["development"]["typescript"] == "^5.0.0"


def test_rust_dependencies(tmp_path):
    (tmp_path / "Cargo.toml").write_text('[dependencies]\nserde = "1.0"\n')

    result = analyze(tmp_path)

    assert result["manifests"][0]["dependencies"]["runtime"] == {"serde": "1.0"}


def test_invalid_manifest(tmp_path):
    (tmp_path / "package.json").write_text("{invalid")

    result = analyze(tmp_path)

    assert result["total_manifests"] == 0
    assert len(result["errors"]) == 1


def test_external_symlink_ignored(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    external = tmp_path / "external.json"
    external.write_text('{"dependencies": {"secret": "1"}}')

    (workspace / "package.json").symlink_to(external)

    assert analyze(workspace)["total_manifests"] == 0


def test_manifest_size_limit(tmp_path):
    (tmp_path / "package.json").write_text("x" * 200)

    result = analyze(tmp_path, max_file_size=100)

    assert result["total_manifests"] == 0
    assert len(result["errors"]) == 1


def test_multiple_manifests(tmp_path):
    (tmp_path / "package.json").write_text("{}")
    (tmp_path / "pyproject.toml").write_text("[project]\n")
    (tmp_path / "Cargo.toml").write_text("[dependencies]\n")

    assert analyze(tmp_path)["total_manifests"] == 3
