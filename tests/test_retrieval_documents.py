"""Tests for semantic retrieval documents."""

import pytest

from developer_toolkit.retrieval.documents import (
    build_documents,
)


def test_function_document():
    docs = build_documents(
        "def hello():\n    return 42\n",
        "main.py",
    )

    assert len(docs) == 1
    assert docs[0].name == "hello"
    assert docs[0].kind == "function"


def test_docstring():
    docs = build_documents(
        'def run():\n    """Execute a task."""\n    pass\n',
        "main.py",
    )

    assert docs[0].docstring == "Execute a task."
    assert "Execute a task." in docs[0].text


def test_signature():
    docs = build_documents(
        "def add(x: int, y: int = 1) -> int:\n    return x + y\n",
        "main.py",
    )

    assert docs[0].signature == ("def add(x: int, y: int=1) -> int")


def test_class_method():
    docs = build_documents(
        "class Agent:\n    def execute(self):\n        pass\n",
        "agent.py",
    )

    assert len(docs) == 2
    assert docs[0].kind == "class"
    assert docs[1].kind == "method"
    assert docs[1].qualified_name == "Agent.execute"


def test_nested_function():
    docs = build_documents(
        "def outer():\n    def inner():\n        pass\n",
        "main.py",
    )

    assert docs[1].qualified_name == "outer.inner"
    assert docs[1].kind == "function"


def test_async_function():
    docs = build_documents(
        "async def run():\n    pass\n",
        "main.py",
    )

    assert docs[0].signature == "async def run()"


def test_source_lines():
    docs = build_documents(
        "\n\ndef run():\n    pass\n",
        "main.py",
    )

    assert docs[0].start_line == 3
    assert docs[0].end_line == 4


def test_source_limit():
    source = "def run():\n    return '" + "x" * 500 + "'\n"

    docs = build_documents(
        source,
        "main.py",
        max_source_chars=100,
    )

    assert len(docs[0].source) == 100


def test_stable_document_id():
    source = "def run():\n    pass\n"

    first = build_documents(source, "main.py")
    second = build_documents(source, "main.py")

    assert first[0].document_id == second[0].document_id


def test_different_files():
    source = "def run():\n    pass\n"

    first = build_documents(source, "a.py")
    second = build_documents(source, "b.py")

    assert first[0].document_id != second[0].document_id


def test_empty_source():
    assert build_documents("", "main.py") == []


def test_invalid_source():
    with pytest.raises(SyntaxError):
        build_documents("def broken(", "main.py")


def test_file_in_search_text():
    docs = build_documents(
        "def run():\n    pass\n",
        "scheduler/store.py",
    )

    assert "scheduler/store.py" in docs[0].text


@pytest.mark.parametrize("limit", [0, 99, 32001])
def test_invalid_limit(limit):
    with pytest.raises(ValueError):
        build_documents(
            "def run():\n    pass\n",
            "main.py",
            max_source_chars=limit,
        )
