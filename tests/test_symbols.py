"""Tests for Python symbol extraction."""

import pytest

from developer_toolkit.tools.symbols import extract_symbols


def test_empty_source():
    assert extract_symbols("") == []


def test_function():
    result = extract_symbols("def hello(): pass")

    assert result[0]["name"] == "hello"
    assert result[0]["kind"] == "function"
    assert result[0]["qualified_name"] == "hello"
    assert result[0]["parent"] is None


def test_class():
    result = extract_symbols("class Example: pass")

    assert result[0]["kind"] == "class"


def test_method():
    result = extract_symbols("class Example:\n    def run(self): pass\n")

    method = result[1]

    assert method["kind"] == "method"
    assert method["qualified_name"] == "Example.run"
    assert method["parent"] == "Example"


def test_async_function():
    result = extract_symbols("async def run(): pass")

    assert result[0]["is_async"] is True


def test_async_method():
    result = extract_symbols("class Example:\n    async def run(self): pass\n")

    assert result[1]["kind"] == "method"
    assert result[1]["is_async"] is True


def test_nested_function():
    result = extract_symbols("def outer():\n    def inner(): pass\n")

    assert result[1]["qualified_name"] == "outer.inner"
    assert result[1]["kind"] == "function"


def test_nested_class():
    result = extract_symbols(
        "class Outer:\n    class Inner:\n        def run(self): pass\n"
    )

    assert result[2]["qualified_name"] == ("Outer.Inner.run")


def test_line_numbers():
    result = extract_symbols("\ndef hello():\n    return 1\n")

    assert result[0]["line"] == 2
    assert result[0]["end_line"] == 3


def test_duplicate_method_names():
    result = extract_symbols(
        "class First:\n"
        "    def run(self): pass\n"
        "class Second:\n"
        "    def run(self): pass\n"
    )

    methods = [item["qualified_name"] for item in result if item["kind"] == "method"]

    assert methods == ["First.run", "Second.run"]


def test_invalid_source():
    with pytest.raises(SyntaxError):
        extract_symbols("def ???")


def test_source_not_executed(tmp_path):
    marker = tmp_path / "executed.txt"

    extract_symbols(
        f"open({str(marker)!r}, 'w').write('executed')\ndef hello(): pass\n"
    )

    assert not marker.exists()
