"""Compare grounded evaluation runs (same dataset) against a baseline run.

    PYTHONPATH=src:benchmarks uv run python benchmarks/compare_grounded_evaluations.py \
        --baseline A0=path.json --run A2=path.json --run B=path.json \
        --method semantic --output comparison.json

Rows are matched by (task_id, budget) for one method. Every per-task change in
evidence line coverage, target symbol coverage and hard-negative ratio is
listed; improvements and regressions are counted the same way. With n tasks
this small, averages are descriptive only.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

METRICS = (
    "recall_at_10",
    "recall_at_50",
    "reciprocal_rank",
    "target_symbol_coverage",
    "evidence_line_coverage",
    "annotated_evidence_char_ratio",
    "hard_negative_char_ratio",
    "duplicate_char_ratio",
    "used_chars",
    "serialized_chars",
    "chunks",
    "unique_files",
    "short_chunks",
    "truncated_chunks",
    "partial_symbol_chunks",
    "retrieval_seconds",
    "packing_seconds",
)
DELTA_METRICS = (
    "evidence_line_coverage",
    "target_symbol_coverage",
    "hard_negative_char_ratio",
    "reciprocal_rank",
)


def load(spec: str) -> tuple[str, dict]:
    label, _, path = spec.partition("=")
    if not path:
        raise SystemExit(f"expected LABEL=PATH, got {spec}")
    return label, json.loads(Path(path).read_text(encoding="utf-8"))


def summarize(rows: list[dict]) -> dict:
    out: dict = {"cases": len(rows)}
    for metric in METRICS:
        values = [r[metric] for r in rows if r.get(metric) is not None]
        out[metric] = round(mean(values), 4) if values else None
    out["empty_chunks_total"] = sum(r["empty_chunks"] for r in rows)
    out["budget_violations"] = sum(not r["budget_respected"] for r in rows)
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--run", action="append", default=[])
    parser.add_argument("--method", default="semantic")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if args.output.exists():
        raise SystemExit(f"refusing to overwrite {args.output}")

    base_label, base = load(args.baseline)
    runs = dict([load(spec) for spec in args.run])
    runs = {base_label: base, **runs}

    datasets = {r["dataset"]["sha256"] for r in runs.values()}
    if len(datasets) != 1:
        raise SystemExit("runs use different datasets")

    def rows(report: dict) -> dict[tuple[str, int], dict]:
        return {
            (r["task_id"], r["budget"]): r
            for r in report["results"]
            if r["method"] == args.method
        }

    indexed = {label: rows(report) for label, report in runs.items()}
    keys = sorted(indexed[base_label])
    budgets = sorted({b for _, b in keys})

    comparison: dict = {
        "schema": "grounded-comparison/1",
        "method": args.method,
        "dataset_sha256": datasets.pop(),
        "baseline": base_label,
        "runs": {
            label: {
                "label": report["label"],
                "recorded_at": report["recorded_at"],
                "configuration": {
                    k: report["configuration"].get(k)
                    for k in ("representation", "window", "packing")
                },
                "index": {
                    k: report["index"].get(k)
                    for k in ("documents", "chunks", "matrix_bytes", "cache_misses")
                },
                "parity": all(p["chunks_identical"] for p in report["parity_checks"]),
                "availability_problems": len(report.get("availability_problems", [])),
            }
            for label, report in runs.items()
        },
        "summary": {},
        "by_file_scope": {},
        "by_category": {},
        "per_task": [],
        "changes": {},
    }

    for label, table in indexed.items():
        missing = set(keys) - set(table)
        if missing:
            raise SystemExit(f"{label} lacks rows {sorted(missing)[:3]}")
        comparison["summary"][label] = {}
        comparison["by_file_scope"][label] = {}
        comparison["by_category"][label] = {}
        for budget in budgets:
            selected = [table[k] for k in keys if k[1] == budget]
            comparison["summary"][label][budget] = summarize(selected)
            comparison["by_file_scope"][label][budget] = {
                scope: summarize(
                    [
                        r
                        for r in selected
                        if r["single_file_task"] == (scope == "single")
                    ]
                )
                for scope in ("single", "multi")
            }
            by_category = defaultdict(list)
            for row in selected:
                by_category[row["category"]].append(row)
            comparison["by_category"][label][budget] = {
                c: summarize(items) for c, items in sorted(by_category.items())
            }

    for key in keys:
        entry = {"task_id": key[0], "budget": key[1]}
        base_row = indexed[base_label][key]
        entry["category"] = base_row["category"]
        entry["single_file_task"] = base_row["single_file_task"]
        for label, table in indexed.items():
            row = table[key]
            entry[label] = {
                "evidence_line_coverage": row["evidence_line_coverage"],
                "target_symbol_coverage": row["target_symbol_coverage"],
                "hard_negative_char_ratio": row["hard_negative_char_ratio"],
                "reciprocal_rank": row["reciprocal_rank"],
                "target_ranks": row["target_ranks"],
            }
        comparison["per_task"].append(entry)

    for label in runs:
        if label == base_label:
            continue
        counts = {}
        for budget in budgets:
            per_metric = {}
            for metric in DELTA_METRICS:
                improved, regressed = [], []
                for key in keys:
                    if key[1] != budget:
                        continue
                    old = indexed[base_label][key][metric] or 0.0
                    new = indexed[label][key][metric] or 0.0
                    delta = round(new - old, 4)
                    # A lower hard-negative ratio is the improvement.
                    better = (
                        delta < 0 if metric == "hard_negative_char_ratio" else delta > 0
                    )
                    if delta and better:
                        improved.append([key[0], delta])
                    elif delta:
                        regressed.append([key[0], delta])
                per_metric[metric] = {"improved": improved, "regressed": regressed}
            counts[budget] = per_metric
        comparison["changes"][label] = counts

    args.output.write_text(json.dumps(comparison, indent=2), encoding="utf-8")

    header = "label      budget  evid_cov  sym_cov  hn_ratio  R@10  MRR  chars  files"
    print(header)
    for label in runs:
        for budget in budgets:
            s = comparison["summary"][label][budget]
            print(
                f"{label:10} {budget:6}  {s['evidence_line_coverage']:.3f}    "
                f"{s['target_symbol_coverage']:.3f}   {s['hard_negative_char_ratio']:.3f}"
                f"   {s['recall_at_10']:.2f}  {s['reciprocal_rank']:.2f}"
                f"  {s['used_chars']:.0f}  {s['unique_files']:.1f}"
            )
    for label, counts in comparison["changes"].items():
        for budget, metrics in counts.items():
            e = metrics["evidence_line_coverage"]
            print(
                f"{label} @{budget}: evidence +{len(e['improved'])} / "
                f"-{len(e['regressed'])}"
            )
    print("wrote", args.output)


if __name__ == "__main__":
    main()
