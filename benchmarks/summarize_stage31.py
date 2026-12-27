"""Stage 31 pre-registered metrics from run_grounded_evaluation result files.

Primary metric: evidence item recall = share of a task's evidence items with
at least 50 % of their non-blank lines in the package (mean over tasks).
Several result files may be combined (task-weighted), e.g. OJ dev + supplement
+ Celery dev.

    uv run python benchmarks/summarize_stage31.py FILE [FILE ...] \
        [--budget 12000] [--by-category] [--json OUT]
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path

ITEM_THRESHOLD = 0.5


def row_metrics(row: dict) -> dict:
    items = list(row["evidence_coverage_per_item"].values())
    return {
        "item_recall": sum(v >= ITEM_THRESHOLD for v in items) / len(items),
        "any_overlap": sum(v > 0 for v in items) / len(items),
        "line_coverage": row["evidence_line_coverage"],
        "density": row["annotated_evidence_char_ratio"],
        "hard_negative_ratio": row["hard_negative_char_ratio"],
        "symbol_coverage": row["target_symbol_coverage"],
        "recall_at_10": row["recall_at_10"],
        "recall_at_50": row["recall_at_50"],
        "mrr": row["reciprocal_rank"],
        "used_chars": row["used_chars"],
        "serialized_chars": row.get("serialized_chars", row["used_chars"]),
        "latency_s": row.get("retrieval_seconds", 0.0) + row.get("packing_seconds", 0.0),
        "errors": row.get("extraction_errors", 0),
        "empty_package": int(row.get("chunks", 0) == 0),
    }


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return float("nan")
    index = min(len(ordered) - 1, max(0, round(q * (len(ordered) - 1))))
    return ordered[index]


def aggregate(rows: list[dict]) -> dict:
    metrics = [row_metrics(r) for r in rows]
    out: dict = {"n": len(metrics)}
    for key in metrics[0]:
        values = [m[key] for m in metrics]
        out[key] = round(statistics.fmean(values), 4)
    for key in ("item_recall", "used_chars", "latency_s"):
        values = [m[key] for m in metrics]
        out[f"{key}_median"] = round(statistics.median(values), 4)
        out[f"{key}_p10"] = round(percentile(values, 0.1), 4)
        out[f"{key}_p90"] = round(percentile(values, 0.9), 4)
    out["latency_s_p95"] = round(percentile([m["latency_s"] for m in metrics], 0.95), 4)
    out["est_tokens_mean"] = round(out["serialized_chars"] / 4)
    return out


def load_rows(paths: list[Path]) -> list[dict]:
    rows: list[dict] = []
    for path in paths:
        data = json.loads(path.read_text())
        rows.extend(r for r in data["results"] if "evidence_coverage_per_item" in r)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--budget", type=int, action="append")
    parser.add_argument("--by-category", action="store_true")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()

    rows = load_rows(args.files)
    groups: dict = defaultdict(list)
    for row in rows:
        if args.budget and row["budget"] not in args.budget:
            continue
        key = (row["method"], row["budget"])
        if args.by_category:
            key = (*key, row["category"])
        groups[key].append(row)

    summary = {" | ".join(map(str, k)): aggregate(v) for k, v in sorted(groups.items())}
    cols = ["n", "item_recall", "any_overlap", "line_coverage", "density",
            "symbol_coverage", "recall_at_10", "mrr", "used_chars", "latency_s_p95"]
    print("key".ljust(44) + "".join(c[:11].rjust(12) for c in cols))
    for key, agg in summary.items():
        print(key[:44].ljust(44) + "".join(f"{agg[c]:>12}" for c in cols))
    if args.json:
        args.json.write_text(json.dumps(summary, indent=1) + "\n")


if __name__ == "__main__":
    main()
