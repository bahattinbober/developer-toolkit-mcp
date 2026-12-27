"""Tests for the Stage 33 agent harness, native baseline tools and scoring."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks"))

from stage33_agent import (
    NativeTools,
    ToolError,
    repo_map,
    run_agent,
    tools_for,
)
from stage33_scoring import (
    claim_coverage,
    hallucination,
    repository_index,
    score_answer,
)


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True)
    (root / "pkg" / "core.py").write_text(
        "class Engine:\n"
        "    def start(self, retries: int = 3) -> bool:\n"
        "        return retries > 0\n\n\n"
        "def helper_function():\n"
        "    return Engine().start()\n"
    )
    (root / "README.md").write_text("Engine docs mention start\n")
    (root / ".env").write_text("SECRET=hunter2\n")
    (root / "pkg" / "secrets.py").write_text("TOKEN = 'x'\n")
    (root / "node_modules").mkdir()
    (root / "node_modules" / "lib.py").write_text("def start(): pass\n")
    (root / "blob.py").write_bytes(b"def x():\n    return 1\x00\n")
    outside = tmp_path / "outside.py"
    outside.write_text("def leaked():\n    pass\n")
    os.symlink(outside, root / "pkg" / "link.py")
    return root


def test_grep_finds_matches_and_respects_exclusions(workspace: Path) -> None:
    tools = NativeTools(workspace)
    out = tools.grep("start")
    assert "pkg/core.py:2:" in out
    assert "README.md:1:" in out
    assert "node_modules" not in out
    assert "hunter2" not in tools.grep("SECRET")
    assert "TOKEN" not in tools.grep("TOKEN")
    assert "leaked" not in tools.grep("leaked")


def test_grep_regex_and_limits(workspace: Path) -> None:
    tools = NativeTools(workspace)
    assert "core.py:6" in tools.grep(r"def \w+_function", regex=True)
    with pytest.raises(ToolError):
        tools.grep("(", regex=True)
    with pytest.raises(ToolError):
        tools.grep("x" * 300)
    out = tools.grep("e", max_results=1)
    assert "more matches not shown" in out


@pytest.mark.parametrize(
    "path", ["/etc/passwd", "../outside.py", "pkg/../../outside.py", ".env", "pkg/link.py", "node_modules/lib.py", "pkg/secrets.py"]
)
def test_read_file_rejects_unsafe_paths(workspace: Path, path: str) -> None:
    with pytest.raises((ToolError, OSError)):
        NativeTools(workspace).read_file(path)


def test_read_file_line_ranges_and_binary(workspace: Path) -> None:
    tools = NativeTools(workspace)
    out = tools.read_file("pkg/core.py", 2, 3)
    assert out.startswith("pkg/core.py lines 2-3 of 7")
    assert "2:     def start" in out
    with pytest.raises(ToolError):
        tools.read_file("blob.py")
    with pytest.raises(ToolError):
        tools.read_file("pkg/core.py", 50)


def test_list_dir_and_glob_hide_sensitive_entries(workspace: Path) -> None:
    tools = NativeTools(workspace)
    listing = tools.list_dir(".")
    assert "pkg/" in listing and ".env" not in listing and "node_modules" not in listing
    assert "secrets.py" not in tools.list_dir("pkg")
    found = tools.glob("*.py")
    assert "pkg/core.py" in found and "link.py" not in found and "secrets.py" not in found


def test_repo_map_outlines_symbols(workspace: Path) -> None:
    out = repo_map(workspace)
    assert "pkg/core.py" in out
    assert "class Engine" in out and "def start" in out and "helper_function" in out
    assert "leaked" not in out


def test_tools_for_conditions(workspace: Path) -> None:
    schemas, handlers = tools_for("B", workspace, None)
    assert set(handlers) == {"list_dir", "glob", "grep", "read_file"}
    assert [s["function"]["name"] for s in schemas] == ["list_dir", "glob", "grep", "read_file"]
    _, handlers = tools_for("D", workspace, None)
    assert "repo_map" in handlers

    class FakeLab:
        def build(self, name, task, budget):
            return {"compact": f"{name}:{task}:{budget}", "meta": {}}

    _, handlers = tools_for("X", workspace, FakeLab())
    assert set(handlers) == {"get_task_context"}
    assert handlers["get_task_context"](task="q") == "A0:q:12000"


def _scripted(responses: list[dict]):
    calls: list[dict] = []

    def chat(body: dict, timeout: float) -> dict:
        calls.append(json.loads(json.dumps(body)))  # the real client serializes immediately
        return responses[min(len(calls) - 1, len(responses) - 1)]

    return chat, calls


def _message(content: str = "", tool: str | None = None, args: dict | None = None, prompt: int = 100):
    message = {"role": "assistant", "content": content}
    if tool:
        message["tool_calls"] = [{"function": {"name": tool, "arguments": args or {}}}]
    return {"message": message, "prompt_eval_count": prompt, "eval_count": 10, "total_duration": 1}


def test_run_agent_tool_loop_and_tokens(workspace: Path) -> None:
    schemas, handlers = tools_for("B", workspace, None)
    chat, calls = _scripted(
        [_message(tool="grep", args={"pattern": "start"}), _message("Engine.start in pkg/core.py:2-3")]
    )
    record = run_agent("q", schemas, handlers, "m", chat=chat)
    assert record["status"] == "completed"
    assert record["answer"].startswith("Engine.start")
    assert record["prompt_tokens"] == 200 and record["completion_tokens"] == 20
    assert record["tool_calls"][0]["name"] == "grep" and record["tool_calls"][0]["ok"]
    assert calls[1]["messages"][-1]["role"] == "tool"
    assert all(c["options"]["temperature"] == 0 for c in calls)


def test_run_agent_forces_final_answer_and_reports_unknown_tools(workspace: Path) -> None:
    schemas, handlers = tools_for("B", workspace, None)
    chat, calls = _scripted([_message(tool="nope")] * 3 + [_message("final")])
    record = run_agent("q", schemas, handlers, "m", max_turns=3, chat=chat)
    assert record["forced_final"] is True
    assert record["answer"] == "final"
    assert "tools" not in calls[-1]
    assert not record["tool_calls"][0]["ok"]


def test_run_agent_flags_context_overflow(workspace: Path) -> None:
    chat, _ = _scripted([_message("x", prompt=16380)])
    record = run_agent("q", [], {}, "m", num_ctx=16384, chat=chat)
    assert record["status"] == "context_overflow"


TASK = {
    "evidence": [{"id": "e1", "file": "pkg/core.py", "lines": [2, 3]}],
    "required_symbols": [{"file": "pkg/core.py", "qualified_name": "Engine.start"}],
    "required_claims": [
        {"id": "c1", "claim": "retries", "keywords": [["retries", "retry"], ["> 0", "positive"]]},
        {"id": "c2", "claim": "helper", "keywords": [["helper_function"]]},
    ],
}


def test_claim_coverage_requires_every_group() -> None:
    result = claim_coverage(TASK, "It checks that retries > 0.")
    assert result["claims"] == {"c1": True, "c2": False}
    assert result["claim_coverage"] == 0.5


def test_hallucination_proxies(workspace: Path) -> None:
    repository_index.cache_clear()
    answer = (
        "See `Engine.start` in pkg/core.py:2-3 and `made_up_function()` in "
        "pkg/ghost.py, also pkg/core.py:90-95."
    )
    result = hallucination(answer, workspace)
    assert result["fabricated_paths"] == ["pkg/ghost.py"]
    assert "made_up_function" in result["fabricated_identifiers"]
    assert "Engine" not in result["fabricated_identifiers"]
    assert result["invalid_citations"] == ["pkg/core.py:90-95"]


def test_score_answer_combines_scores(workspace: Path) -> None:
    repository_index.cache_clear()
    result = score_answer(TASK, "Engine.start (pkg/core.py:2-3) needs retries > 0.", workspace)
    assert result["evidence_recall_strict"] == 1.0
    assert result["claim_coverage"] == 0.5
    assert not result["any_fabrication"]
    assert score_answer(TASK, "I could not find this.", workspace)["abstains"]
