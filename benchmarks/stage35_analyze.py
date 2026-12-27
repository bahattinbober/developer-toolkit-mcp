"""Score Stage 35 agent runs with the Stage 33 scorer and paired statistics.

Rows are relabelled as ``<condition><max_turns>`` (e.g. ``N10``, ``P30``) and
filtered to one model, then scored and summarized by ``stage33_analyze``.

    PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_analyze.py \
        --runs R.jsonl --tasks T.json --model qwen3.5:4b --reference N30 --output S.json
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from stage33_analyze import score_runs, summarize


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, nargs="+", required=True)
    parser.add_argument("--tasks", type=Path, nargs="+", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        relabelled = Path(tmp) / "runs.jsonl"
        with relabelled.open("w") as handle:
            for path in args.runs:
                for line in path.read_text().splitlines():
                    row = json.loads(line)
                    if row["model"] != args.model:
                        continue
                    row["condition"] = f"{row['condition']}{row['max_turns']}"
                    handle.write(json.dumps(row) + "\n")
        rows = score_runs([relabelled], args.tasks)
    for row in rows:
        row["model"] = args.model
    summary = summarize(rows, args.reference)
    args.output.write_text(
        json.dumps(
            {"model": args.model, "summary": summary, "rows": rows},
            indent=1,
            ensure_ascii=False,
        )
        + "\n"
    )
    print(f"model {args.model}")
    print(
        f"{'cond':5s} {'n':>3s} {'claims':>7s} {'allcl':>6s} {'evLen':>6s} {'fab':>5s} {'abst':>5s} {'fail':>5s} {'tok_med':>8s} {'tok_p90':>8s} {'calls':>5s} {'sec_med':>7s}"
    )
    for condition, entry in summary["conditions"].items():
        print(
            f"{condition:5s} {entry['tasks']:3d} {entry['claim_coverage']['mean']:7.3f} {entry['all_claims']['mean']:6.3f} "
            f"{entry['evidence_recall_lenient']['mean']:6.3f} {entry['fabricated']['mean']:5.2f} {entry['abstains']['mean']:5.2f} "
            f"{entry['failed']['mean']:5.2f} {entry['all_processed_tokens']['median']:8.0f} {entry['all_processed_tokens']['p90']:8.0f} "
            f"{entry['tool_calls']['mean']:5.1f} {entry['seconds']['median']:7.1f}"
        )
    for condition, comparison in summary["paired_vs_" + args.reference].items():
        c = comparison.get("claim_coverage", {})
        print(
            f"{condition} - {args.reference}: claims {c.get('mean_diff')} CI {c.get('ci95')} "
            f"W/L/T {c.get('wins')}/{c.get('losses')}/{c.get('ties')} p={c.get('sign_p')} | "
            f"median token ratio {comparison.get('median_tokens_ratio')}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
