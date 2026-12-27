"""Stage 33 context lab: one place that builds every context configuration.

A ``Lab`` holds the indexes for one workspace (symbol and window semantic
indexes, BM25, dependency graph) and returns, for a named configuration, the
same compact JSON text that ``get_task_context`` returns, plus the raw package
for offline metrics. Configurations:

- ``bm25``      BM25 ranking, production post-selection pipeline.
- ``rrf``       RRF(semantic symbol, BM25), production pipeline.
- ``A0``        production default: semantic symbol ranking (same pipeline as
                ``build_context``; equality is checked by tests/historical runs).
- ``A2``        window index + matched-window packing (Stage 30.3.10).
- further names are registered by :mod:`stage33_retrieval` (experimental).

Retrieval only, read-only: source is read through the toolkit's secure
readers. No generation model is called here.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from grounded_tasks import _SourceCache
from run_grounded_evaluation import (
    PackingOptions,
    Rankers,
    build_package,
    context_metrics,
    ranking_metrics,
)

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine
from developer_toolkit.retrieval.windows import WindowConfig
from developer_toolkit.tools.dependency_graph import build_dependency_graph

# name -> function(lab, query, budget, max_chunks) -> (result, compact, ranking, meta)
Builder = Callable[["Lab", str, int, int], tuple[dict, str, list[str], dict]]
CONFIGS: dict[str, Builder] = {}


def register(name: str) -> Callable[[Builder], Builder]:
    def wrap(function: Builder) -> Builder:
        CONFIGS[name] = function
        return function

    return wrap


@dataclass
class Lab:
    workspace: Path
    cache_path: Path
    representations: tuple[str, ...] = ("symbol", "window")
    config: ToolkitConfig = field(init=False)
    rankers: dict[str, Rankers] = field(init=False, default_factory=dict)
    graph: dict | None = field(init=False, default=None)
    cache: _SourceCache = field(init=False)
    build_seconds: dict[str, float] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        self.workspace = Path(self.workspace).expanduser()
        self.config = ToolkitConfig(workspace=self.workspace)
        for representation in self.representations:
            started = time.perf_counter()
            engine = SemanticRetrievalEngine(
                self.config,
                cache_path=self.cache_path,
                representation=representation,
                window_config=WindowConfig(40, 10) if representation == "window" else None,
            )
            engine.refresh()
            self.rankers[representation] = Rankers(self.config, engine)
            self.build_seconds[representation] = time.perf_counter() - started
        if (self.workspace / "src").is_dir():
            self.graph = build_dependency_graph(self.config, source_root="src")
        self.cache = _SourceCache(self.workspace)
        self.rankers[self.representations[0]].engine.client.embed_query("warm up")

    def pipeline(
        self,
        query: str,
        ranking: list[str],
        method: str,
        budget: int,
        max_chunks: int,
        representation: str = "symbol",
        options: PackingOptions | None = None,
    ) -> tuple[dict, str]:
        options = options or PackingOptions()
        rankers = self.rankers[representation]
        primary = rankers.candidates(ranking, method)
        meta = {
            "method": method,
            "candidate_limit": 50,
            "total_candidates": len(primary),
            "truncated": False,
            "parse_errors": 0,
        }
        result, compact, _ = build_package(
            self.config, query, primary, self.graph, budget, max_chunks, meta, options
        )
        return result, compact

    def build(
        self, name: str, query: str, budget: int = 12000, max_chunks: int = 20
    ) -> dict:
        started = time.perf_counter()
        result, compact, ranking, meta = CONFIGS[name](self, query, budget, max_chunks)
        return {
            "config": name,
            "result": result,
            "compact": compact,
            "ranking": ranking,
            "meta": meta,
            "seconds": time.perf_counter() - started,
        }

    def metrics(self, task: dict, built: dict) -> dict:
        representation = built["meta"].get("representation", "symbol")
        symbols = {}
        for entry in [*task["required_symbols"], *task.get("hard_negatives", [])]:
            ranges = self.cache.symbols(entry["file"]).get(entry["qualified_name"])
            if ranges:
                symbols[(entry["file"], entry["qualified_name"])] = (
                    entry["file"],
                    *ranges[0],
                )
        package = built["result"]["context"]
        row = context_metrics(task, package, self.cache, symbols)
        row.update(ranking_metrics(task, built["ranking"], self.rankers[representation]))
        items = list(row["evidence_coverage_per_item"].values())
        row["item_recall"] = (
            sum(1 for value in items if value is not None and value >= 0.5) / len(items)
            if items
            else None
        )
        row["serialized_chars"] = len(built["compact"])
        row["seconds"] = round(built["seconds"], 4)
        row.update({f"meta_{k}": v for k, v in built["meta"].items()})
        row.pop("chunk_list", None)
        return row


@register("bm25")
def _bm25(lab: Lab, query: str, budget: int, max_chunks: int):
    ranking = lab.rankers["symbol"].bm25_rank(query)
    result, compact = lab.pipeline(query, ranking, "bm25", budget, max_chunks)
    return result, compact, ranking, {}


@register("rrf")
def _rrf(lab: Lab, query: str, budget: int, max_chunks: int):
    ranking = lab.rankers["symbol"].rrf(query)
    result, compact = lab.pipeline(query, ranking, "rrf_semantic_bm25", budget, max_chunks)
    return result, compact, ranking, {}


@register("A0")
def _a0(lab: Lab, query: str, budget: int, max_chunks: int):
    ranking = lab.rankers["symbol"].semantic(query)
    result, compact = lab.pipeline(query, ranking, "semantic", budget, max_chunks)
    return result, compact, ranking, {}


@register("A2")
def _a2(lab: Lab, query: str, budget: int, max_chunks: int):
    ranking = lab.rankers["window"].semantic(query)
    result, compact = lab.pipeline(
        query,
        ranking,
        "semantic",
        budget,
        max_chunks,
        representation="window",
        options=PackingOptions(match_windows=True),
    )
    return result, compact, ranking, {"representation": "window"}
