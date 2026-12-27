"""Stage 31.3: per-evidence-item loss attribution through the context pipeline.

For every evidence item the "owner" document is the innermost indexed symbol
document containing most of the item's non-blank lines. Each item is then
attributed to the first stage that loses it:

  covered          >= 50 % of its non-blank lines are packed
  no_owner         no indexed document overlaps it (module-level code)
  not_retrieved    owner not in the method's top DIAGNOSTIC_DEPTH ranking
  below_cutoff     owner ranked, but below the CANDIDATE_LIMIT candidates
  not_packed       owner is a candidate but none of its lines were packed
                   (budget, chunk limit, per-file cap or covered-range order)
  truncated        owner packed partially; evidence outside the packed slice

Development split only (refuses other splits).

    PYTHONPATH=src:benchmarks uv run python benchmarks/diagnose_stage31.py \
        --workspace ~/AI/OpenJarvis --tasks benchmarks/grounded_tasks_development.json \
        --cache-path PATH --output OUT.json
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from grounded_tasks import _SourceCache, load_task_file
from run_grounded_evaluation import (
    CANDIDATE_LIMIT,
    MAX_CHUNKS,
    PackingOptions,
    Rankers,
    _nonblank,
    build_package,
)

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.focus import FocusConfig
from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine
from developer_toolkit.tools.dependency_graph import build_dependency_graph

STAGES = ("covered", "no_owner", "not_retrieved", "below_cutoff", "not_packed", "truncated")


def owner_document(rankers: Rankers, file: str, wanted: set[int]) -> str | None:
    best: tuple[int, int, str] | None = None
    for document_id, document in rankers.documents.items():
        if document.file != file:
            continue
        inside = sum(document.start_line <= n <= document.end_line for n in wanted)
        if inside == 0:
            continue
        size = document.end_line - document.start_line
        key = (-inside, size, document_id)
        if best is None or key < best:
            best = key
    return best[2] if best else None


def diagnose(args: argparse.Namespace) -> dict:
    task_file = load_task_file(args.tasks)
    if task_file.data["split"] != "development":
        raise SystemExit("diagnostics run on the development split only")
    workspace = args.workspace.expanduser().resolve(strict=True)
    config = ToolkitConfig(workspace=workspace)
    engine = SemanticRetrievalEngine(config, cache_path=args.cache_path)
    engine.refresh()
    graph = None
    if (workspace / "src").is_dir():
        graph = build_dependency_graph(config, source_root="src")
    rankers = Rankers(config, engine)
    cache = _SourceCache(workspace)
    options = PackingOptions(focus=FocusConfig(*args.focus) if args.focus else None)

    items_out = []
    for task in task_file.tasks:
        for method in args.methods:
            ranking = rankers.rank(method, task["query"])
            position = {doc: i + 1 for i, doc in enumerate(ranking)}
            primary = rankers.candidates(ranking, method)
            packages = {}
            for budget in args.budgets:
                result, _, _ = build_package(
                    config, task["query"], primary, graph, budget, MAX_CHUNKS,
                    {"method": method, "truncated": False, "parse_errors": 0}, options,
                )
                packed: set[tuple[str, int]] = set()
                for chunk in result["context"]["chunks"]:
                    for offset in range(chunk["content"].count("\n") + 1):
                        packed.add((chunk["file"], chunk["start_line"] + offset))
                packages[budget] = (packed, result["context"]["chunks"])
            for evidence in task["evidence"]:
                lines = cache.lines(evidence["file"])
                wanted = _nonblank(lines, *evidence["lines"])
                owner = owner_document(rankers, evidence["file"], wanted)
                doc = rankers.documents.get(owner) if owner else None
                rank = position.get(owner) if owner else None
                record = {
                    "task_id": task["id"],
                    "category": task["category"],
                    "evidence": evidence["id"],
                    "method": method,
                    "owner": f"{doc.file}::{doc.qualified_name}" if doc else None,
                    "owner_lines": [doc.start_line, doc.end_line] if doc else None,
                    "evidence_offset_in_owner": (
                        evidence["lines"][0] - doc.start_line if doc else None
                    ),
                    "owner_rank": rank,
                    "stage": {},
                    "coverage": {},
                }
                for budget, (packed, chunks) in packages.items():
                    covered = sum((evidence["file"], n) in packed for n in wanted)
                    coverage = covered / len(wanted) if wanted else 0.0
                    owner_packed = doc is not None and any(
                        c["file"] == doc.file
                        and c["start_line"] <= doc.end_line
                        and c["end_line"] >= doc.start_line
                        for c in chunks
                    )
                    if coverage >= 0.5:
                        stage = "covered"
                    elif doc is None:
                        stage = "no_owner"
                    elif rank is None:
                        stage = "not_retrieved"
                    elif rank > CANDIDATE_LIMIT:
                        stage = "below_cutoff"
                    elif not owner_packed:
                        stage = "not_packed"
                    else:
                        stage = "truncated"
                    record["stage"][str(budget)] = stage
                    record["coverage"][str(budget)] = round(coverage, 3)
                items_out.append(record)

    summary: dict = {}
    for method in args.methods:
        for budget in args.budgets:
            counts = Counter(
                r["stage"][str(budget)] for r in items_out if r["method"] == method
            )
            summary[f"{method}|{budget}"] = {s: counts.get(s, 0) for s in STAGES}
    return {
        "schema": "stage31-diagnostics/1",
        "dataset": {"path": str(args.tasks), "sha256": task_file.sha256},
        "workspace": str(workspace),
        "candidate_limit": CANDIDATE_LIMIT,
        "focus": args.focus,
        "summary": summary,
        "items": items_out,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cache-path", type=Path)
    parser.add_argument("--methods", nargs="+", default=["semantic", "bm25", "rrf_semantic_bm25"])
    parser.add_argument("--budgets", type=int, nargs="+", default=[12000, 24000])
    parser.add_argument("--focus", type=int, nargs=3)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"refusing to overwrite {args.output}")
    report = diagnose(args)
    args.output.write_text(json.dumps(report, indent=1) + "\n")
    for key, counts in report["summary"].items():
        print(key.ljust(28), "  ".join(f"{s}={n}" for s, n in counts.items()))


if __name__ == "__main__":
    main()
