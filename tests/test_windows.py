"""Tests for the experimental window-based representation (Stage 30.3.10)."""

import itertools
from unittest.mock import patch

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.document_preparation import prepare_document
from developer_toolkit.retrieval.documents import build_documents
from developer_toolkit.retrieval.embedding import EmbeddingConfig
from developer_toolkit.retrieval.embedding_cache import CacheIdentity, make_cache_key
from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine
from developer_toolkit.retrieval.windows import (
    WINDOW_FORMAT_VERSION,
    WindowConfig,
    build_windows,
)

PREFIX = "search_document: "


def large_function(name="process", body_lines=150, needle_at=None):
    lines = [f"def {name}(items):", '    """Process many items."""']
    for index in range(body_lines):
        if needle_at is not None and index == needle_at:
            lines.append("    raise RetryLimitExceeded('needle retry exhausted')")
        else:
            lines.append(f"    total_{index} = compute_value(items, {index}) + offset")
    lines.append("    return total_0")
    return "\n".join(lines) + "\n"


SMALL = "def small(x):\n    return x + 1\n"


def build(source, file="mod.py", config=None):
    documents = build_documents(source, file)
    return documents, build_windows(
        documents, {file: source.splitlines()}, config or WindowConfig()
    )


def nonblank(lines, first, last):
    return {n for n in range(first, last + 1) if lines[n - 1].strip()}


def test_small_symbol_reuses_symbol_mode_text():
    documents, chunks = build(SMALL)
    expected = prepare_document(documents[0])

    assert len(chunks) == 1
    assert chunks[0].text == expected[0].text
    assert chunks[0].chunk_id == expected[0].chunk_id
    assert (chunks[0].start_line, chunks[0].end_line) == (1, 2)


def test_large_function_is_split_into_overlapping_line_windows():
    source = large_function()
    lines = source.splitlines()
    config = WindowConfig(lines=40, overlap=10)
    documents, chunks = build(source, config=config)

    assert len(documents) == 1
    assert len(chunks) > 1
    spans = [(c.start_line, c.end_line) for c in chunks]
    assert spans == sorted(spans)

    for previous, current in itertools.pairwise(spans):
        assert current[0] <= previous[1]  # overlap, no gap
        assert previous[1] - current[0] + 1 == config.overlap

    for chunk in chunks:
        assert chunk.end_line - chunk.start_line + 1 <= config.lines
        source_part = chunk.text.split("\nSource:\n", 1)[1]
        assert source_part == "\n".join(lines[chunk.start_line - 1 : chunk.end_line])
        assert (
            f"Window v{WINDOW_FORMAT_VERSION}: lines {chunk.start_line}-" in chunk.text
        )
        assert "Signature: def process(items)" in chunk.text
        assert "Documentation: Process many items." in chunk.text
        assert chunk.total_chunks == len(chunks)


def test_windows_cover_source_beyond_symbol_mode_limit():
    source = large_function(needle_at=140)
    documents, chunks = build(source)
    needle_line = next(
        n for n, line in enumerate(source.splitlines(), 1) if "needle" in line
    )

    assert "needle" not in documents[0].source  # lost in symbol mode
    assert any(c.start_line <= needle_line <= c.end_line for c in chunks)
    assert any("needle" in c.text for c in chunks)


def test_every_nonblank_symbol_line_is_covered():
    source = (
        "class Service:\n"
        '    """A large service."""\n'
        "    limit = 5\n\n"
        + "".join(
            f"    def method_{i}(self):\n"
            + "".join(
                f"        value_{j} = self.call_remote_service({j}, timeout)\n"
                for j in range(30)
            )
            + "        return value_0\n\n"
            for i in range(4)
        )
        + "    retries = 3\n"
    )
    lines = source.splitlines()
    documents, chunks = build(source)
    covered = set()
    for chunk in chunks:
        covered.update(range(chunk.start_line, chunk.end_line + 1))

    for document in documents:
        assert nonblank(lines, document.start_line, document.end_line) <= covered

    # The class's own windows exclude its methods' lines.
    class_chunks = [c for c in chunks if c.qualified_name == "Service"]
    method_lines = {
        n
        for d in documents
        if d.qualified_name != "Service"
        for n in range(d.start_line, d.end_line + 1)
    }
    for chunk in class_chunks:
        assert not set(range(chunk.start_line, chunk.end_line + 1)) & method_lines


def test_decorator_lines_of_nested_symbols_are_attributed_to_the_child():
    source = "class Big:\n" + "".join(
        f"    @property\n    def p{i}(self):\n"
        + "".join(
            f"        x{j} = self.compute_long_value_name({j}, argument)\n"
            for j in range(25)
        )
        + "        return x0\n\n"
        for i in range(4)
    )
    _documents, chunks = build(source)

    class_text = "".join(c.text for c in chunks if c.qualified_name == "Big")
    assert "@property" not in class_text  # no decorator-only windows
    assert all(c.text.split("\nSource:\n", 1)[1].strip() for c in chunks)


def test_long_line_is_split_and_flagged_partial():
    long_line = "    data = '" + "x" * 9000 + "'"
    source = "def blob():\n" + long_line + "\n" + "    return data\n" * 1
    config = WindowConfig(max_chars=4000)
    _, chunks = build(source, config=config)

    partial = [c for c in chunks if c.partial_line]
    assert len(partial) >= 3
    assert all(c.start_line == c.end_line == 2 for c in partial)
    assert all(len(PREFIX + c.text) <= config.max_chars for c in chunks)
    joined = "".join(c.text.split("\nSource:\n", 1)[1] for c in partial)
    assert joined == long_line


@pytest.mark.parametrize("max_chars", [1024, 2000, 4000])
def test_embedding_inputs_respect_limit(max_chars):
    source = large_function(body_lines=300)
    _, chunks = build(source, config=WindowConfig(max_chars=max_chars))

    assert all(len(PREFIX + c.text) <= max_chars for c in chunks)


def test_window_ids_are_stable_and_content_addressed():
    source = large_function()
    _, first = build(source)
    _, second = build(source)
    _, changed = build(source.replace("total_100 =", "total_100b ="))

    assert [c.chunk_id for c in first] == [c.chunk_id for c in second]
    assert [c.chunk_id for c in first] != [c.chunk_id for c in changed]
    assert len({c.chunk_id for c in first}) == len(first)


def test_window_text_has_its_own_cache_key():
    identity = CacheIdentity(model="m", digest="a" * 64, dimensions=3)
    source = large_function()
    documents, chunks = build(source)

    symbol_keys = {
        make_cache_key(identity, c.text) for c in prepare_document(documents[0])
    }
    window_keys = {make_cache_key(identity, c.text) for c in chunks}
    assert not symbol_keys & window_keys


def test_missing_source_lines_are_rejected():
    documents = build_documents(SMALL, "mod.py")

    with pytest.raises(ValueError, match="Source lines unavailable"):
        build_windows(documents, {}, WindowConfig())


@pytest.mark.parametrize(
    "kwargs",
    [
        {"lines": 4},
        {"lines": 401},
        {"overlap": 21},
        {"overlap": -1},
        {"max_chars": 100},
    ],
)
def test_invalid_window_config(kwargs):
    with pytest.raises(ValueError):
        WindowConfig(**kwargs)


# ---------------------------------------------------------------------------
# Engine integration with fake embeddings
# ---------------------------------------------------------------------------

IDENTITY = CacheIdentity(model="nomic-embed-text:latest", digest="b" * 64, dimensions=3)


def fake_vector(text):
    lowered = text.lower()
    if "needle" in lowered:
        return [1.0, 0.0, 0.0]
    if "small" in lowered:
        return [0.0, 1.0, 0.0]
    return [0.0, 0.0, 1.0]


def make_engine(workspace, cache, representation, calls):
    instance = SemanticRetrievalEngine(
        ToolkitConfig(workspace=workspace),
        cache_path=cache,
        embedding_config=EmbeddingConfig(dimensions=3, batch_size=4),
        representation=representation,
    )

    def embed(texts):
        calls.append(len(texts))
        return [fake_vector(t) for t in texts]

    return instance, [
        patch(
            "developer_toolkit.retrieval.semantic_engine.resolve_model_identity",
            return_value=IDENTITY,
        ),
        patch(
            "developer_toolkit.retrieval.cached_embedding.resolve_model_identity",
            return_value=IDENTITY,
        ),
        patch.object(instance.client, "embed_documents", side_effect=embed),
        patch.object(instance.client, "embed_query", side_effect=fake_vector),
    ]


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "ws"
    root.mkdir()
    (root / "big.py").write_text(large_function(needle_at=140))
    (root / "small.py").write_text(SMALL)
    return root


def run(engine_patches, action):
    instance, patches = engine_patches
    for item in patches:
        item.start()
    try:
        return action(instance)
    finally:
        for item in reversed(patches):
            item.stop()


def test_window_search_keeps_best_window_identity(workspace, tmp_path):
    calls = []
    engine = make_engine(workspace, tmp_path / "c.sqlite3", "window", calls)

    def action(instance):
        instance.refresh()
        return instance.select_candidates("needle retry", limit=2)

    result = run(engine, action)
    top = result["candidates"][0]
    lines = (workspace / "big.py").read_text().splitlines()
    needle_line = next(n for n, line in enumerate(lines, 1) if "needle" in line)

    assert top["qualified_name"] == "process"
    assert (top["line"], top["end_line"]) == (1, len(lines))  # symbol identity kept
    assert top["match_start_line"] <= needle_line <= top["match_end_line"]
    assert top["match_window"][1] > 1
    assert top["match_partial_line"] is False


def test_symbol_mode_candidates_have_no_window_fields(workspace, tmp_path):
    engine = make_engine(workspace, tmp_path / "c.sqlite3", "symbol", [])

    def action(instance):
        instance.refresh()
        return instance.select_candidates("needle retry", limit=2)

    result = run(engine, action)
    assert all("match_start_line" not in c for c in result["candidates"])


def test_window_mode_reuses_symbol_mode_cache_for_small_symbols(workspace, tmp_path):
    cache = tmp_path / "c.sqlite3"
    symbol = run(make_engine(workspace, cache, "symbol", []), lambda e: e.refresh())
    window = run(make_engine(workspace, cache, "window", []), lambda e: e.refresh())
    warm = run(make_engine(workspace, cache, "window", []), lambda e: e.refresh())

    assert symbol.cache_misses == symbol.chunks
    # Only the large function's windows are new; small.py is a cache hit.
    assert window.cache_hits >= 1
    assert window.cache_misses == window.chunks - window.cache_hits
    assert warm.cache_misses == 0
    assert warm.chunks == window.chunks


def test_engine_rejects_unknown_representation(workspace):
    with pytest.raises(ValueError):
        SemanticRetrievalEngine(ToolkitConfig(workspace=workspace), representation="x")

    with pytest.raises(ValueError):
        SemanticRetrievalEngine(
            ToolkitConfig(workspace=workspace), window_config=WindowConfig()
        )


def test_snapshot_info_reports_representation(workspace, tmp_path):
    engine = make_engine(workspace, tmp_path / "c.sqlite3", "window", [])

    def action(instance):
        before = instance.snapshot_info()
        instance.refresh()
        return before, instance.snapshot_info()

    before, after = run(engine, action)
    assert before["built_at"] is None
    assert after["representation"] == "window"
    assert after["window_config"]["lines"] == WindowConfig().lines
    assert after["built_at"] > 0
