"""Regression benchmark for context generation."""

import argparse
import json
import subprocess
import time
from pathlib import Path
from statistics import mean

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.engine import build_context


def evaluate_case(config, case, budget):
    start = time.perf_counter()

    result = build_context(
        config,
        case["task"],
        max_chars=budget,
    )

    elapsed = time.perf_counter() - start
    package = result["context"]
    chunks = package["chunks"]

    rank = next(
        (
            index
            for index, chunk in enumerate(chunks, start=1)
            if chunk["file"] == case["target_file"]
            and chunk["symbol"] == case["target_symbol"]
        ),
        None,
    )

    expected_lines = set(range(case["start_line"], case["end_line"] + 1))

    covered_lines = set()
    target_chars = 0

    for chunk in chunks:
        if chunk["file"] != case["target_file"]:
            continue

        target_chars += chunk["character_count"]

        covered_lines.update(
            range(
                chunk["start_line"],
                chunk["end_line"] + 1,
            )
        )

    pretty_size = len(json.dumps(result, indent=2, ensure_ascii=False))

    compact_size = len(
        json.dumps(
            result,
            separators=(",", ":"),
            ensure_ascii=False,
        )
    )

    return {
        "id": case["id"],
        "budget": budget,
        "rank": rank,
        "hit_at_1": rank == 1,
        "hit_at_5": rank is not None and rank <= 5,
        "reciprocal_rank": 1 / rank if rank else 0,
        "target_coverage": round(
            len(covered_lines & expected_lines) / len(expected_lines),
            4,
        ),
        "target_file_share": round(
            target_chars / max(package["used_chars"], 1),
            4,
        ),
        "source_chars": package["used_chars"],
        "pretty_json_chars": pretty_size,
        "compact_json_chars": compact_size,
        "latency_seconds": round(elapsed, 4),
        "files": package["total_files"],
        "chunks": package["total_chunks"],
        "errors": package["extraction_errors"],
        "budget_respected": package["used_chars"] <= budget,
    }


def summarize(results):
    return {
        "cases": len(results),
        "hit_at_1": mean(item["hit_at_1"] for item in results),
        "hit_at_5": mean(item["hit_at_5"] for item in results),
        "mrr": mean(item["reciprocal_rank"] for item in results),
        "mean_target_coverage": mean(item["target_coverage"] for item in results),
        "mean_target_file_share": mean(item["target_file_share"] for item in results),
        "mean_latency_seconds": mean(item["latency_seconds"] for item in results),
        "mean_source_chars": mean(item["source_chars"] for item in results),
        "mean_compact_json_chars": mean(item["compact_json_chars"] for item in results),
        "budget_violations": sum(not item["budget_respected"] for item in results),
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--workspace",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--budgets",
        type=int,
        nargs="+",
        default=[4000, 12000, 24000],
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    config = ToolkitConfig(workspace=args.workspace.resolve(strict=True))

    cases = json.loads(
        Path(__file__).with_name("context_cases.json").read_text(encoding="utf-8")
    )

    revision = subprocess.run(
        [
            "git",
            "-C",
            str(config.workspace),
            "rev-parse",
            "HEAD",
        ],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    ).stdout.strip()

    report = {
        "benchmark_type": "development_regression",
        "workspace_revision": revision,
        "results": [],
        "summaries": {},
    }

    for budget in args.budgets:
        results = []

        for case in cases:
            result = evaluate_case(config, case, budget)
            results.append(result)

            print(
                case["id"],
                "budget:",
                budget,
                "rank:",
                result["rank"],
                "coverage:",
                result["target_coverage"],
                "share:",
                result["target_file_share"],
                "time:",
                result["latency_seconds"],
                flush=True,
            )

        report["results"].extend(results)
        report["summaries"][str(budget)] = summarize(results)

    args.output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nSUMMARY")
    print(json.dumps(report["summaries"], indent=2))
    print("\nREPORT:", args.output)


if __name__ == "__main__":
    main()
