"""Stage 35 harness: definition lookup and history compaction."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))

from stage33_agent import ToolError, run_agent
from stage35_agent import StrongNativeTools, tools_for


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text(
        "class Router:\n    def resolve(self):\n        pass\n\nasync def resolve_async():\n    pass\n"
    )
    (tmp_path / "pkg" / "b.py").write_text(
        "def resolve():\n    return 1\n# def resolve in comment\n"
    )
    (tmp_path / ".hidden.py").write_text("def resolve():\n    pass\n")
    return tmp_path


def test_find_definition(repo):
    tools = StrongNativeTools(repo)
    out = tools.find_definition("resolve")
    assert "pkg/a.py:2: def resolve(self):" in out
    assert "pkg/b.py:1: def resolve():" in out
    assert "comment" not in out and ".hidden" not in out
    assert "pkg/a.py:5: async def resolve_async" not in out
    assert "pkg/a.py:5" in tools.find_definition("resolve_async")
    assert "pkg/a.py:1: class Router" in tools.find_definition("pkg.a.Router")
    assert tools.find_definition("missing") == "(no definition found)"
    with pytest.raises(ToolError):
        tools.find_definition("not valid!")


def test_tools_for_conditions(repo):
    schemas, handlers = tools_for("N", repo, None)
    assert "find_definition" in handlers and "get_task_context" not in handlers
    schemas, handlers = tools_for("P", repo, lambda task: f"ctx:{task}")
    assert schemas[-1]["function"]["name"] == "get_task_context"
    assert handlers["get_task_context"](task="q") == "ctx:q"
    with pytest.raises(ValueError):
        tools_for("P", repo, None)


def scripted(prompts):
    """Chat stub: tool call on every turn, reporting the given prompt sizes."""
    seen = []

    def chat(body, timeout):
        seen.append(json.loads(json.dumps(body["messages"])))
        index = len(seen) - 1
        message = {
            "role": "assistant",
            "content": "final" if "tools" not in body else "",
        }
        if "tools" in body:
            message["tool_calls"] = [{"function": {"name": "read", "arguments": {}}}]
        return {
            "message": message,
            "prompt_eval_count": prompts[min(index, len(prompts) - 1)],
            "eval_count": 5,
        }

    return chat, seen


def test_compaction_replaces_old_tool_outputs():
    chat, seen = scripted([1000, 1000, 9000, 9000, 9000])
    record = run_agent(
        "q",
        [{"type": "function", "function": {"name": "read"}}],
        {"read": lambda: "X" * 50},
        "m",
        max_turns=4,
        num_ctx=10000,
        chat=chat,
        compact_history=0.75,
    )
    assert record["elided_tool_outputs"] >= 1
    last = [m for m in seen[-1] if m["role"] == "tool"]
    assert last[-1]["content"] == "X" * 50 and last[-2]["content"] == "X" * 50
    assert last[0]["content"].startswith("[earlier tool output removed")


def test_no_compaction_by_default():
    chat, seen = scripted([9999])
    record = run_agent(
        "q",
        [{"type": "function", "function": {"name": "read"}}],
        {"read": lambda: "X"},
        "m",
        max_turns=3,
        num_ctx=10000,
        chat=chat,
    )
    assert record["elided_tool_outputs"] == 0
    assert all(m["content"] == "X" for m in seen[-1] if m["role"] == "tool")


def test_citation_check_is_independent_of_set_order(tmp_path):
    from stage33_scoring import hallucination, repository_index

    for name, lines in (("a/events.py", 10), ("b/events.py", 400)):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x = 1\n" * lines)
    repository_index.cache_clear()
    result = hallucination("See events.py:372-373.", tmp_path)
    assert result["invalid_citations"] == []
    result = hallucination("See events.py:900-901.", tmp_path)
    assert result["invalid_citations"] == ["events.py:900-901"]


def test_regex_default_grep(tmp_path):
    from stage35_agent import tools_for

    (tmp_path / "m.py").write_text(
        "def redirect():\n    pass\n\ndef location():\n    pass\n"
    )
    schemas, handlers = tools_for("N", tmp_path, None, regex_grep=True)
    assert (
        "regular expression"
        in next(s for s in schemas if s["function"]["name"] == "grep")["function"][
            "description"
        ]
    )
    out = handlers["grep"](pattern="redirect|location")
    assert "m.py:1" in out and "m.py:4" in out
    assert "(no matches)" in handlers["grep"](pattern="redirect|location", regex=False)
    assert "(no matches)" in handlers["grep"](
        pattern="def (", regex=True
    )  # literal fallback
    _, literal = tools_for("N", tmp_path, None)
    assert "(no matches)" in literal["grep"](pattern="redirect|location")
