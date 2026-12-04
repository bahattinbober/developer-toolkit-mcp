"""Tests for deterministic coding task analysis."""

import pytest

from developer_toolkit.context.task_analyzer import (
    analyze_task,
    split_identifier,
)


def test_extract_snake_case():
    result = analyze_task("Fix execute_tool behavior")
    assert "execute_tool" in result.identifiers
    assert "execute" in result.keywords
    assert "tool" in result.keywords


def test_extract_pascal_case():
    result = analyze_task("Improve MemoryManager initialization")
    assert "MemoryManager" in result.identifiers
    assert "memory" in result.keywords
    assert "manager" in result.keywords


def test_extract_qualified_name():
    result = analyze_task("Fix Orchestrator.execute")
    assert "Orchestrator.execute" in result.identifiers


def test_extract_file_path():
    result = analyze_task("Refactor src/core/config.py")
    assert "src/core/config.py" in result.file_paths


def test_extract_quoted_identifier():
    result = analyze_task("Fix `execute` behavior")
    assert "execute" in result.identifiers


def test_remove_stop_words():
    result = analyze_task("Please fix the function")
    assert result.keywords == ()


def test_remove_duplicate_keywords():
    result = analyze_task("memory memory Memory")
    assert result.keywords.count("memory") == 1


def test_turkish_task():
    result = analyze_task("MemoryManager sınıfı içinde cache mekanizmasını geliştir")
    assert "MemoryManager" in result.identifiers
    assert "cache" in result.keywords
    assert "geliştir" not in result.keywords


def test_empty_task():
    with pytest.raises(ValueError):
        analyze_task("   ")


def test_oversized_task():
    with pytest.raises(ValueError):
        analyze_task("x" * 10001)


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_limit(limit):
    with pytest.raises(ValueError):
        analyze_task("Fix memory", max_terms=limit)


def test_keyword_limit():
    result = analyze_task(
        "memory cache storage database network",
        max_terms=2,
    )
    assert len(result.keywords) == 2


def test_identifier_limit():
    result = analyze_task(
        "first_tool second_tool third_tool",
        max_terms=2,
    )
    assert len(result.identifiers) == 2


def test_split_snake_case():
    assert split_identifier("execute_tool") == ["execute", "tool"]


def test_split_pascal_case():
    assert split_identifier("MemoryManager") == ["Memory", "Manager"]


def test_split_acronym():
    assert split_identifier("HTTPClient") == ["HTTP", "Client"]


def test_deterministic_result():
    task = "Improve Orchestrator.execute_tool performance"
    assert analyze_task(task) == analyze_task(task)
