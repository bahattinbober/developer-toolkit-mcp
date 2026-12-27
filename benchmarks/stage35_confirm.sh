#!/usr/bin/env bash
# Stage 35 confirmatory agent runs, exactly the pre-registered cells
# (STAGE35_EVALUATION_PROTOCOL_TR.md §2). Resumable: completed rows are skipped.
set -uo pipefail
cd "$(dirname "$0")/.."
OUT=benchmarks/results/stage35/agent-confirm-20261227.jsonl
CACHE="$HOME/.cache/developer-toolkit/stage33-experiments.sqlite3"
run() {
  PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_agent.py \
    --tasks benchmarks/grounded_tasks_stage35_eval.json --allow-final-holdout \
    --output "$OUT" --cache-path "$CACHE" "$@"
  local code=$?
  echo "step $* exit=$code"
  return $code
}
run --model qwen3.5:4b --conditions N --max-turns 10,30 || exit 1
run --model qwen3.5:4b --conditions P --max-turns 30 || exit 1
run --model qwen3:8b --conditions N,P --max-turns 30 || exit 1
echo "all steps done"
