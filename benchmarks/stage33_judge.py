"""Secondary, blinded local-model judge for Stage 33 answers.

The judge (default ``qwen3:4b``, a different model from the ``qwen3.5:4b``
generator) sees only the question, the reference claims, the reference source
excerpts and one anonymous answer; never the condition, the tools or other
answers. Answers are judged in a seeded random order. Fixed rubric, JSON
output, temperature 0. Scores are secondary evidence: an automated judge is
not human verification.

    PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage33_judge.py \
        --runs R.jsonl --tasks T.json --conditions B,F,H --output J.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import time
import urllib.request
from pathlib import Path

from grounded_tasks import load_task_file

JUDGE_MODEL = "qwen3:4b"
RUBRIC = """You grade an answer to a question about a code base.
You get the question, reference facts (verified against the source), the
reference source excerpts, and the answer. Judge only against the reference.

For each reference fact output one label:
- "supported": the answer states this fact correctly (wording may differ)
- "contradicted": the answer states something incompatible with it
- "absent": the answer does not state it
Also count "wrong_statements": statements in the answer about the code that
the reference excerpts clearly contradict (do not count statements about code
outside the excerpts). Output JSON only:
{"facts": {"<id>": "supported|contradicted|absent", ...}, "wrong_statements": <int>, "note": "<max 20 words>"}"""


def excerpt(task: dict, root: Path, limit: int = 6000) -> str:
    parts = []
    for evidence in task["evidence"]:
        lines = (root / evidence["file"]).read_text(encoding="utf-8").splitlines()
        start, end = evidence["lines"]
        body = "\n".join(f"{n}: {lines[n - 1]}" for n in range(start, end + 1))
        parts.append(f"# {evidence['file']} lines {start}-{end}\n{body}")
    return "\n\n".join(parts)[:limit]


def judge(task: dict, answer: str, root: Path, model: str) -> dict:
    facts = "\n".join(f'{claim["id"]}: {claim["claim"]}' for claim in task["required_claims"])
    prompt = (
        f"{RUBRIC}\n\nQUESTION:\n{task['query']}\n\nREFERENCE FACTS:\n{facts}\n\n"
        f"REFERENCE SOURCE:\n{excerpt(task, root)}\n\nANSWER:\n{answer[:6000] or '(empty answer)'}"
    )
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "think": False,
        "format": "json",
        "options": {"temperature": 0, "seed": 0, "num_ctx": 12288, "num_predict": 400},
    }
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        data = json.load(response)
    raw = data["message"].get("content", "")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        parsed = {}
    labels = parsed.get("facts", {}) if isinstance(parsed, dict) else {}
    ids = [claim["id"] for claim in task["required_claims"]]
    clean = {i: str(labels.get(i, "invalid")).lower() for i in ids}
    return {
        "labels": clean,
        "supported": sum(v == "supported" for v in clean.values()) / len(ids),
        "contradicted": sum(v == "contradicted" for v in clean.values()),
        "wrong_statements": parsed.get("wrong_statements") if isinstance(parsed, dict) else None,
        "parse_ok": bool(labels),
        "judge_prompt_tokens": data.get("prompt_eval_count"),
        "judge_completion_tokens": data.get("eval_count"),
        "note": str(parsed.get("note", ""))[:200] if isinstance(parsed, dict) else "",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, nargs="+", required=True)
    parser.add_argument("--tasks", type=Path, nargs="+", required=True)
    parser.add_argument("--conditions", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default=JUDGE_MODEL)
    parser.add_argument("--rep", type=int, default=0, help="only judge this repetition")
    args = parser.parse_args()
    tasks, roots = {}, {}
    for path in args.tasks:
        task_file = load_task_file(path)
        tasks.update({t["id"]: t for t in task_file.tasks})
        roots.update({k: Path(v["local_path_hint"]).expanduser() for k, v in task_file.data["repositories"].items()})
    wanted = set(args.conditions.split(","))
    runs = [
        json.loads(line)
        for path in args.runs
        for line in path.read_text().splitlines()
    ]
    runs = [r for r in runs if r["condition"] in wanted and r["rep"] == args.rep and r["task_id"] in tasks]
    random.Random(0).shuffle(runs)
    done = set()
    if args.output.exists():
        done = {(j["task_id"], j["condition"], j["rep"]) for j in map(json.loads, args.output.read_text().splitlines())}
    for run in runs:
        key = (run["task_id"], run["condition"], run["rep"])
        if key in done:
            continue
        started = time.monotonic()
        try:
            result = judge(tasks[run["task_id"]], run["answer"], roots[run["repository"]], args.model)
        except OSError as exc:
            result = {"error": str(exc)[:200]}
        result.update(task_id=key[0], condition=key[1], rep=key[2], judge_model=args.model, seconds=round(time.monotonic() - started, 2))
        with args.output.open("a") as handle:
            handle.write(json.dumps(result) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
