"""Tests for technology detection."""

import json

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.tech_stack import detect_tech_stack


def detect(path):
    return json.loads(detect_tech_stack(ToolkitConfig(workspace=path)))


def test_empty_workspace(tmp_path):
    assert detect(tmp_path)["total_technologies"] == 0


def test_python_detection(tmp_path):
    (tmp_path / "pyproject.toml").touch()

    result = detect(tmp_path)

    assert result["technologies"] == [
        {
            "name": "Python",
            "evidence": ["pyproject.toml"],
        }
    ]


def test_multiple_technologies(tmp_path):
    for name in [
        "package.json",
        "tsconfig.json",
        "next.config.ts",
    ]:
        (tmp_path / name).touch()

    result = detect(tmp_path)

    names = {item["name"] for item in result["technologies"]}

    assert names == {"Node.js", "TypeScript", "Next.js"}


def test_multiple_evidence_files(tmp_path):
    (tmp_path / "pyproject.toml").touch()
    (tmp_path / "requirements.txt").touch()

    result = detect(tmp_path)

    assert result["total_technologies"] == 1
    assert len(result["technologies"][0]["evidence"]) == 2


def test_github_actions_detection(tmp_path):
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").touch()

    result = detect(tmp_path)

    assert result["technologies"][0]["name"] == "GitHub Actions"


def test_terraform_detection(tmp_path):
    (tmp_path / "main.tf").touch()

    result = detect(tmp_path)

    assert result["technologies"][0]["name"] == "Terraform"


def test_external_symlink_ignored(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    external = tmp_path / "external.toml"
    external.touch()

    (workspace / "pyproject.toml").symlink_to(external)

    assert detect(workspace)["total_technologies"] == 0


def test_directory_not_detected_as_file(tmp_path):
    (tmp_path / "package.json").mkdir()

    assert detect(tmp_path)["total_technologies"] == 0


def test_nested_rust_project(tmp_path):
    nested = tmp_path / "rust" / "crates" / "core"
    nested.mkdir(parents=True)
    (nested / "Cargo.toml").write_text("")

    config = ToolkitConfig(workspace=tmp_path)
    result = json.loads(detect_tech_stack(config))

    assert result["technologies"] == [
        {
            "name": "Rust",
            "evidence": ["rust/crates/core/Cargo.toml"],
        }
    ]


def test_nested_frontend_project(tmp_path):
    frontend = tmp_path / "frontend"
    frontend.mkdir()

    for name in [
        "package.json",
        "tsconfig.json",
        "vite.config.ts",
    ]:
        (frontend / name).write_text("")

    config = ToolkitConfig(workspace=tmp_path)
    result = json.loads(detect_tech_stack(config))

    names = {item["name"] for item in result["technologies"]}

    assert names == {"Node.js", "TypeScript", "Vite"}


def test_nested_dockerfile(tmp_path):
    deploy = tmp_path / "deploy" / "docker"
    deploy.mkdir(parents=True)
    (deploy / "Dockerfile").write_text("")

    config = ToolkitConfig(workspace=tmp_path)
    result = json.loads(detect_tech_stack(config))

    assert result["technologies"] == [
        {
            "name": "Docker",
            "evidence": ["deploy/docker/Dockerfile"],
        }
    ]


def test_ignored_nested_directories(tmp_path):
    for name in [
        "node_modules",
        ".venv",
        "target",
        "build",
        ".git",
    ]:
        directory = tmp_path / name
        directory.mkdir()
        (directory / "package.json").write_text("")

    config = ToolkitConfig(workspace=tmp_path)
    result = json.loads(detect_tech_stack(config))

    assert result["total_technologies"] == 0


def test_nested_symlink_directory(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    external = tmp_path / "external"
    external.mkdir()

    (external / "Cargo.toml").write_text("")

    (workspace / "linked").symlink_to(external, target_is_directory=True)

    config = ToolkitConfig(workspace=workspace)
    result = json.loads(detect_tech_stack(config))

    assert result["total_technologies"] == 0


def test_technology_scan_limit(tmp_path):
    for index in range(5):
        (tmp_path / f"file_{index}.txt").write_text("")

    config = ToolkitConfig(
        workspace=tmp_path,
        max_files=2,
    )

    result = json.loads(detect_tech_stack(config))

    assert result["scanned_files"] == 2
    assert result["truncated"] is True
