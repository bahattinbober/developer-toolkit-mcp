"""Tests for static dependency graph construction."""

import json

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.dependency_graph import (
    analyze_dependency_graph,
    build_dependency_graph,
)


def create_project(path, files):
    for name, content in files.items():
        target = path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)

    return ToolkitConfig(workspace=path)


def test_empty_graph(tmp_path):
    (tmp_path / "src").mkdir()

    graph = build_dependency_graph(ToolkitConfig(workspace=tmp_path))

    assert graph["indexed_modules"] == 0
    assert graph["total_edges"] == 0


def test_internal_dependency(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/app/main.py": "import app.config",
            "src/app/config.py": "VALUE = 1",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["adjacency"]["app.main"] == ["app.config"]
    assert graph["total_edges"] == 1


def test_duplicate_imports(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/app/main.py": ("from app.config import A, B\nimport app.config\n"),
            "src/app/config.py": "A = B = 1",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["total_edges"] == 1
    assert graph["import_distribution"]["internal"] == 3


def test_relative_import(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/app/main.py": "from . import config",
            "src/app/config.py": "pass",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["adjacency"]["app.main"] == ["app.config"]


def test_standard_library(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/main.py": "import json",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["import_distribution"]["stdlib"] == 1
    assert graph["total_edges"] == 0


def test_external_candidate(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/main.py": "import requests",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["external_candidates"] == {"requests": 1}


def test_unresolved_import(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/app/main.py": "from .missing import A",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["import_distribution"]["unresolved"] == 1


def test_cycle_edges(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/a.py": "import b",
            "src/b.py": "import a",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["adjacency"] == {
        "a": ["b"],
        "b": ["a"],
    }


def test_self_import(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/a.py": "import a",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["total_edges"] == 0
    assert graph["self_import_records"] == 1


def test_invalid_source(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/broken.py": "def ???",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["parse_errors"] == 1
    assert graph["analyzed_modules"] == 0


def test_ignored_directory(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/main.py": "pass",
            "src/.venv/hidden.py": "pass",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["indexed_modules"] == 1


def test_external_symlink(tmp_path):
    config = create_project(
        tmp_path,
        {
            "workspace/src/main.py": "pass",
            "external.py": "pass",
        },
    )

    root = config.workspace / "workspace"

    (root / "src/linked.py").symlink_to(tmp_path / "external.py")

    graph = build_dependency_graph(ToolkitConfig(workspace=root))

    assert graph["indexed_modules"] == 1


def test_source_root_escape(tmp_path):
    with pytest.raises(ValueError):
        build_dependency_graph(
            ToolkitConfig(workspace=tmp_path),
            source_root="../",
        )


def test_scan_limit(tmp_path):
    create_project(tmp_path, {f"src/file_{i}.py": "pass" for i in range(5)})

    graph = build_dependency_graph(
        ToolkitConfig(
            workspace=tmp_path,
            max_files=2,
        )
    )

    assert graph["indexed_modules"] == 2
    assert graph["truncated"] is True


def test_module_collision(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/app.py": "pass",
            "src/app/__init__.py": "pass",
        },
    )

    graph = build_dependency_graph(config)

    assert graph["ambiguous_modules"] == ["app"]
    assert "app" not in graph["modules"]


def test_dependency_ranking(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/a.py": "import c",
            "src/b.py": "import c",
            "src/c.py": "pass",
        },
    )

    result = json.loads(analyze_dependency_graph(config))

    assert result["most_dependents"][0]["module"] == "c"
    assert result["most_dependents"][0]["count"] == 2


def test_summary_limit(tmp_path):
    config = create_project(
        tmp_path,
        {
            "src/a.py": "import c",
            "src/b.py": "import c",
            "src/c.py": "pass",
        },
    )

    result = json.loads(analyze_dependency_graph(config, top_n=1))

    assert len(result["most_dependencies"]) == 1
    assert "adjacency" not in result
    assert "modules" not in result


def test_source_not_executed(tmp_path):
    marker = tmp_path / "executed.txt"

    config = create_project(
        tmp_path,
        {
            "src/main.py": (f"open({str(marker)!r}, 'w').write('executed')"),
        },
    )

    build_dependency_graph(config)

    assert not marker.exists()
