"""Tests for static Python module resolution."""

import pytest

from developer_toolkit.tools.imports import extract_imports
from developer_toolkit.tools.module_resolver import (
    module_name_from_path,
    resolve_import,
)

INDEX = {
    "app": "src/app/__init__.py",
    "app.main": "src/app/main.py",
    "app.config": "src/app/config.py",
    "app.agents": "src/app/agents/__init__.py",
    "app.agents.runner": "src/app/agents/runner.py",
}


def resolve(
    source,
    current="app.main",
    is_package=False,
):
    declaration = extract_imports(source)[0]

    return resolve_import(
        declaration,
        current,
        is_package,
        INDEX,
    )


def test_module_name():
    assert module_name_from_path("src/app/main.py", "src") == "app.main"


def test_package_name():
    assert module_name_from_path("src/app/__init__.py", "src") == "app"


def test_nested_module_name():
    assert (
        module_name_from_path("src/app/agents/runner.py", "src") == "app.agents.runner"
    )


def test_root_module():
    assert module_name_from_path("main.py") == "main"


def test_invalid_extension():
    with pytest.raises(ValueError):
        module_name_from_path("main.txt")


def test_absolute_internal_import():
    result = resolve("import app.config")

    assert result["status"] == "internal"
    assert result["file"] == "src/app/config.py"


def test_from_symbol_import():
    result = resolve("from app.config import Config")

    assert result["module"] == "app.config"


def test_from_submodule_import():
    result = resolve("from app import config")

    assert result["module"] == "app.config"


def test_relative_import():
    result = resolve("from .config import Config")

    assert result["module"] == "app.config"


def test_relative_without_module():
    result = resolve("from . import config")

    assert result["module"] == "app.config"


def test_parent_relative_import():
    result = resolve(
        "from ..config import Config",
        current="app.agents.runner",
    )

    assert result["module"] == "app.config"


def test_package_relative_import():
    result = resolve(
        "from . import runner",
        current="app.agents",
        is_package=True,
    )

    assert result["module"] == "app.agents.runner"


def test_invalid_relative_import():
    result = resolve("from ...config import Config")

    assert result["status"] == "unresolved"
    assert result["reason"] == "invalid_relative_import"


def test_standard_library():
    result = resolve("import json")

    assert result["status"] == "stdlib"


def test_standard_library_submodule():
    result = resolve("import concurrent.futures")

    assert result["status"] == "stdlib"


def test_external_dependency_candidate():
    result = resolve("import requests")

    assert result["status"] == "external_candidate"


def test_missing_internal_module():
    result = resolve("import app.missing")

    assert result["status"] == "unresolved"


def test_missing_relative_module():
    result = resolve("from .missing import Config")

    assert result["status"] == "unresolved"


def test_wildcard_import():
    result = resolve("from app.config import *")

    assert result["module"] == "app.config"


def test_internal_module_priority():
    declaration = extract_imports("import json")[0]

    result = resolve_import(
        declaration,
        "main",
        False,
        {"json": "json.py"},
    )

    assert result["status"] == "internal"
