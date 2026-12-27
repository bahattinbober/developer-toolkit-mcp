"""Measure semantic index cost: cold build, warm build, memory and query latency.

Run once per (repository, representation) in its own process so memory
figures are not mixed. The cache path must not exist (cold build); the warm
build reuses it. Query latency is split into query embedding (Ollama) and
vector search, repeated and reported as medians.

    PYTHONPATH=src:benchmarks uv run python benchmarks/measure_index_cost.py \
        --workspace ~/AI/celery --tasks benchmarks/grounded_tasks_celery_development.json \
        --representation window --cache-path /tmp/.../cache.sqlite3 --output out.json
"""

from __future__ import annotations

import argparse
import json
import resource
import time
from dataclasses import asdict
from pathlib import Path
from statistics import median

from grounded_tasks import git_revision, load_task_file

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine
from developer_toolkit.retrieval.windows import WindowConfig


def rss_kib() -> int | None:
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmRSS:"):
            return int(line.split()[1])
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--representation", choices=("symbol", "window"), required=True)
    parser.add_argument("--window-lines", type=int, default=WindowConfig().lines)
    parser.add_argument("--window-overlap", type=int, default=WindowConfig().overlap)
    parser.add_argument("--cache-path", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if args.output.exists():
        raise SystemExit(f"refusing to overwrite {args.output}")
    if args.cache_path.exists():
        raise SystemExit("cache path exists; a cold build needs a new cache")

    workspace = args.workspace.expanduser().resolve(strict=True)
    config = ToolkitConfig(workspace=workspace)
    window = (
        WindowConfig(lines=args.window_lines, overlap=args.window_overlap)
        if args.representation == "window"
        else None
    )

    def engine() -> SemanticRetrievalEngine:
        return SemanticRetrievalEngine(
            config,
            cache_path=args.cache_path,
            representation=args.representation,
            window_config=window,
        )

    rss_start = rss_kib()
    cold_engine = engine()
    cold = cold_engine.refresh()
    rss_cold = rss_kib()
    del cold_engine

    warm_engine = engine()
    warm = warm_engine.refresh()
    rss_warm = rss_kib()

    snapshot = warm_engine._get_snapshot()
    queries = [task["query"] for task in load_task_file(args.tasks).tasks]
    warm_engine.client.embed_query("warm up")

    embed_times, search_times = [], []
    for query in queries:
        for _ in range(args.repeats):
            started = time.perf_counter()
            vector = warm_engine.client.embed_query(query)
            embed_times.append(time.perf_counter() - started)
            started = time.perf_counter()
            snapshot.index.search(vector, limit=500, unique_documents=True)
            search_times.append(time.perf_counter() - started)

    result = {
        "schema": "index-cost/1",
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "workspace": str(workspace),
        "revision": git_revision(workspace),
        "representation": args.representation,
        "window": asdict(window) if window else None,
        "model": warm_engine.client.config.model,
        "model_digest": snapshot.identity.digest,
        "cold_build": asdict(cold),
        "warm_build": asdict(warm),
        "rss_kib": {"start": rss_start, "after_cold": rss_cold, "after_warm": rss_warm},
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "cache_file_bytes": args.cache_path.stat().st_size,
        "query_latency": {
            "queries": len(queries),
            "repeats": args.repeats,
            "embed_median_seconds": round(median(embed_times), 5),
            "search_median_seconds": round(median(search_times), 5),
            "search_max_seconds": round(max(search_times), 5),
        },
    }
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("cold_build", "query_latency")}, indent=1))


if __name__ == "__main__":
    main()
