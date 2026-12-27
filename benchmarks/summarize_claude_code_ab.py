"""Summarize a Claude Code A/B JSONL file (paired by task).

Usage:
    uv run python benchmarks/summarize_claude_code_ab.py results.jsonl [more.jsonl]
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path
from typing import Any


def total_input(usage: dict[str, Any]) -> int:
    return sum(
        usage.get(key) or 0
        for key in (
            "input_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
        )
    )


def metrics(record: dict[str, Any]) -> dict[str, float]:
    calls = record.get("tool_calls") or {}
    reads = calls.get("Read", 0) + sum(
        count for name, count in calls.items() if name.endswith("extract_source")
    )
    toolkit = sum(count for name, count in calls.items() if name.startswith("mcp__"))
    return {
        "evidence_recall": record["score"]["evidence_recall"] or 0.0,
        "evidence_file_recall": record["score"]["evidence_file_recall"],
        "symbol_recall": record["score"]["required_symbol_recall"] or 0.0,
        "turns": record.get("num_turns") or 0,
        "tool_calls": record.get("tool_call_total") or 0,
        "file_reads": reads,
        "toolkit_calls": toolkit,
        "tool_errors": record.get("tool_errors") or 0,
        "tool_result_chars": record.get("tool_result_chars") or 0,
        "input_tokens_total": total_input(record.get("usage") or {}),
        "output_tokens": (record.get("usage") or {}).get("output_tokens") or 0,
        "cost_usd": record.get("total_cost_usd") or 0.0,
        "duration_s": (record.get("duration_ms") or 0) / 1000,
    }


def main() -> None:
    records = []
    for name in sys.argv[1:]:
        for line in Path(name).read_text().splitlines():
            entry = json.loads(line)
            if entry.get("type") != "header":
                records.append(entry)

    failed = [r for r in records if r["status"] != "completed"]
    pairs: dict[str, dict[str, dict]] = {}
    for record in records:
        pairs.setdefault(record["task_id"], {})[record["condition"]] = record

    complete = {
        task: runs
        for task, runs in pairs.items()
        if {"A", "B"} <= set(runs)
        and all(r["status"] == "completed" for r in runs.values())
    }

    print(f"runs={len(records)} failed={len(failed)} complete_pairs={len(complete)}")
    for record in failed:
        print("FAILED", record["task_id"], record["condition"], record["status"])

    keys = list(metrics(next(iter(records))).keys()) if records else []
    print(
        f"\n{'task':45} "
        + " ".join(
            f"{k[:10]:>10}"
            for k in ("ev A", "ev B", "tok A", "tok B", "calls A", "calls B")
        )
    )
    for task, runs in sorted(complete.items()):
        a, b = metrics(runs["A"]), metrics(runs["B"])
        print(
            f"{task:45} {a['evidence_recall']:10.2f} {b['evidence_recall']:10.2f} "
            f"{a['input_tokens_total']:10d} {b['input_tokens_total']:10d} "
            f"{a['tool_calls']:10d} {b['tool_calls']:10d}"
        )

    print(
        f"\n{'metric':22} {'mean A':>12} {'mean B':>12} {'median B/A':>11} {'B better':>9} {'B worse':>8}"
    )
    summary = {}
    for key in keys:
        a_values = [metrics(runs["A"])[key] for runs in complete.values()]
        b_values = [metrics(runs["B"])[key] for runs in complete.values()]
        ratios = [b / a for a, b in zip(a_values, b_values) if a]
        higher_is_better = key in {
            "evidence_recall",
            "evidence_file_recall",
            "symbol_recall",
        }
        better = sum(
            (b > a) if higher_is_better else (b < a) for a, b in zip(a_values, b_values)
        )
        worse = sum(
            (b < a) if higher_is_better else (b > a) for a, b in zip(a_values, b_values)
        )
        summary[key] = {
            "mean_A": statistics.fmean(a_values) if a_values else None,
            "mean_B": statistics.fmean(b_values) if b_values else None,
            "median_ratio_B_over_A": statistics.median(ratios) if ratios else None,
            "B_better": better,
            "B_worse": worse,
        }
        s = summary[key]
        ratio = (
            f"{s['median_ratio_B_over_A']:.2f}"
            if s["median_ratio_B_over_A"] is not None
            else "-"
        )
        print(
            f"{key:22} {s['mean_A']:12.3f} {s['mean_B']:12.3f} {ratio:>11} {better:9d} {worse:8d}"
        )

    print(
        "\nJSON:"
        + json.dumps(
            {
                "complete_pairs": len(complete),
                "failed_runs": len(failed),
                "summary": summary,
            }
        )
    )


if __name__ == "__main__":
    main()
