"""Integrity, separation and leakage checks for the Stage 33 task sets."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks"))

from grounded_tasks import CATEGORIES, load_task_file
from stage33_tasks import REPOS, check_specs, stage33_checks

BENCH = ROOT / "benchmarks"
HOLDOUT = BENCH / "grounded_tasks_stage33_holdout.json"
DEVELOPMENT = BENCH / "grounded_tasks_stage33_development.json"
VALIDATION = BENCH / "grounded_tasks_stage33_validation.json"
MANIFEST = BENCH / "grounded_tasks_manifest_stage33.json"
STAGE33 = (DEVELOPMENT, VALIDATION, HOLDOUT)


def tasks(path: Path) -> list[dict]:
    return load_task_file(path).tasks


def test_holdout_is_frozen() -> None:
    manifest = json.loads(MANIFEST.read_text())
    frozen = manifest["frozen"]["final_holdout"]
    assert hashlib.sha256(HOLDOUT.read_bytes()).hexdigest() == frozen["sha256"]
    assert len(tasks(HOLDOUT)) == frozen["tasks"] == 30
    for path, digest in frozen["specs"].items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest


def test_dev_and_validation_are_frozen() -> None:
    manifest = json.loads(MANIFEST.read_text())
    for split, path in (("development", DEVELOPMENT), ("validation", VALIDATION)):
        entry = manifest["frozen"][split]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"]
        assert load_task_file(path).data["split"] == split


@pytest.mark.parametrize("path", STAGE33, ids=lambda p: p.stem)
def test_task_files_are_well_formed(path: Path) -> None:
    task_file = load_task_file(path)
    ids = [task["id"] for task in task_file.tasks]
    assert len(ids) == len(set(ids))
    for task in task_file.tasks:
        assert task["category"] in CATEGORIES
        assert task["repository"] in REPOS
        assert stage33_checks(task) == []
        for claim in task["required_claims"]:
            assert claim["keywords"] and all(group for group in claim["keywords"])


def test_splits_are_separate() -> None:
    seen_ids: dict[str, str] = {}
    seen_symbols: dict[tuple, str] = {}
    seen_queries: dict[str, str] = {}
    for path in STAGE33:
        for task in tasks(path):
            assert task["id"] not in seen_ids, task["id"]
            seen_ids[task["id"]] = path.name
            query = " ".join(task["query"].lower().split())
            assert query not in seen_queries, task["id"]
            seen_queries[query] = path.name
            for symbol in task["required_symbols"]:
                key = (task["repository"], symbol["file"], symbol["qualified_name"])
                assert key not in seen_symbols, (task["id"], key, seen_symbols.get(key))
                seen_symbols[key] = path.name


def test_holdout_does_not_reuse_earlier_benchmark_symbols() -> None:
    earlier: set[tuple] = set()
    for path in BENCH.glob("grounded_tasks_*.json"):
        if "manifest" in path.name or "stage33" in path.name:
            continue
        data = json.loads(path.read_text())
        default_repo = "celery" if "celery" in path.name else "openjarvis"
        for task in data["tasks"]:
            repo = task.get("repository", default_repo)
            for symbol in task["required_symbols"]:
                earlier.add((repo, symbol["file"], symbol["qualified_name"]))
    for task in tasks(HOLDOUT):
        for symbol in task["required_symbols"]:
            assert (task["repository"], symbol["file"], symbol["qualified_name"]) not in earlier


def test_no_benchmark_leakage_into_implementation() -> None:
    """The toolkit source must not mention task ids, query text or the
    corpus-specific qualified names that tasks require."""

    source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in (ROOT / "src").rglob("*.py")
    )
    for path in STAGE33:
        for task in tasks(path):
            assert task["id"] not in source
            words = task["query"].split()
            for start in range(max(1, len(words) - 7)):
                assert " ".join(words[start : start + 8]) not in source
            for symbol in task["required_symbols"]:
                name = symbol["qualified_name"]
                if "." in name:
                    assert not re.search(rf"\b{re.escape(name)}\b", source), name


def _repositories_available() -> bool:
    return all(Path(path).expanduser().is_dir() for path, _ in REPOS.values())


@pytest.mark.skipif(not _repositories_available(), reason="pinned corpora not available")
@pytest.mark.parametrize("path", STAGE33, ids=lambda p: p.stem)
def test_labels_match_pinned_sources(path: Path) -> None:
    from grounded_tasks import verify_task_file

    roots = {name: Path(p).expanduser() for name, (p, _) in REPOS.items()}
    assert verify_task_file(load_task_file(path), roots) == []


def test_resolver_rejects_missing_anchor(tmp_path: Path) -> None:
    spec = {
        "id": "x",
        "repository": "celery",
        "category": "exact_symbol_lookup",
        "difficulty": "easy",
        "query": "q",
        "required_symbols": [],
        "evidence": [
            {"id": "e1", "file": "celery/__init__.py", "start": "no such text 123", "end": "x"}
        ],
        "required_claims": [],
    }
    if not _repositories_available():
        pytest.skip("pinned corpora not available")
    _, problems = check_specs([spec])
    assert any("start not found" in problem for problem in problems)
