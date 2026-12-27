"""Stage 31 experimental options: focus packing and callee expansion.

Both are off by default and must not change production packing."""

import os

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.budget import pack_context
from developer_toolkit.context.call_expansion import (
    CallExpansionConfig,
    Symbol,
    SymbolTable,
    expand_callees,
)
from developer_toolkit.context.focus import (
    FocusConfig,
    focus_ranges,
    query_terms,
    stem,
)


def big_function():
    lines = [
        "def handle(request):",
        '    """Handle the request: eager retry redirect redirect eager."""',
    ]
    lines += [f"    value_{i} = compute({i})" for i in range(60)]
    lines += [
        "    if redirect_allowed(request):",
        "        follow_redirect(request)",
    ]
    lines += [f"    tail_{i} = compute({i})" for i in range(30)]
    return "\n".join(lines) + "\n"


@pytest.fixture
def config(tmp_path):
    (tmp_path / "big.py").write_text(big_function())
    (tmp_path / "small.py").write_text("def tiny():\n    return 1\n")
    (tmp_path / "calls.py").write_text(
        "def helper():\n    return 1\n\n"
        "def other():\n    return 2\n\n"
        "def seed():\n    helper()\n    unknown()\n    obj.method()\n    return other()\n\n"
        "class K:\n"
        "    def run(self):\n        return self.step()\n\n"
        "    def step(self):\n        return helper()\n"
    )
    (tmp_path / "dup_a.py").write_text("def shared():\n    return 1\n")
    (tmp_path / "dup_b.py").write_text("def shared():\n    return 2\n")
    (tmp_path / "uses_dup.py").write_text("def caller():\n    return shared()\n")
    return ToolkitConfig(workspace=tmp_path)


def test_stem_and_terms():
    assert stem("redirects") == "redirect"
    assert stem("retries") == "retry"
    assert stem("eager") == "eager"
    terms = query_terms("How are redirects followed when eager mode is on?")
    assert "redirect" in terms and "eager" in terms
    assert "how" not in terms


def test_focus_skips_docstring_and_picks_matching_window(config):
    lines = big_function().splitlines()
    end = len(lines)
    ranges = focus_ranges(
        lines, 1, end, frozenset({"redirect"}), FocusConfig(40, 10, 1)
    )
    assert ranges[0][0] == 1  # signature kept
    window = ranges[-1]
    target = next(i for i, line in enumerate(lines, 1) if "follow_redirect" in line)
    assert window[0] <= target <= window[1]
    assert all(not (a <= 2 <= b) for a, b in ranges[1:])  # docstring not a window


def test_focus_keeps_small_symbols_whole():
    lines = ["def f():", "    return 1"]
    assert focus_ranges(lines, 1, 2, frozenset({"x"}), FocusConfig()) == [(1, 2)]


def test_focus_falls_back_to_head_without_matches():
    lines = big_function().splitlines()
    ranges = focus_ranges(lines, 1, len(lines), frozenset(), FocusConfig(40, 10, 2))
    assert ranges == [(1, 13)] or ranges[0][0] == 1
    assert sum(b - a + 1 for a, b in ranges) <= 1 + 10 + 2


def test_focus_config_validation():
    with pytest.raises(ValueError):
        FocusConfig(full_symbol_lines=0)
    with pytest.raises(ValueError):
        FocusConfig(window_lines=1000)


def test_pack_context_focus_marks_partial_and_respects_budget(config):
    candidates = [
        {
            "file": "big.py",
            "line": 1,
            "end_line": 94,
            "score": 999,
            "rank": 1,
            "qualified_name": "handle",
        },
        {
            "file": "small.py",
            "line": 1,
            "end_line": 2,
            "score": 998,
            "rank": 2,
            "qualified_name": "tiny",
        },
    ]
    default = pack_context(config, candidates, max_chars=4000)
    focused = pack_context(
        config,
        candidates,
        max_chars=4000,
        focus=FocusConfig(40, 10, 1),
        focus_terms=frozenset({"redirect"}),
    )
    assert focused["used_chars"] <= 4000
    assert any(c.get("partial_symbol") for c in focused["chunks"])
    text = "".join(c["content"] for c in focused["chunks"])
    assert "follow_redirect" in text
    assert not any(c.get("partial_symbol") for c in default["chunks"])
    # Small symbols are still packed whole.
    assert any(c["symbol"] == "tiny" for c in focused["chunks"])


def test_pack_context_focus_and_match_windows_exclusive(config):
    with pytest.raises(ValueError):
        pack_context(config, [], match_windows=True, focus=FocusConfig())


def test_pack_context_focus_ignores_sensitive_files(config, tmp_path):
    (tmp_path / ".env.py").write_text("SECRET = 1\n")
    result = pack_context(
        config,
        [{"file": ".env.py", "line": 1, "end_line": 1, "score": 1, "rank": 1}],
        focus=FocusConfig(),
        focus_terms=frozenset({"secret"}),
    )
    assert result["chunks"] == []


def table(config):
    from developer_toolkit.retrieval.documents import build_documents

    documents = []
    for name in ("calls.py", "dup_a.py", "dup_b.py", "uses_dup.py", "big.py"):
        source = (config.workspace / name).read_text()
        documents.extend(build_documents(source, name))
    return SymbolTable.from_documents(documents)


def seed_candidate(file, name, line, end, kind="function"):
    return {
        "file": file,
        "qualified_name": name,
        "name": name.split(".")[-1],
        "kind": kind,
        "line": line,
        "end_line": end,
        "score": 999,
        "rank": 1,
    }


def test_callees_resolve_conservatively(config):
    result = expand_callees(
        config,
        [seed_candidate("calls.py", "seed", 7, 11)],
        table(config),
        CallExpansionConfig(max_seeds=1, max_callees_per_seed=5, max_depth=1),
    )
    names = [c["qualified_name"] for c in result["candidates"]]
    assert names == ["helper", "other"]  # unknown() and obj.method() skipped
    assert all(
        c["call_edge"]["resolution"] == "same_file" for c in result["candidates"]
    )
    assert all(c["score"] < 999 for c in result["candidates"])


def test_callees_same_class_and_depth(config):
    result = expand_callees(
        config,
        [seed_candidate("calls.py", "K.run", 14, 15, "method")],
        table(config),
        CallExpansionConfig(max_seeds=1, max_depth=2),
    )
    edges = [
        (c["qualified_name"], c["call_edge"]["resolution"], c["call_edge"]["depth"])
        for c in result["candidates"]
    ]
    assert edges == [("K.step", "same_class", 1), ("helper", "same_file", 2)]


def test_callees_ambiguous_names_are_skipped(config):
    result = expand_callees(
        config,
        [seed_candidate("uses_dup.py", "caller", 1, 2)],
        table(config),
        CallExpansionConfig(max_seeds=1),
    )
    assert result["candidates"] == []
    assert result["skipped_unresolved_calls"] == 1


def test_callee_priority_orders_by_rank(config):
    result = expand_callees(
        config,
        [seed_candidate("calls.py", "seed", 7, 11)],
        table(config),
        CallExpansionConfig(max_seeds=1, max_callees_per_seed=1, max_depth=1),
        priority={("calls.py", "other"): 3},
    )
    assert [c["qualified_name"] for c in result["candidates"]] == ["other"]


def test_callees_do_not_follow_symlinked_sources(config, tmp_path):
    outside = tmp_path.parent / "outside_stage31.py"
    outside.write_text("def seed():\n    helper()\n")
    os.symlink(outside, tmp_path / "link.py")
    symbols = SymbolTable(
        [
            Symbol("link.py", "seed", "seed", "function", 1, 2),
            Symbol("calls.py", "helper", "helper", "function", 1, 2),
        ]
    )
    result = expand_callees(
        config,
        [seed_candidate("link.py", "seed", 1, 2)],
        symbols,
        CallExpansionConfig(max_seeds=1),
    )
    assert result["candidates"] == []
