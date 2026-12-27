"""Tests for the agent pilot driver helpers."""

import json
from collections import Counter

import pytest

from benchmarks.agent.experiment import ExperimentResult
from benchmarks.agent.runner import AgentRunResult
from benchmarks.run_agent_pilot import (
    DEFAULT_TASKS,
    GROUPS,
    ResultLog,
    schedule,
    serialize_result,
    source_fingerprint,
    sources_unchanged,
)


def test_groups_are_cumulative():
    assert GROUPS["A"] == ("search_code", "extract_source")
    assert set(GROUPS["A"]) < set(GROUPS["B"]) < set(GROUPS["C"])
    assert GROUPS["C"][-1] == "get_task_context"


def test_balanced_schedule():
    plan = schedule(["t1", "t2", "t3"])

    assert [group for _, group in plan] == list("ABCBCACAB")
    assert len(plan) == 9
    assert len(set(plan)) == 9

    positions = Counter((index % 3, group) for index, (_, group) in enumerate(plan))

    assert all(count == 1 for count in positions.values())


def test_task_file_is_complete():
    data = json.loads(DEFAULT_TASKS.read_text())

    assert len(data["tasks"]) == 3
    assert len({task["id"] for task in data["tasks"]}) == 3

    for task in data["tasks"]:
        assert task["prompt"].strip()
        assert task["required_claims"]
        assert task["partial_credit"]
        assert task["unsupported_or_fabricated_examples"]

        for claim in task["required_claims"]:
            for evidence in claim["evidence"]:
                start, end = evidence["lines"]
                assert evidence["file"].endswith(".py")
                assert 0 < start <= end


def test_source_fingerprint_tracks_eligible_sources(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "notes.txt").write_text("ignored\n")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "b.py").write_text("ignored\n")

    first = source_fingerprint(tmp_path)

    (tmp_path / "notes.txt").write_text("changed\n")
    (tmp_path / ".git" / "b.py").write_text("changed\n")

    assert source_fingerprint(tmp_path) == first
    assert first["files"] == 1

    (tmp_path / "a.py").write_text("x = 2\n")

    assert source_fingerprint(tmp_path) != first


def snapshot(head="h", sha="s"):
    repo = {"head": head, "python_sources": {"files": 1, "sha256": sha}}
    return {"openjarvis": dict(repo), "toolkit": dict(repo)}


def test_sources_unchanged():
    assert sources_unchanged(snapshot(), snapshot())
    assert not sources_unchanged(snapshot(), snapshot(head="other"))
    assert not sources_unchanged(snapshot(), snapshot(sha="other"))


def test_result_log_refuses_overwrite(tmp_path):
    path = tmp_path / "results.jsonl"
    log = ResultLog(path)
    log.write({"phase": "header"})
    log.close()

    [record] = [json.loads(line) for line in path.read_text().splitlines()]

    assert record["phase"] == "header"
    assert "recorded_at" in record

    with pytest.raises(FileExistsError):
        ResultLog(path)


def test_serialize_result_includes_metrics_and_index_events():
    agent = AgentRunResult(
        content="answer",
        turns=2,
        tool_results=[{"tool_name": "search_code", "content": "abc", "success": True}],
        wall_seconds=1.0,
        requested_tools=("search_code",),
        unexpected_tools=(),
        stdout_chars=10,
        stderr="",
    )
    result = ExperimentResult(
        task="t",
        tools=("search_code",),
        status="completed",
        agent=agent,
        tool_events=[
            {"tool": "search_code", "elapsed_seconds": 0.1},
            {
                "tool": "semantic_search",
                "elapsed_seconds": 9.0,
                "index": {"built_during_call": True, "generation": 1},
            },
        ],
    )

    data = serialize_result(result)

    assert data["agent"]["content"] == "answer"
    assert data["agent"]["metrics"] == {
        "tool_calls": 1,
        "successful_tool_calls": 1,
        "tool_output_chars": 3,
        "answer_chars": 6,
    }
    assert data["semantic_index"] == [
        {
            "tool": "semantic_search",
            "elapsed_seconds": 9.0,
            "built_during_call": True,
            "generation": 1,
        }
    ]
    json.dumps(data, default=str)
