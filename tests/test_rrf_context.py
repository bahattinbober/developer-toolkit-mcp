"""Production RRF ranking (Stage 35): engine, context and fallback behaviour."""

import os
from unittest.mock import patch

import pytest

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.engine import build_context
from developer_toolkit.retrieval.embedding import EmbeddingConfig
from developer_toolkit.retrieval.embedding_cache import CacheIdentity
from developer_toolkit.retrieval.semantic_engine import (
    RRFConfig,
    SemanticRetrievalEngine,
)

MODULE = "developer_toolkit.retrieval.semantic_engine"

IDENTITY = CacheIdentity(model="nomic-embed-text:latest", digest="b" * 64, dimensions=3)

SOURCES = {
    "hardware.py": (
        'def detect_gpu():\n    """Detect GPU hardware."""\n    return True\n'
    ),
    "mail.py": (
        'def receive_email():\n    """Receive email messages."""\n    return []\n'
    ),
    "schedule/cron.py": (
        "def parse_cron_range(text):\n"
        '    """Expand a crontab range such as 1-5 into numbers."""\n'
        '    start, _, end = text.partition("-")\n'
        "    return list(range(int(start), int(end) + 1))\n"
    ),
    "schedule/entry.py": (
        "class Entry:\n"
        "    @property\n"
        "    def interval(self):\n"
        "        return self._interval\n"
        "\n"
        "    @interval.setter\n"
        "    def interval(self, value):\n"
        "        self._interval = value\n"
    ),
}


def fake_vector(text: str) -> list[float]:
    lowered = text.lower()
    if "gpu" in lowered:
        return [1.0, 0.0, 0.0]
    if "email" in lowered:
        return [0.0, 1.0, 0.0]
    return [0.0, 0.0, 1.0]


def make_workspace(root, sources=SOURCES):
    root.mkdir()
    for relative, text in sources.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


@pytest.fixture
def patched():
    with (
        patch(f"{MODULE}.resolve_model_identity", return_value=IDENTITY),
        patch(
            "developer_toolkit.retrieval.cached_embedding.resolve_model_identity",
            return_value=IDENTITY,
        ),
    ):
        yield


def make_engine(tmp_path, workspace, **kwargs):
    engine = SemanticRetrievalEngine(
        ToolkitConfig(workspace=workspace),
        cache_path=tmp_path / "embeddings.sqlite3",
        embedding_config=EmbeddingConfig(dimensions=3, batch_size=4),
        **kwargs,
    )
    engine.client.embed_documents = lambda texts: [fake_vector(t) for t in texts]
    engine.client.embed_query = fake_vector
    return engine


@pytest.fixture
def engine(tmp_path, patched):
    instance = make_engine(tmp_path, make_workspace(tmp_path / "ws"))
    instance.refresh()
    return instance


def names(selection):
    return [c["qualified_name"] for c in selection["candidates"]]


def test_rrf_finds_exact_identifier_that_semantic_ranks_low(engine):
    # The fake embedding puts "gpu" queries next to detect_gpu only, so
    # semantic ranking alone does not favour parse_cron_range.
    query = "gpu parse_cron_range"

    semantic = engine.select_candidates(query, limit=10, ranking="semantic")
    rrf = engine.select_candidates(query, limit=10, ranking="rrf")

    assert rrf["method"] == "rrf"
    assert names(semantic)[0] == "detect_gpu"
    assert names(semantic).index("parse_cron_range") >= 2
    assert names(rrf).index("parse_cron_range") <= 1

    cron = next(
        c for c in rrf["candidates"] if c["qualified_name"] == "parse_cron_range"
    )
    assert "bm25_match" in cron["reasons"]
    assert cron["score"] == 1000 - cron["rank"]
    scores = [c["rrf_score"] for c in rrf["candidates"]]
    assert scores == sorted(scores, reverse=True)


def test_rrf_keeps_semantic_order_when_no_keyword_matches(engine):
    query = "gpu"  # matches detect_gpu lexically and semantically
    rrf = engine.select_candidates(query, limit=10, ranking="rrf")
    assert names(rrf)[0] == "detect_gpu"
    assert rrf["candidates"][0]["semantic_score"] == pytest.approx(1.0)

    # No BM25 term matches: order equals the semantic ranking.
    query = "zzqx unmatched words"
    assert names(engine.select_candidates(query, limit=10, ranking="rrf")) == names(
        engine.select_candidates(query, limit=10, ranking="semantic")
    )


def test_rrf_is_deterministic_across_calls_and_engines(tmp_path, patched):
    workspace = make_workspace(tmp_path / "ws")
    first = make_engine(tmp_path, workspace)
    first.refresh()
    second = make_engine(tmp_path, workspace)
    second.refresh()

    query = "entry interval range"
    runs = [
        names(e.select_candidates(query, limit=10, ranking="rrf"))
        for e in (first, first, second)
    ]
    assert runs[0] == runs[1] == runs[2]


def test_rrf_keeps_duplicate_qualified_names_as_separate_candidates(engine):
    candidates = engine.select_candidates("interval", limit=10, ranking="rrf")[
        "candidates"
    ]
    intervals = [c for c in candidates if c["qualified_name"] == "Entry.interval"]
    assert len(intervals) == 2
    assert {c["line"] for c in intervals} == {3, 7}
    assert len({(c["file"], c["line"]) for c in candidates}) == len(candidates)


def test_rrf_limit_and_relative_paths(engine):
    selection = engine.select_candidates("cron range", limit=2, ranking="rrf")
    assert selection["returned_candidates"] == 2
    assert all(not os.path.isabs(c["file"]) for c in selection["candidates"])


def test_bm25_index_is_bound_to_the_snapshot(tmp_path, patched):
    workspace = make_workspace(tmp_path / "ws")
    engine = make_engine(tmp_path, workspace)
    engine.refresh()
    assert "rotate_secret_token" not in names(
        engine.select_candidates("rotate_secret_token", ranking="rrf")
    )

    (workspace / "keys.py").write_text("def rotate_secret_token():\n    return 1\n")
    # Stale until refreshed (documented behaviour) ...
    assert "rotate_secret_token" not in names(
        engine.select_candidates("rotate_secret_token", ranking="rrf")
    )
    engine.refresh()
    # ... and found after refresh, by the new snapshot's BM25 index.
    assert (
        names(engine.select_candidates("rotate_secret_token", ranking="rrf"))[0]
        == "rotate_secret_token"
    )

    (workspace / "keys.py").unlink()
    engine.refresh()
    assert "rotate_secret_token" not in names(
        engine.select_candidates("rotate_secret_token", ranking="rrf")
    )


def test_rrf_excludes_symlinked_files_outside_workspace(tmp_path, patched):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text("def leaked_outside_symbol():\n    return 1\n")
    workspace = make_workspace(tmp_path / "ws")
    (workspace / "link.py").symlink_to(outside / "secret.py")

    engine = make_engine(tmp_path, workspace)
    engine.refresh()
    assert "leaked_outside_symbol" not in names(
        engine.select_candidates("leaked_outside_symbol", limit=50, ranking="rrf")
    )


@pytest.mark.parametrize(
    "kwargs", [{"k": 0}, {"k": 10001}, {"depth": 0}, {"depth": 501}]
)
def test_invalid_rrf_config(kwargs):
    with pytest.raises(ValueError, match="RRF"):
        RRFConfig(**kwargs)


def test_custom_rrf_config_is_used(tmp_path, patched):
    engine = make_engine(
        tmp_path, make_workspace(tmp_path / "ws"), rrf_config=RRFConfig(k=1, depth=3)
    )
    engine.refresh()
    hits = engine.rrf_search("parse_cron_range", limit=10)
    assert len(hits) <= 6  # at most depth hits from each of the two rankings
    assert hits[0][1]["rrf_score"] <= 2 * (1 / 2)


def test_unknown_ranking_and_window_representation(tmp_path, patched, engine):
    with pytest.raises(ValueError, match="Unknown candidate ranking"):
        engine.select_candidates("gpu", ranking="bm25")

    window = make_engine(tmp_path, tmp_path / "ws", representation="window")
    window.refresh()
    with pytest.raises(ValueError, match="symbol representation"):
        window.select_candidates("gpu", ranking="rrf")


def test_rrf_requires_refresh(tmp_path, patched):
    engine = make_engine(tmp_path, make_workspace(tmp_path / "ws"))
    with pytest.raises(RuntimeError, match="not ready"):
        engine.select_candidates("gpu", ranking="rrf")


def test_empty_repository_gives_clear_error(tmp_path, patched):
    workspace = tmp_path / "empty"
    workspace.mkdir()
    (workspace / "README.md").write_text("no python here\n")
    engine = make_engine(tmp_path, workspace)
    with pytest.raises(RuntimeError, match="No searchable Python symbols"):
        engine.refresh()


@pytest.mark.parametrize("budget", [40, 200, 12000])
def test_build_context_with_rrf_respects_budget(engine, budget):
    result = build_context(
        engine.config,
        "parse_cron_range crontab range",
        max_chars=budget,
        semantic_engine=engine,
        include_dependencies=False,
        ranking="rrf",
    )
    package = result["context"]
    assert result["selection"]["method"] == "rrf"
    assert package["used_chars"] <= budget
    for chunk in package["chunks"]:
        assert chunk["file"] in SOURCES
        assert chunk["start_line"] >= 1


def test_build_context_rrf_multi_file(engine):
    result = build_context(
        engine.config,
        "parse_cron_range and receive_email and detect_gpu",
        max_chars=12000,
        semantic_engine=engine,
        include_dependencies=False,
        ranking="rrf",
    )
    files = {chunk["file"] for chunk in result["context"]["chunks"]}
    assert {"schedule/cron.py", "mail.py", "hardware.py"} <= files


def test_symlinked_source_root_does_not_break_context(tmp_path):
    from developer_toolkit.config import ToolkitConfig
    from developer_toolkit.context.engine import build_context

    workspace = tmp_path / "ws"
    (workspace / "app").mkdir(parents=True)
    (workspace / "app" / "a.py").write_text("def parse_cron_range(x):\n    return x\n")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "leak.py").write_text("SECRET = 'OUTSIDE'\n")
    (workspace / "src").symlink_to(outside, target_is_directory=True)

    result = build_context(ToolkitConfig(workspace=workspace), "parse cron range")

    assert result["dependencies"]["status"] == "source_root_unsupported"
    assert all("OUTSIDE" not in c["content"] for c in result["context"]["chunks"])
    assert [c["file"] for c in result["context"]["chunks"]] == ["app/a.py"]
