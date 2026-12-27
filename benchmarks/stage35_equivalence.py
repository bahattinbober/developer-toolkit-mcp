"""Check that production RRF (SemanticRetrievalEngine ranking="rrf" through
build_context) reproduces the Stage 33 benchmark RRF configuration.

Compares, per task: the fused ranking (document ids) and the packed chunks
(file, start, end) at a 12k budget. Development tasks only.

    PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_equivalence.py \
        --tasks benchmarks/grounded_tasks_stage33_development.json --cache-path C --output O
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from grounded_tasks import load_task_file
from stage33_lab import Lab
from stage33_tasks import repo_root

from developer_toolkit.context.engine import build_context


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--cache-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    task_file = load_task_file(args.tasks)
    if task_file.data["split"] != "development":
        raise SystemExit("development tasks only")
    labs: dict[str, Lab] = {}
    rows = []
    for task in task_file.tasks:
        name = task["repository"]
        if name not in labs:
            labs[name] = Lab(repo_root(name), args.cache_path, representations=("symbol",))
        lab = labs[name]
        engine = lab.rankers["symbol"].engine
        query = task["query"]
        bench_ranking = lab.rankers["symbol"].rrf(query)[:50]
        prod_ranking = [d.document_id for d, _ in engine.rrf_search(query, limit=50)]
        bench = lab.build("rrf", query, budget=12000)["result"]["context"]["chunks"]
        prod = build_context(
            lab.config, query, max_chars=12000, semantic_engine=engine, ranking="rrf",
            include_dependencies=(repo_root(name) / "src").is_dir(),
        )["context"]["chunks"]
        key = lambda chunks: [(c["file"], c["start_line"], c["end_line"]) for c in chunks]
        rows.append(
            {
                "task_id": task["id"],
                "ranking_equal": bench_ranking == prod_ranking,
                "chunks_equal": key(bench) == key(prod),
                "bench_chunks": len(bench),
                "prod_chunks": len(prod),
            }
        )
        print(rows[-1], flush=True)
    summary = {
        "tasks": len(rows),
        "ranking_equal": sum(r["ranking_equal"] for r in rows),
        "chunks_equal": sum(r["chunks_equal"] for r in rows),
    }
    args.output.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
    print(summary)
    return 0 if summary["ranking_equal"] == summary["chunks_equal"] == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
