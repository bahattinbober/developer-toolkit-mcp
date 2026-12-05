"""Evaluate hybrid retrieval using saved candidate rankings."""

import argparse
import json
import time
from pathlib import Path

from retrieval_metrics import (
    evaluate_retrieval,
    summarize_retrieval,
)

from developer_toolkit.retrieval.fusion import (
    reciprocal_rank_fusion,
)

STRATEGIES = {
    "semantic_baseline": {
        "ranked": 0,
        "bm25_production": 0,
        "semantic_production": 1,
    },
    "dual_rrf": {
        "ranked": 0,
        "bm25_production": 1,
        "semantic_production": 1,
    },
    "triple_rrf": {
        "ranked": 1,
        "bm25_production": 1,
        "semantic_production": 1,
    },
    "semantic_weighted": {
        "ranked": 1,
        "bm25_production": 1,
        "semantic_production": 2,
    },
    "semantic_heavy": {
        "ranked": 1,
        "bm25_production": 1,
        "semantic_production": 3,
    },
    "fast_weighted": {
        "ranked": 0,
        "bm25_production": 1,
        "semantic_production": 2,
    },
    "fast_heavy": {
        "ranked": 0,
        "bm25_production": 1,
        "semantic_production": 3,
    },
}


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--input", type=Path, required=True)

    parser.add_argument("--output", type=Path, required=True)

    parser.add_argument("--k", type=int, default=60)

    args = parser.parse_args()

    source = json.loads(args.input.read_text(encoding="utf-8"))

    cases = json.loads(
        Path(__file__).with_name("evaluation_cases.json").read_text(encoding="utf-8")
    )

    saved = {(row["id"], row["method"]): row for row in source["results"]}

    report = {
        "source_report": str(args.input),
        "workspace_revision": source["workspace_revision"],
        "model": source["model"],
        "model_digest": source["model_digest"],
        "k": args.k,
        "limit": 50,
        "strategies": STRATEGIES,
        "results": [],
        "summaries": {},
        "oracle": [],
    }

    for case in cases:
        case_id = case["id"]

        targets = [
            (f"src/openjarvis/{file}", symbol) for file, symbol in case["targets"]
        ]

        rankings = {
            method: [tuple(pair) for pair in saved[(case_id, method)]["top_50"]]
            for method in STRATEGIES["semantic_baseline"]
        }

        union = {pair for ranking in rankings.values() for pair in ranking}

        report["oracle"].append(
            {
                "id": case_id,
                "category": case["category"],
                "unique_candidates": len(union),
                "target_recall": sum(target in union for target in targets)
                / len(targets),
                "missing_targets": [
                    target for target in targets if target not in union
                ],
            }
        )

        for strategy, weights in STRATEGIES.items():
            start = time.perf_counter()

            hits = reciprocal_rank_fusion(
                rankings,
                weights=weights,
                k=args.k,
                limit=50,
            )

            fusion_ms = (time.perf_counter() - start) * 1000

            pairs = [(hit.file, hit.qualified_name) for hit in hits]

            metrics = evaluate_retrieval(pairs, targets)

            estimated_retrieval_ms = sum(
                saved[(case_id, method)]["latency_ms"]
                for method, weight in weights.items()
                if weight > 0
            )

            row = {
                "id": case_id,
                "category": case["category"],
                "method": strategy,
                **metrics,
                "latency_ms": fusion_ms,
                "estimated_sequential_ms": (estimated_retrieval_ms + fusion_ms),
                "top_50": pairs,
                "top_10_details": [
                    {
                        "file": hit.file,
                        "qualified_name": (hit.qualified_name),
                        "score": hit.score,
                        "ranks": hit.ranks,
                    }
                    for hit in hits[:10]
                ],
            }

            report["results"].append(row)

            print(
                case_id,
                strategy,
                "ranks:",
                metrics["ranks"],
                "recall:",
                metrics["recall_at_50"],
            )

    categories = sorted({case["category"] for case in cases})

    for strategy in STRATEGIES:
        rows = [row for row in report["results"] if row["method"] == strategy]

        overall = summarize_retrieval(rows)

        overall["estimated_sequential_ms"] = round(
            sum(row["estimated_sequential_ms"] for row in rows) / len(rows),
            4,
        )

        report["summaries"][strategy] = {
            "overall": overall,
            **{
                category: summarize_retrieval(
                    [row for row in rows if row["category"] == category]
                )
                for category in categories
            },
        }

    report["oracle_mean_recall"] = sum(
        row["target_recall"] for row in report["oracle"]
    ) / len(report["oracle"])

    args.output.parent.mkdir(parents=True, exist_ok=True)

    args.output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nOVERALL SUMMARY")

    for strategy, summary in report["summaries"].items():
        print(f"\n{strategy.upper()}")
        print(json.dumps(summary["overall"], indent=2))

    print(
        "\nORACLE MEAN RECALL:",
        report["oracle_mean_recall"],
    )

    print("\nMISSING TARGETS")

    for row in report["oracle"]:
        if row["missing_targets"]:
            print(
                row["id"],
                row["missing_targets"],
            )

    print("\nREPORT:", args.output)
    print("HYBRID EVALUATION: PASS")


if __name__ == "__main__":
    main()
