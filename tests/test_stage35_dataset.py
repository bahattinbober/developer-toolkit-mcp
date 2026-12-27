"""Stage 35 fresh evaluation set: frozen hash, well-formedness, pinned labels."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks"))

from stage33_tasks import REPOS, stage33_checks

DATASET = ROOT / "benchmarks" / "grounded_tasks_stage35_eval.json"
MANIFEST = ROOT / "benchmarks" / "results" / "stage35" / "execution-manifest.json"


def test_frozen_hash_matches_manifest():
    manifest = json.loads(MANIFEST.read_text())
    assert (
        hashlib.sha256(DATASET.read_bytes()).hexdigest()
        == manifest["dataset"]["sha256"]
    )


def test_composition_and_checks():
    tasks = json.loads(DATASET.read_text())["tasks"]
    assert len(tasks) == 30
    by_repo = {}
    for task in tasks:
        by_repo.setdefault(task["repository"], set()).add(task["category"])
        assert stage33_checks(task) == []
    assert set(by_repo) == {"httpx", "starlette", "click"}
    assert all(len(categories) == 10 for categories in by_repo.values())


def test_no_overlap_with_earlier_benchmarks():
    earlier = set()
    for path in (ROOT / "benchmarks").glob("grounded_tasks_*.json"):
        if path == DATASET or "manifest" in path.name:
            continue
        for task in json.loads(path.read_text()).get("tasks", []):
            earlier.add(task["query"].strip().lower())
            earlier.add(task["id"])
    for task in json.loads(DATASET.read_text())["tasks"]:
        assert task["id"] not in earlier
        assert task["query"].strip().lower() not in earlier


@pytest.mark.skipif(
    not all(
        Path(REPOS[name][0]).expanduser().is_dir()
        for name in ("httpx", "starlette", "click")
    ),
    reason="Stage 35 corpora not available",
)
def test_labels_match_pinned_corpora():
    from grounded_tasks import load_task_file, verify_task_file

    roots = {
        name: Path(REPOS[name][0]).expanduser()
        for name in ("httpx", "starlette", "click")
    }
    assert verify_task_file(load_task_file(DATASET), roots) == []
