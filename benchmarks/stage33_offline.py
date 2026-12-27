"""Stage 33 offline retrieval evaluation (no generation model).

    PYTHONPATH=src:benchmarks uv run python benchmarks/stage33_offline.py \
        --tasks benchmarks/grounded_tasks_stage33_development.json \
        --configs bm25,rrf,A0,A2 --budgets 4000,8000,12000,24000 \
        --cache-path SCRATCH.sqlite3 --output OUT.json

Validation needs --allow-validation, the final held-out set
--allow-final-holdout. Refuses to overwrite an existing output.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from collections import defaultdict
from pathlib import Path

import stage33_retrieval  # noqa: F401  (registers experimental configurations)
from grounded_tasks import load_task_file
from stage33_lab import CONFIGS, Lab

FIELDS = (
    "item_recall",
    "evidence_line_coverage",
    "annotated_evidence_char_ratio",
    "target_symbol_coverage",
    "recall_at_10",
    "recall_at_50",
    "reciprocal_rank",
    "duplicate_char_ratio",
    "used_chars",
    "serialized_chars",
    "chunks",
    "seconds",
)


def summarize(rows: list[dict]) -> dict:
    out: dict[str, dict] = {}
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        groups[(row["config"], row["budget"])].append(row)
    for (config, budget), group in sorted(groups.items()):
        entry: dict = {"n": len(group)}
        for field in FIELDS:
            values = [r[field] for r in group if r.get(field) is not None]
            if values:
                entry[field] = round(statistics.mean(values), 4)
        seconds = sorted(r["seconds"] for r in group)
        entry["p95_seconds"] = seconds[min(len(seconds) - 1, int(0.95 * len(seconds)))]
        out[f"{config} | {budget}"] = entry
    return out


def by_group(rows: list[dict], key: str, budget: int) -> dict:
    out: dict[str, dict[str, float]] = defaultdict(dict)
    groups: dict[tuple, list[float]] = defaultdict(list)
    for row in rows:
        if row["budget"] == budget:
            groups[(row[key], row["config"])].append(row["item_recall"])
    for (value, config), values in sorted(groups.items()):
        out[value][config] = round(statistics.mean(values), 4)
    return dict(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--configs", required=True)
    parser.add_argument("--budgets", default="4000,8000,12000,24000")
    parser.add_argument("--cache-path", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-validation", action="store_true")
    parser.add_argument("--allow-final-holdout", action="store_true")
    parser.add_argument("--query-field", default="query", help="task field used as the query")
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"refusing to overwrite {args.output}")
    task_file = load_task_file(args.tasks)
    split = task_file.data["split"]
    if split == "validation" and not args.allow_validation:
        raise SystemExit("validation needs --allow-validation")
    if split == "final_holdout" and not args.allow_final_holdout:
        raise SystemExit("final held-out needs --allow-final-holdout")
    configs = args.configs.split(",")
    for config in configs:
        if config not in CONFIGS:
            raise SystemExit(f"unknown config {config}")
    budgets = [int(b) for b in args.budgets.split(",")]

    rows: list[dict] = []
    labs: dict[str, Lab] = {}
    for task in task_file.tasks:
        repository = task["repository"]
        if repository not in labs:
            hint = task_file.data["repositories"][repository]["local_path_hint"]
            labs[repository] = Lab(Path(hint), args.cache_path)
        lab = labs[repository]
        query = task[args.query_field]
        for config in configs:
            for budget in budgets:
                built = lab.build(config, query, budget=budget)
                row = lab.metrics(task, built)
                row.update(
                    task_id=task["id"],
                    repository=repository,
                    category=task["category"],
                    difficulty=task.get("difficulty"),
                    config=config,
                    budget=budget,
                )
                rows.append(row)
    report = {
        "schema": "stage33-offline/1",
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dataset": {"path": str(args.tasks), "split": split, "sha256": task_file.sha256},
        "configs": configs,
        "budgets": budgets,
        "query_field": args.query_field,
        "summary": summarize(rows),
        "by_repository_12k": by_group(rows, "repository", 12000),
        "by_category_12k": by_group(rows, "category", 12000),
        "rows": rows,
    }
    args.output.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n")
    for key, value in report["summary"].items():
        print(f"{key:28s} item={value.get('item_recall')} line={value.get('evidence_line_coverage')} "
              f"dens={value.get('annotated_evidence_char_ratio')} mrr={value.get('reciprocal_rank')} "
              f"ser={value.get('serialized_chars')} p95={value['p95_seconds']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
