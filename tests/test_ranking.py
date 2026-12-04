"""Tests for deterministic context relevance scoring."""

from developer_toolkit.context.ranking import (
    expand_term,
    is_test_file,
    score_candidate,
)
from developer_toolkit.context.task_analyzer import analyze_task


def score(name, qualified, file, task):
    symbol = {
        "name": name,
        "qualified_name": qualified,
    }

    return score_candidate(
        symbol,
        file,
        analyze_task(task),
    )[0]


def test_exact_identifier_priority():
    task = "Improve execute_tool"

    assert score("execute_tool", "Agent.execute_tool", "agent.py", task) > score(
        "execute", "Other.execute", "other.py", task
    )


def test_qualified_name_priority():
    task = "Fix Agent.execute"

    assert score("execute", "Agent.execute", "agent.py", task) > score(
        "execute", "Other.execute", "other.py", task
    )


def test_explicit_file_priority():
    task = "Refactor src/agent.py"

    assert score("run", "Agent.run", "src/agent.py", task) > score(
        "run", "Other.run", "other.py", task
    )


def test_path_matching():
    assert score("search", "Backend.search", "memory/backend.py", "Fix memory") > 0


def test_execution_alias():
    assert "exec" in expand_term("execute")


def test_retrieval_alias():
    assert "retrieve" in expand_term("retrieval")


def test_unknown_alias():
    assert expand_term("custom") == {"custom"}


def test_alias_matching():
    assert (
        score("_exec_tool", "Agent._exec_tool", "agent.py", "Improve execute_tool") > 0
    )


def test_multiple_terms():
    task = "Fix memory retrieval"

    assert score("retrieve_memory", "retrieve_memory", "main.py", task) > score(
        "memory", "memory", "main.py", task
    )


def test_test_penalty():
    task = "Fix memory"

    assert score("memory", "memory", "src/memory.py", task) > score(
        "memory", "memory", "tests/test_memory.py", task
    )


def test_test_intent():
    task = "Fix memory tests"

    assert score("memory", "memory", "tests/test_memory.py", task) > score(
        "memory", "memory", "src/memory.py", task
    )


def test_explicit_test_file():
    task = "Refactor tests/test_memory.py"

    assert score("memory", "memory", "tests/test_memory.py", task) > score(
        "memory", "memory", "src/memory.py", task
    )


def test_unrelated_candidate():
    assert score("calculate_price", "calculate_price", "shop.py", "Fix memory") == 0


def test_test_directory():
    assert is_test_file("tests/agents/orchestrator.py")


def test_test_filename():
    assert is_test_file("src/test_memory.py")


def test_test_suffix():
    assert is_test_file("src/memory_test.py")


def test_normal_file():
    assert not is_test_file("src/memory.py")


def test_realistic_orchestrator_ranking():
    task = "Improve Orchestrator.execute_tool performance"

    implementation = score(
        "_exec_tool",
        "OrchestratorAgent._run_function_calling._exec_tool",
        "src/openjarvis/agents/orchestrator.py",
        task,
    )

    unrelated = score(
        "execute",
        "ScheduleTaskTool.execute",
        "src/openjarvis/scheduler/tools.py",
        task,
    )

    assert implementation > unrelated
