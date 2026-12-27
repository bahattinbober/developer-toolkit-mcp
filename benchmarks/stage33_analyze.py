"""Score and summarize Stage 33 agent runs.

Repetitions of a (task, condition) are averaged first; distinct tasks are the
statistical units. Paired comparisons report win/loss/tie, a two-sided sign
test, the mean paired difference with a 95% bootstrap CI (10 000 resamples,
seed 0) and Cohen's d_z.

    PYTHONPATH=src:benchmarks uv run python benchmarks/stage33_analyze.py \
        --runs R.jsonl [R2.jsonl] --tasks T.json --reference B --output S.json
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
from collections import defaultdict
from pathlib import Path

from grounded_tasks import load_task_file
from stage33_scoring import score_answer

METRICS = (
    "claim_coverage",
    "all_claims",
    "evidence_recall_strict",
    "evidence_recall_lenient",
    "symbol_recall",
    "fabricated",
    "abstains",
    "failed",
    "context_overflow",
    "prompt_tokens",
    "completion_tokens",
    "all_processed_tokens",
    "tool_calls",
    "turns",
    "seconds",
    "tool_output_chars",
)


def sign_test(wins: int, losses: int) -> float | None:
    n = wins + losses
    if n == 0:
        return None
    k = min(wins, losses)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * p)


def bootstrap(diffs: list[float], seed: int = 0, n: int = 10000) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(statistics.mean(rng.choices(diffs, k=len(diffs))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def score_runs(paths: list[Path], task_paths: list[Path]) -> list[dict]:
    tasks: dict[str, dict] = {}
    roots: dict[str, Path] = {}
    for path in task_paths:
        task_file = load_task_file(path)
        for task in task_file.tasks:
            tasks[task["id"]] = task
        for name, spec in task_file.data["repositories"].items():
            roots[name] = Path(spec["local_path_hint"]).expanduser()
    rows = []
    for path in paths:
        for line in path.read_text().splitlines():
            run = json.loads(line)
            if run["task_id"] not in tasks:
                continue
            task = tasks[run["task_id"]]
            score = score_answer(task, run["answer"], roots[run["repository"]])
            rows.append(
                {
                    "task_id": run["task_id"],
                    "repository": run["repository"],
                    "category": run["category"],
                    "difficulty": task.get("difficulty"),
                    "condition": run["condition"],
                    "rep": run["rep"],
                    "status": run["status"],
                    "claim_coverage": score["claim_coverage"] or 0.0,
                    "all_claims": float(score["all_claims"]),
                    "evidence_recall_strict": score["evidence_recall_strict"] or 0.0,
                    "evidence_recall_lenient": score["evidence_recall_lenient"] or 0.0,
                    "symbol_recall": score["symbol_recall"] or 0.0,
                    "fabricated": float(score["any_fabrication"]),
                    "fabricated_paths": score["fabricated_paths"],
                    "fabricated_identifiers": score["fabricated_identifiers"],
                    "invalid_citations": score["invalid_citations"],
                    "abstains": float(score["abstains"]),
                    "failed": float(run["status"] not in ("completed",)),
                    "context_overflow": float(run.get("context_overflow", False) or run["status"] == "context_overflow"),
                    "prompt_tokens": run["prompt_tokens"],
                    "completion_tokens": run["completion_tokens"],
                    "all_processed_tokens": run.get("all_processed_tokens", run["total_tokens"]),
                    "internal_tokens": run.get("internal_prompt_tokens", 0) + run.get("internal_completion_tokens", 0),
                    "tool_calls": len(run["tool_calls"]),
                    "tool_names": [c["name"] for c in run["tool_calls"]],
                    "turns": run["turns"],
                    "forced_final": run["forced_final"],
                    "seconds": run["seconds"],
                    "tool_output_chars": run["tool_output_chars"],
                    "first_prompt_tokens": run.get("first_prompt_tokens"),
                }
            )
    return rows


def per_task(rows: list[dict]) -> dict[str, dict[str, dict]]:
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[(row["condition"], row["task_id"])].append(row)
    out: dict[str, dict[str, dict]] = defaultdict(dict)
    for (condition, task_id), group in grouped.items():
        entry = {m: statistics.mean(float(r[m]) for r in group) for m in METRICS}
        entry.update(repository=group[0]["repository"], category=group[0]["category"], reps=len(group))
        out[condition][task_id] = entry
    return out


def summarize(rows: list[dict], reference: str) -> dict:
    tasks = per_task(rows)
    conditions = sorted(tasks)
    summary: dict = {"conditions": {}, "paired_vs_" + reference: {}, "by_repository": {}, "by_category": {}}
    for condition in conditions:
        values = tasks[condition]
        entry = {"tasks": len(values), "runs": sum(v["reps"] for v in values.values())}
        for metric in METRICS:
            series = [v[metric] for v in values.values()]
            entry[metric] = {
                "mean": round(statistics.mean(series), 4),
                "median": round(statistics.median(series), 4),
                "p90": round(percentile(series, 0.9), 4),
            }
        names = defaultdict(int)
        for row in rows:
            if row["condition"] == condition:
                for name in row["tool_names"]:
                    names[name] += 1
        entry["tool_usage"] = dict(sorted(names.items()))
        summary["conditions"][condition] = entry
    if reference in tasks:
        for condition in conditions:
            if condition == reference:
                continue
            shared = sorted(set(tasks[condition]) & set(tasks[reference]))
            comparison = {"tasks": len(shared)}
            for metric in ("claim_coverage", "evidence_recall_lenient", "all_processed_tokens", "fabricated", "seconds"):
                diffs = [tasks[condition][t][metric] - tasks[reference][t][metric] for t in shared]
                if not diffs:
                    continue
                wins = sum(d > 1e-9 for d in diffs)
                losses = sum(d < -1e-9 for d in diffs)
                sd = statistics.stdev(diffs) if len(diffs) > 1 else 0.0
                low, high = bootstrap(diffs)
                comparison[metric] = {
                    "mean_diff": round(statistics.mean(diffs), 4),
                    "ci95": [round(low, 4), round(high, 4)],
                    "wins": wins,
                    "losses": losses,
                    "ties": len(diffs) - wins - losses,
                    "sign_p": sign_test(wins, losses),
                    "d_z": round(statistics.mean(diffs) / sd, 3) if sd else None,
                }
            ref_tokens = [tasks[reference][t]["all_processed_tokens"] for t in shared]
            cond_tokens = [tasks[condition][t]["all_processed_tokens"] for t in shared]
            if shared:
                comparison["median_tokens_ratio"] = round(statistics.median(cond_tokens) / statistics.median(ref_tokens), 4)
                ratios = [c / r for c, r in zip(cond_tokens, ref_tokens, strict=True) if r]
                comparison["median_per_task_token_ratio"] = round(statistics.median(ratios), 4)
            summary["paired_vs_" + reference][condition] = comparison
    for key, field in (("by_repository", "repository"), ("by_category", "category")):
        groups: dict = defaultdict(lambda: defaultdict(list))
        for condition in conditions:
            for value in tasks[condition].values():
                groups[value[field]][condition].append(value)
        summary[key] = {
            group: {
                condition: {
                    "n": len(items),
                    "claim_coverage": round(statistics.mean(i["claim_coverage"] for i in items), 3),
                    "evidence_recall_lenient": round(statistics.mean(i["evidence_recall_lenient"] for i in items), 3),
                    "median_tokens": statistics.median(i["all_processed_tokens"] for i in items),
                }
                for condition, items in by_condition.items()
            }
            for group, by_condition in sorted(groups.items())
        }
    summary["per_task"] = {
        condition: {
            t: {k: (round(v, 3) if isinstance(v, float) else v) for k, v in values.items()}
            for t, values in sorted(tasks[condition].items())
        }
        for condition in conditions
    }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, nargs="+", required=True)
    parser.add_argument("--tasks", type=Path, nargs="+", required=True)
    parser.add_argument("--reference", default="B")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = score_runs(args.runs, args.tasks)
    summary = summarize(rows, args.reference)
    args.output.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1, ensure_ascii=False) + "\n")
    print(f"{'cond':5s} {'tasks':>5s} {'claims':>7s} {'allcl':>6s} {'evLen':>6s} {'evStr':>6s} {'fab':>5s} {'fail':>5s} {'ovf':>5s} {'tok_med':>8s} {'calls':>5s} {'sec':>6s}")
    for condition, entry in summary["conditions"].items():
        print(
            f"{condition:5s} {entry['tasks']:5d} {entry['claim_coverage']['mean']:7.3f} {entry['all_claims']['mean']:6.3f} "
            f"{entry['evidence_recall_lenient']['mean']:6.3f} {entry['evidence_recall_strict']['mean']:6.3f} "
            f"{entry['fabricated']['mean']:5.2f} {entry['failed']['mean']:5.2f} {entry['context_overflow']['mean']:5.2f} "
            f"{entry['all_processed_tokens']['median']:8.0f} {entry['tool_calls']['mean']:5.1f} {entry['seconds']['median']:6.1f}"
        )
    for condition, comparison in summary["paired_vs_" + args.reference].items():
        c = comparison.get("claim_coverage", {})
        print(
            f"{condition} vs {args.reference}: claims diff {c.get('mean_diff')} CI {c.get('ci95')} "
            f"W/L/T {c.get('wins')}/{c.get('losses')}/{c.get('ties')} p={c.get('sign_p')} | "
            f"tokens median ratio {comparison.get('median_tokens_ratio')} per-task {comparison.get('median_per_task_token_ratio')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
