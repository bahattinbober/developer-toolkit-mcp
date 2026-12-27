"""Blinded secondary judge for Stage 35 answers (wraps ``stage33_judge.judge``).

Stage 35 rows are identified by (task, condition, max_turns, model, rep); the
judge sees only the question, reference facts, reference excerpts and one
anonymous answer, in a seeded random order. Resumable. An automated judge is
not human verification.

    PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_judge.py \
        --runs benchmarks/results/stage35/agent-confirm-20261227.jsonl \
        --tasks benchmarks/grounded_tasks_stage35_eval.json --allow-final-holdout \
        --cells qwen3.5:4b/N30,qwen3.5:4b/P30,qwen3:8b/N30,qwen3:8b/P30 \
        --output benchmarks/results/stage35/judge-confirm-20261227.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import time
from pathlib import Path

from grounded_tasks import load_task_file
from stage33_judge import JUDGE_MODEL, judge
from stage33_tasks import repo_root


def cell_of(row: dict) -> str:
    return f"{row['model']}/{row['condition']}{row['max_turns']}"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument(
        "--cells", required=True, help="model/conditionTurns, comma-separated"
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default=JUDGE_MODEL)
    parser.add_argument("--allow-final-holdout", action="store_true")
    args = parser.parse_args()

    task_file = load_task_file(args.tasks)
    if task_file.data.get("split") == "final_holdout" and not args.allow_final_holdout:
        raise SystemExit("final held-out tasks need --allow-final-holdout")
    tasks = {t["id"]: t for t in task_file.tasks}
    roots = {name: repo_root(name) for name in task_file.data["repositories"]}
    wanted = set(args.cells.split(","))
    runs = [
        json.loads(line) for line in args.runs.read_text().splitlines() if line.strip()
    ]
    runs = [r for r in runs if cell_of(r) in wanted and r["task_id"] in tasks]
    runs.sort(key=lambda r: (r["task_id"], cell_of(r), r["rep"]))
    random.Random(0).shuffle(runs)

    done = set()
    if args.output.exists():
        done = {
            (j["task_id"], j["cell"], j["rep"])
            for j in map(json.loads, args.output.read_text().splitlines())
            if "error" not in j
        }
    for run in runs:
        key = (run["task_id"], cell_of(run), run["rep"])
        if key in done:
            continue
        started = time.monotonic()
        try:
            result = judge(
                tasks[run["task_id"]],
                run["answer"] or "",
                roots[run["repository"]],
                args.model,
            )
        except OSError as exc:
            result = {"error": str(exc)[:200]}
        result.update(
            task_id=key[0],
            cell=key[1],
            rep=key[2],
            judge_model=args.model,
            seconds=round(time.monotonic() - started, 2),
        )
        with args.output.open("a") as handle:
            handle.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
