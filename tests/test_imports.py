"""Tests for static Python import extraction."""

import pytest

from developer_toolkit.tools.imports import extract_imports


def test_empty_source():
    assert extract_imports("") == []


def test_simple_import():
    result = extract_imports("import os")

    assert result[0]["module"] == "os"
    assert result[0]["kind"] == "import"
    assert result[0]["level"] == 0


def test_multiple_imports():
    result = extract_imports("import os, sys")

    assert len(result) == 2
    assert result[0]["module"] == "os"
    assert result[1]["module"] == "sys"


def test_dotted_import():
    result = extract_imports("import package.module")

    assert result[0]["module"] == "package.module"


def test_import_alias():
    result = extract_imports("import numpy as np")

    assert result[0]["alias"] == "np"


def test_from_import():
    result = extract_imports("from pathlib import Path")

    assert result[0]["kind"] == "from"
    assert result[0]["module"] == "pathlib"
    assert result[0]["name"] == "Path"


def test_from_import_alias():
    result = extract_imports("from package import Agent as BaseAgent")

    assert result[0]["name"] == "Agent"
    assert result[0]["alias"] == "BaseAgent"


def test_relative_import():
    result = extract_imports("from .utils import helper")

    assert result[0]["level"] == 1
    assert result[0]["module"] == "utils"


def test_parent_relative_import():
    result = extract_imports("from ..core import Config")

    assert result[0]["level"] == 2
    assert result[0]["module"] == "core"


def test_relative_without_module():
    result = extract_imports("from . import config")

    assert result[0]["module"] == ""
    assert result[0]["name"] == "config"
    assert result[0]["level"] == 1


def test_wildcard_import():
    result = extract_imports("from package import *")

    assert result[0]["name"] == "*"


def test_nested_import():
    result = extract_imports("def run():\n    import json\n")

    assert result[0]["module"] == "json"
    assert result[0]["line"] == 2


def test_conditional_import():
    result = extract_imports("if condition:\n    import optional_module\n")

    assert result[0]["module"] == "optional_module"


def test_invalid_source():
    with pytest.raises(SyntaxError):
        extract_imports("import ???")


def test_source_not_executed(tmp_path):
    marker = tmp_path / "executed.txt"

    extract_imports(
        f"open({str(marker)!r}, 'w').write('executed')\nimport nonexistent_module\n"
    )

    assert not marker.exists()
