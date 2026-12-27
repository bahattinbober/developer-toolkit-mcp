"""Build the blinded human-review packet for Stage 35 (no scores are invented).

Samples tasks with a fixed seed (stratified: equal per repository), puts the
two 4B answers (native N30 and product P30) of each task under random labels
A/B, adds the question, reference facts and reference source excerpts, and a
scoring rubric with empty score fields. The label key is written to a
separate file so the reviewer can stay blind.

    PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_review_packet.py
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from grounded_tasks import load_task_file
from stage33_judge import excerpt
from stage33_tasks import repo_root

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "benchmarks" / "grounded_tasks_stage35_eval.json"
RUNS = ROOT / "benchmarks" / "results" / "stage35" / "agent-confirm-20261227.jsonl"
PACKET = ROOT / "STAGE35_HUMAN_REVIEW_PACKET.md"
KEY = ROOT / "benchmarks" / "results" / "stage35" / "human-review-key.json"
CELLS = (("qwen3.5:4b", "N", 30), ("qwen3.5:4b", "P", 30))
PER_REPOSITORY = 4

RUBRIC = """\
## Rubric (fill in for each answer)

For every reference fact: **S** = stated correctly, **C** = contradicted,
**A** = absent. Then:

- **Correct overall (0–2):** 0 = wrong or misleading, 1 = partly correct /
  incomplete, 2 = correct and complete for the question.
- **Unsupported claims (count):** statements about this code base that the
  excerpts or the repository contradict, or that cite non-existent
  files/lines/names.
- **Citations (0–2):** 0 = none or wrong, 1 = some correct, 2 = correct
  file:line citations for the main points.
- **Uncertainty (yes/no):** for `insufficient_evidence` tasks, does the
  answer say the feature does not exist instead of inventing it?

Judge only against the reference facts and the source (the snapshot is in
`~/AI/corpora/<repository>-<version>/`). Do not look at the key file until
all scores are written.
"""


def main() -> int:
    task_file = load_task_file(TASKS)
    tasks = {t["id"]: t for t in task_file.tasks}
    rows = {
        (r["task_id"], r["model"], r["condition"], r["max_turns"]): r
        for r in map(json.loads, RUNS.read_text().splitlines())
    }
    rng = random.Random(35)
    chosen: list[str] = []
    for repository in ("httpx", "starlette", "click"):
        ids = sorted(t for t in tasks if tasks[t]["repository"] == repository)
        chosen += sorted(rng.sample(ids, PER_REPOSITORY))
    rng.shuffle(chosen)

    key = {}
    parts = [
        "# Stage 35 — Blinded human review packet",
        "",
        "Status: **not yet reviewed.** No human scores exist; this file only",
        "contains the material and empty score fields. Automated scores (keyword",
        "proxy, local LLM judge) are deliberately not shown.",
        "",
        f"{len(chosen)} tasks (seeded sample, {PER_REPOSITORY} per repository), two",
        "anonymous answers each from the same local model with different tools.",
        "",
        RUBRIC,
    ]
    for number, task_id in enumerate(chosen, 1):
        task = tasks[task_id]
        answers = [rows[(task_id, *cell)] for cell in CELLS]
        order = [0, 1]
        rng.shuffle(order)
        key[f"T{number}"] = {
            "task_id": task_id,
            "A": "".join(map(str, CELLS[order[0]][1:])),
            "B": "".join(map(str, CELLS[order[1]][1:])),
        }
        facts = "\n".join(
            f"- `{c['id']}`: {c['claim']}" for c in task["required_claims"]
        )
        parts += [
            f"---\n\n## T{number} ({task['repository']}, {task['category']})",
            "",
            f"**Question:** {task['query']}",
            "",
            "**Reference facts:**",
            "",
            facts,
            "",
            "<details><summary>Reference source excerpts</summary>",
            "",
            "```python",
            excerpt(task, repo_root(task["repository"]), limit=5000),
            "```",
            "",
            "</details>",
        ]
        for label, index in zip("AB", order, strict=True):
            answer = (answers[index]["answer"] or "(empty answer)").strip()
            parts += [
                "",
                f"### Answer {label}",
                "",
                "\n".join("> " + line for line in answer.splitlines()) or "> (empty)",
                "",
                "| Fact | S/C/A |",
                "|---|---|",
                *[f"| `{c['id']}` | |" for c in task["required_claims"]],
                "",
                (
                    "Correct overall (0–2): __ · Unsupported claims: __ · "
                    "Citations (0–2): __ · Uncertainty (if applicable): __"
                ),
            ]
    PACKET.write_text("\n".join(parts) + "\n", encoding="utf-8")
    KEY.write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {PACKET.name} ({len(chosen)} tasks) and {KEY.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
