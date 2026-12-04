"""Compare lexical, ranked and full context retrieval."""

import argparse
import json
import subprocess
import time
from pathlib import Path
from statistics import mean

from baseline import select_keyword_candidates

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.budget import pack_context
from developer_toolkit.context.candidate_selector import (
    select_candidates,
)
from developer_toolkit.context.engine import build_context
from developer_toolkit.context.formatter import (
    format_compact_context,
)
from developer_toolkit.context.task_analyzer import analyze_task
from developer_toolkit.tools.symbols import extract_symbols


def resolve_targets(config, case):
    targets = []

    for relative, name in case["targets"]:
        file = f"src/openjarvis/{relative}"
        path = config.workspace / file

        symbols = extract_symbols(path.read_bytes())

        matches = [symbol for symbol in symbols if symbol["qualified_name"] == name]

        if len(matches) != 1:
            raise ValueError(f"Invalid target: {file}:{name}")

        targets.append(
            {
                "file": file,
                "symbol": name,
                "start": matches[0]["line"],
                "end": matches[0]["end_line"],
            }
        )

    return targets


def run_method(config, task, budget, method):
    if method == "full":
        result = build_context(
            config,
            task,
            max_chars=budget,
        )

        return (
            result["context"],
            len(format_compact_context(result)),
        )

    if method == "keyword":
        selection = select_keyword_candidates(
            config,
            task,
            limit=50,
        )

    elif method == "ranked":
        selection = select_candidates(
            config,
            analyze_task(task),
            limit=50,
        )

    else:
        raise ValueError(f"Unknown method: {method}")

    package = pack_context(
        config,
        selection["candidates"],
        max_chars=budget,
        max_chunks=20,
        max_lines_per_chunk=120,
        max_chars_per_file=min(8000, budget),
    )

    # Use the same compact source representation.
    output = {
        "task": task,
        "chunks": [
            {
                "file": chunk["file"],
                "symbol": chunk["symbol"],
                "lines": [
                    chunk["start_line"],
                    chunk["end_line"],
                ],
                "truncated": chunk["truncated"],
                "code": chunk["content"],
            }
            for chunk in package["chunks"]
        ],
    }

    size = len(
        json.dumps(
            output,
            ensure_ascii=False,
            separators=(",", ":"),
        )
    )

    return package, size


def evaluate_package(package, targets):
    chunks = package["chunks"]

    ranks = []
    coverages = []

    target_files = {target["file"] for target in targets}

    for target in targets:
        rank = next(
            (
                index
                for index, chunk in enumerate(chunks, start=1)
                if chunk["file"] == target["file"]
                and chunk["symbol"] == target["symbol"]
            ),
            None,
        )

        ranks.append(rank)

        expected = set(
            range(
                target["start"],
                target["end"] + 1,
            )
        )

        covered = set()

        for chunk in chunks:
            if chunk["file"] != target["file"]:
                continue

            covered.update(
                range(
                    chunk["start_line"],
                    chunk["end_line"] + 1,
                )
            )

        coverages.append(len(expected & covered) / len(expected))

    valid_ranks = [rank for rank in ranks if rank is not None]

    best_rank = min(valid_ranks, default=None)

    target_chars = sum(
        chunk["character_count"] for chunk in chunks if chunk["file"] in target_files
    )

    return {
        "hit_at_1": best_rank == 1,
        "hit_at_5": (best_rank is not None and best_rank <= 5),
        "reciprocal_rank": (1 / best_rank if best_rank else 0),
        "target_recall": (len(valid_ranks) / len(targets)),
        "target_recall_at_5": (
            sum(rank is not None and rank <= 5 for rank in ranks) / len(targets)
        ),
        "target_coverage": mean(coverages),
        "all_targets_covered": all(coverage == 1 for coverage in coverages),
        "target_file_share": (target_chars / max(package["used_chars"], 1)),
        "target_ranks": ranks,
        "target_coverages": coverages,
    }


def summarize(results):
    metrics = [
        "hit_at_1",
        "hit_at_5",
        "reciprocal_rank",
        "target_recall",
        "target_recall_at_5",
        "target_coverage",
        "all_targets_covered",
        "target_file_share",
        "latency_seconds",
        "source_chars",
        "output_chars",
    ]

    return {
        "cases": len(results),
        **{
            metric: round(
                mean(row[metric] for row in results),
                4,
            )
            for metric in metrics
        },
        "budget_violations": sum(not row["budget_respected"] for row in results),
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
        default=[4000, 12000],
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    config = ToolkitConfig(workspace=args.workspace.resolve(strict=True))

    cases = json.loads(
        Path(__file__).with_name("evaluation_cases.json").read_text(encoding="utf-8")
    )

    methods = ["keyword", "ranked", "full"]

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
        check=True,
    ).stdout.strip()

    report = {
        "workspace_revision": revision,
        "results": [],
        "summaries": {},
    }

    total = len(cases) * len(methods) * len(args.budgets)
    completed = 0

    for case in cases:
        targets = resolve_targets(config, case)

        for budget in args.budgets:
            for method in methods:
                start = time.perf_counter()

                package, size = run_method(
                    config,
                    case["task"],
                    budget,
                    method,
                )

                elapsed = time.perf_counter() - start

                metrics = evaluate_package(
                    package,
                    targets,
                )

                row = {
                    "id": case["id"],
                    "category": case["category"],
                    "method": method,
                    "budget": budget,
                    **metrics,
                    "latency_seconds": elapsed,
                    "source_chars": package["used_chars"],
                    "output_chars": size,
                    "budget_respected": (package["used_chars"] <= budget),
                    "extraction_errors": (package["extraction_errors"]),
                }

                report["results"].append(row)

                completed += 1

                print(
                    f"[{completed}/{total}]",
                    case["id"],
                    method,
                    budget,
                    "coverage:",
                    round(metrics["target_coverage"], 3),
                    "recall:",
                    round(metrics["target_recall"], 3),
                    "time:",
                    round(elapsed, 3),
                    flush=True,
                )

                args.output.write_text(
                    json.dumps(report, indent=2),
                    encoding="utf-8",
                )

    categories = sorted({case["category"] for case in cases})

    for budget in args.budgets:
        for method in methods:
            rows = [
                row
                for row in report["results"]
                if row["budget"] == budget and row["method"] == method
            ]

            report["summaries"][f"{method}_{budget}"] = {
                "overall": summarize(rows),
                "categories": {
                    category: summarize(
                        [row for row in rows if row["category"] == category]
                    )
                    for category in categories
                },
            }

    args.output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nOVERALL SUMMARY")

    for name, summary in report["summaries"].items():
        print(name)
        print(json.dumps(summary["overall"], indent=2))

    print("\nREPORT:", args.output)


if __name__ == "__main__":
    main()
