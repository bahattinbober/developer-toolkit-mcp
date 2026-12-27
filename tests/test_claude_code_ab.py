"""Tests for the Claude Code A/B driver's pure helpers."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))

import run_claude_code_ab as ab

TASK = {
    "id": "t",
    "evidence": [
        {"id": "e1", "file": "pkg/a.py", "lines": [10, 20]},
        {"id": "e2", "file": "pkg/b.py", "lines": [5, 6]},
    ],
    "required_symbols": [{"file": "pkg/a.py", "qualified_name": "Thing.run"}],
}


def test_score_hits_overlapping_ranges_only():
    answer = "Thing `run` is at pkg/a.py:18-30 and see b.py:50."
    result = ab.score(TASK, answer)

    assert result["evidence_hits"] == [
        {"id": "e1", "hit": True},
        {"id": "e2", "hit": False},
    ]
    assert result["evidence_recall"] == 0.5
    assert result["evidence_file_recall"] == 1.0
    assert result["required_symbol_recall"] == 1.0


def test_score_accepts_single_lines_and_slack():
    result = ab.score(TASK, "`./pkg/b.py:8` and pkg/a.py#L22")

    assert [hit["hit"] for hit in result["evidence_hits"]] == [True, True]


def test_score_without_citations():
    result = ab.score(TASK, "No idea.")

    assert result["evidence_recall"] == 0
    assert result["citations"] == 0
    assert result["required_symbol_recall"] == 0


def test_parse_stream_counts_tools_and_results():
    events = [
        {"type": "system", "subtype": "init", "model": "m", "tools": ["Read"]},
        {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "tool_use", "name": "Read", "input": {}},
                    {"type": "tool_use", "name": "mcp__devtoolkit__search_code"},
                ]
            },
        },
        {
            "type": "user",
            "message": {
                "content": [
                    {"type": "tool_result", "content": "abc"},
                    {
                        "type": "tool_result",
                        "is_error": True,
                        "content": [{"type": "text", "text": "xy"}],
                    },
                ]
            },
        },
        {"type": "result", "result": "done", "num_turns": 2},
    ]
    parsed = ab.parse_stream([json.dumps(e) for e in events] + ["not json"])

    assert parsed["tool_calls"] == {"Read": 1, "mcp__devtoolkit__search_code": 1}
    assert parsed["tool_call_total"] == 2
    assert parsed["tool_results"] == 2
    assert parsed["tool_errors"] == 1
    assert parsed["tool_result_chars"] == 5
    assert parsed["final"]["result"] == "done"


def test_command_isolates_mcp_and_tools(tmp_path):
    baseline = ab.command("A", "q", "sonnet", None)
    toolkit = ab.command("B", "q", "sonnet", tmp_path / "mcp.json")

    for argv in (baseline, toolkit):
        assert "--strict-mcp-config" in argv
        assert "--no-session-persistence" in argv
        assert argv[argv.index("--tools") + 1] == "Read,Grep,Glob"

    assert "--mcp-config" not in baseline
    assert baseline[baseline.index("--allowedTools") + 1] == "Read,Grep,Glob"
    assert toolkit[toolkit.index("--allowedTools") + 1].endswith(",mcp__devtoolkit")


def test_mcp_config_sets_private_home(tmp_path):
    path = ab.mcp_config("/ws", tmp_path / "home", tmp_path)
    server = json.loads(path.read_text())["mcpServers"]["devtoolkit"]

    assert server["env"] == {
        "DEVTOOLKIT_WORKSPACE": "/ws",
        "HOME": str(tmp_path / "home"),
    }


def test_toolkit_only_condition(tmp_path):
    argv = ab.command("C", "q", "sonnet", tmp_path / "mcp.json")

    assert argv[argv.index("--tools") + 1] == ""
    assert argv[argv.index("--allowedTools") + 1] == "mcp__devtoolkit"
    assert "--mcp-config" in argv


def test_rotate_keeps_two_condition_alternation():
    assert [ab.rotate("AB", i) for i in range(3)] == [
        ("A", "B"),
        ("B", "A"),
        ("A", "B"),
    ]
    assert ab.rotate("ABC", 1) == ("B", "C", "A")
