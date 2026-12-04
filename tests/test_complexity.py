"""Tests for Python complexity estimation."""

import pytest

from developer_toolkit.tools.complexity import (
    analyze_functions,
    complexity_grade,
)


def score(body):
    source = "def example():\n" + body
    return analyze_functions(source)[0]["complexity"]


def test_simple_function():
    assert score("    return 1\n") == 1


def test_if_statement():
    assert score("    if True:\n        return 1\n    return 0\n") == 2


def test_if_elif_else():
    assert (
        score(
            "    if a:\n"
            "        pass\n"
            "    elif b:\n"
            "        pass\n"
            "    else:\n"
            "        pass\n"
        )
        == 3
    )


def test_for_loop():
    assert score("    for x in range(10):\n        pass\n") == 2


def test_while_loop():
    assert score("    while True:\n        break\n") == 2


def test_boolean_expression():
    assert score("    if a and b and c:\n        pass\n") == 4


def test_exception_handler():
    assert score("    try:\n        pass\n    except ValueError:\n        pass\n") == 2


def test_conditional_expression():
    assert score("    return 1 if x else 0\n") == 2


def test_list_comprehension():
    assert score("    return [x for x in data if x]\n") == 3


def test_nested_function_scope():
    result = analyze_functions(
        "def outer():\n"
        "    def inner():\n"
        "        if x:\n"
        "            pass\n"
        "    return inner\n"
    )

    scores = {item["name"]: item["complexity"] for item in result}

    assert scores == {
        "outer": 1,
        "inner": 2,
    }


def test_async_function():
    result = analyze_functions(
        "async def example():\n    async for x in stream:\n        pass\n"
    )

    assert result[0]["is_async"] is True
    assert result[0]["complexity"] == 2


def test_match_statement():
    assert (
        score(
            "    match x:\n"
            "        case 1:\n"
            "            pass\n"
            "        case 2:\n"
            "            pass\n"
            "        case _:\n"
            "            pass\n"
        )
        == 3
    )


def test_complexity_categories():
    assert complexity_grade(1) == "low"
    assert complexity_grade(5) == "low"
    assert complexity_grade(6) == "moderate"
    assert complexity_grade(10) == "moderate"
    assert complexity_grade(11) == "high"
    assert complexity_grade(20) == "high"
    assert complexity_grade(21) == "very_high"


def test_invalid_source():
    with pytest.raises(SyntaxError):
        analyze_functions("def ???")


def test_empty_source():
    assert analyze_functions("") == []
