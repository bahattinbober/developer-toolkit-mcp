"""Tests for bounded workspace document collection."""

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.workspace import collect_documents


@pytest.fixture
def config(tmp_path):
    return ToolkitConfig(workspace=tmp_path)


def write_file(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_collect_python(config):
    write_file(config.workspace, "main.py", "def run():\n    pass\n")

    result = collect_documents(config)

    assert len(result.documents) == 1
    assert result.documents[0].name == "run"
    assert result.analyzed_files == 1


def test_nested_file(config):
    write_file(
        config.workspace,
        "src/agent.py",
        "def execute():\n    pass\n",
    )

    result = collect_documents(config)

    assert result.documents[0].file == "src/agent.py"


def test_non_python_file(config):
    write_file(config.workspace, "readme.txt", "hello")

    result = collect_documents(config)

    assert not result.documents
    assert result.skipped_files == 1


def test_hidden_file(config):
    write_file(
        config.workspace,
        ".hidden.py",
        "def hidden():\n    pass\n",
    )

    assert not collect_documents(config).documents


def test_ignored_directory(config):
    write_file(
        config.workspace,
        "node_modules/example.py",
        "def ignored():\n    pass\n",
    )

    assert not collect_documents(config).documents


def test_sensitive_filename(config):
    write_file(
        config.workspace,
        "secrets.py",
        "def secret():\n    pass\n",
    )

    assert not collect_documents(config).documents


@pytest.mark.parametrize("name", ["Secrets.py", "CREDENTIALS.py"])
def test_sensitive_filename_case_insensitive(config, name):
    write_file(config.workspace, name, "def secret():\n    pass\n")

    result = collect_documents(config)

    assert not result.documents
    assert result.skipped_files == 1


def test_invalid_python(config):
    write_file(config.workspace, "broken.py", "def broken(")

    result = collect_documents(config)

    assert result.parse_errors == 1
    assert not result.documents


def test_empty_workspace(config):
    result = collect_documents(config)

    assert not result.documents
    assert result.scanned_files == 0
    assert not result.truncated


def test_document_limit(config):
    write_file(
        config.workspace,
        "main.py",
        "def first():\n    pass\ndef second():\n    pass\n",
    )

    result = collect_documents(config, max_documents=1)

    assert len(result.documents) == 1
    assert result.truncated


def test_file_limit(config):
    write_file(config.workspace, "a.py", "def a():\n    pass\n")
    write_file(config.workspace, "b.py", "def b():\n    pass\n")

    limited = ToolkitConfig(
        workspace=config.workspace,
        max_files=1,
    )

    result = collect_documents(limited)

    assert result.scanned_files == 1
    assert result.truncated


def test_large_file(config):
    write_file(
        config.workspace,
        "large.py",
        "#" * 200,
    )

    limited = ToolkitConfig(
        workspace=config.workspace,
        max_file_size=100,
    )

    result = collect_documents(limited)

    assert result.skipped_files == 1
    assert not result.documents


def test_total_bytes_limit(config):
    write_file(
        config.workspace,
        "main.py",
        "def run():\n    pass\n",
    )

    result = collect_documents(config, max_total_bytes=5)

    assert result.truncated
    assert not result.documents


def test_document_chars_limit(config):
    write_file(
        config.workspace,
        "main.py",
        "def run():\n    pass\n",
    )

    result = collect_documents(config, max_document_chars=10)

    assert result.truncated
    assert not result.documents


def test_binary_file(config):
    (config.workspace / "binary.py").write_bytes(b"\x00\x01")

    result = collect_documents(config)

    assert result.skipped_files == 1


def test_non_utf8_source(config):
    (config.workspace / "latin.py").write_bytes(
        '# coding: latin-1\ndef hello():\n    """caf\xe9"""\n    pass\n'.encode(
            "latin-1"
        )
    )

    result = collect_documents(config)

    assert result.documents[0].docstring == "caf\xe9"


def test_symlink(config):
    target = write_file(
        config.workspace,
        "main.py",
        "def run():\n    pass\n",
    )

    (config.workspace / "link.py").symlink_to(target)

    result = collect_documents(config)

    assert len(result.documents) == 1


def test_deterministic_order(config):
    write_file(config.workspace, "b.py", "def b():\n    pass\n")
    write_file(config.workspace, "a.py", "def a():\n    pass\n")

    result = collect_documents(config)

    assert [doc.file for doc in result.documents] == [
        "a.py",
        "b.py",
    ]


def test_statistics(config):
    write_file(
        config.workspace,
        "main.py",
        "def run():\n    pass\n",
    )

    result = collect_documents(config)

    assert result.source_bytes > 0
    assert result.document_chars == sum(len(doc.text) for doc in result.documents)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_documents": 0},
        {"max_document_chars": 0},
        {"max_total_bytes": 0},
        {"max_source_chars": 99},
    ],
)
def test_invalid_limits(config, kwargs):
    with pytest.raises(ValueError):
        collect_documents(config, **kwargs)
