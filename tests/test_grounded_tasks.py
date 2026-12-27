"""Tests for the grounded task verifier, the freeze manifest and driver metrics."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "benchmarks"))

from grounded_tasks import (
    CATEGORIES,
    _SourceCache,
    load_task_file,
    verify_task,
)
from run_grounded_evaluation import context_metrics

DEVELOPMENT = ROOT / "benchmarks" / "grounded_tasks_development.json"
VALIDATION = ROOT / "benchmarks" / "grounded_tasks_validation.json"
MANIFEST = ROOT / "benchmarks" / "grounded_tasks_manifest.json"
CELERY_DEVELOPMENT = ROOT / "benchmarks" / "grounded_tasks_celery_development.json"
CELERY_VALIDATION = ROOT / "benchmarks" / "grounded_tasks_celery_validation.json"
SUPPLEMENT = ROOT / "benchmarks" / "grounded_tasks_development_supplement.json"
MANIFEST_30310 = ROOT / "benchmarks" / "grounded_tasks_manifest_stage30310.json"

SOURCE = (
    "def guard(user):\n"  # 1
    "    if not user.admin:\n"  # 2
    "        raise PermissionError('denied')\n"  # 3
    "\n"  # 4
    "    return True\n"  # 5
    "\n"  # 6
    "def other():\n"  # 7
    "    return 0\n"  # 8
)


def make_task(**overrides):
    task = {
        "id": "t1",
        "repository": "repo",
        "category": "error_handling_security",
        "query": "how are non-admin users rejected?",
        "required_symbols": [{"file": "mod.py", "qualified_name": "guard"}],
        "evidence": [
            {
                "id": "e1",
                "file": "mod.py",
                "lines": [2, 3],
                "anchors": ["raise PermissionError"],
            }
        ],
        "required_claims": [{"id": "c1", "claim": "raises", "evidence": ["e1"]}],
        "hard_negatives": [{"file": "mod.py", "qualified_name": "other"}],
    }
    task.update(overrides)
    return task


@pytest.fixture
def cache(tmp_path):
    (tmp_path / "mod.py").write_text(SOURCE)
    return _SourceCache(tmp_path)


def test_valid_task_has_no_problems(cache):
    assert verify_task(make_task(), cache) == []


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        (
            {"required_symbols": [{"file": "mod.py", "qualified_name": "missing"}]},
            "symbol not found",
        ),
        (
            {
                "evidence": [
                    {
                        "id": "e1",
                        "file": "mod.py",
                        "lines": [2, 3],
                        "anchors": ["return True"],
                    }
                ]
            },
            "anchor not in range",
        ),
        (
            {
                "evidence": [
                    {"id": "e1", "file": "mod.py", "lines": [5, 99], "anchors": []}
                ]
            },
            "outside file",
        ),
        ({"category": "unknown"}, "unknown category"),
        (
            {"required_claims": [{"id": "c1", "claim": "x", "evidence": ["e9"]}]},
            "unknown evidence",
        ),
        (
            {"hard_negatives": [{"file": "mod.py", "qualified_name": "nope"}]},
            "hard negative not found",
        ),
        (
            {
                "evidence": [
                    {"id": "e1", "file": "mod.py", "lines": [7, 8], "anchors": []}
                ]
            },
            "has no evidence range",
        ),
    ],
)
def test_verifier_detects_label_errors(cache, overrides, message):
    problems = verify_task(make_task(**overrides), cache)

    assert any(message in problem for problem in problems), problems


@pytest.mark.parametrize(
    "path", [DEVELOPMENT, VALIDATION, CELERY_DEVELOPMENT, CELERY_VALIDATION, SUPPLEMENT]
)
def test_task_files_are_well_formed(path):
    task_file = load_task_file(path)

    assert task_file.data["split"] in path.name
    ids = [task["id"] for task in task_file.tasks]
    assert len(ids) == len(set(ids))

    for task in task_file.tasks:
        assert task["category"] in CATEGORIES
        assert task["query"].strip()
        assert task["required_symbols"] and task["evidence"] and task["required_claims"]


def test_splits_do_not_share_task_ids_or_required_symbols():
    development = load_task_file(DEVELOPMENT).tasks
    validation = load_task_file(VALIDATION).tasks

    assert not {t["id"] for t in development} & {t["id"] for t in validation}

    def symbols(tasks):
        return {
            (s["file"], s["qualified_name"])
            for t in tasks
            for s in t["required_symbols"]
        }

    assert not symbols(development) & symbols(validation)


def symbols_of(tasks):
    return {
        (s["file"], s["qualified_name"]) for t in tasks for s in t["required_symbols"]
    }


def test_new_development_files_do_not_share_ids_or_symbols_with_validation():
    celery_dev = load_task_file(CELERY_DEVELOPMENT).tasks
    celery_val = load_task_file(CELERY_VALIDATION).tasks
    supplement = load_task_file(SUPPLEMENT).tasks
    oj_val = load_task_file(VALIDATION).tasks

    assert not {t["id"] for t in celery_dev} & {t["id"] for t in celery_val}
    assert not symbols_of(celery_dev) & symbols_of(celery_val)
    assert not symbols_of(supplement) & symbols_of(oj_val)
    assert len(celery_dev) + len(celery_val) == 15
    assert {t["category"] for t in supplement} == {"natural_language_discovery"}


def test_stage30310_files_match_manifest():
    manifest = json.loads(MANIFEST_30310.read_text())

    for name, entry in manifest["files"].items():
        digest = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
        amendments = [a for a in manifest["amendments"] if a.get("file") == name]
        expected = amendments[-1]["new_sha256"] if amendments else entry["sha256"]
        assert digest == expected, f"{name} changed without a recorded amendment"

    assert manifest["files"]["benchmarks/grounded_tasks_celery_validation.json"][
        "frozen"
    ]


def test_validation_file_matches_frozen_manifest():
    manifest = json.loads(MANIFEST.read_text())
    entry = manifest["files"]["benchmarks/grounded_tasks_validation.json"]
    digest = hashlib.sha256(VALIDATION.read_bytes()).hexdigest()

    amendments = [
        a
        for a in manifest["amendments"]
        if a.get("file", "").endswith("validation.json")
    ]
    expected = amendments[-1]["new_sha256"] if amendments else entry["sha256"]

    assert entry["frozen"] is True
    assert digest == expected, "validation labels changed without a recorded amendment"


def test_context_metrics_counts_evidence_and_chunk_quality(cache):
    task = make_task()
    lines = SOURCE.splitlines()
    package = {
        "used_chars": 0,
        "total_chunks": 3,
        "total_files": 1,
        "limited": False,
        "skipped_ranges": 0,
        "extraction_errors": 0,
        "max_chars": 1000,
        "chunks": [
            {
                "file": "mod.py",
                "symbol": "guard",
                "start_line": 1,
                "end_line": 2,
                "content": "\n".join(lines[0:2]),
                "truncated": True,
            },
            {
                "file": "mod.py",
                "symbol": "guard",
                "start_line": 6,
                "end_line": 6,
                "content": "",
                "truncated": False,
            },
            {
                "file": "mod.py",
                "symbol": "other",
                "start_line": 8,
                "end_line": 8,
                "content": lines[7],
                "truncated": False,
            },
        ],
    }
    for chunk in package["chunks"]:
        chunk["character_count"] = len(chunk["content"])
    package["used_chars"] = sum(c["character_count"] for c in package["chunks"])
    symbols = {
        ("mod.py", "guard"): ("mod.py", 1, 5),
        ("mod.py", "other"): ("mod.py", 7, 8),
    }

    metrics = context_metrics(task, package, cache, symbols)

    assert metrics["empty_chunks"] == 1
    assert metrics["short_chunks"] == 2  # both non-empty chunks are < 40 chars
    assert metrics["evidence_line_coverage"] == 0.5  # line 2 of evidence 2-3
    assert metrics["target_symbol_coverage"] == 1.0
    assert metrics["target_line_coverage"]["mod.py::guard"] == 0.5  # 2 of 4 non-blank
    assert metrics["hard_negative_char_ratio"] > 0
    assert metrics["duplicate_char_ratio"] == 0.0
    assert metrics["budget_respected"]


HOLDOUT_31 = ROOT / "benchmarks" / "grounded_tasks_holdout_stage31.json"
MANIFEST_31 = ROOT / "benchmarks" / "grounded_tasks_manifest_stage31.json"


def test_stage31_holdout_matches_frozen_manifest():
    manifest = json.loads(MANIFEST_31.read_text())
    entry = manifest["files"]["benchmarks/grounded_tasks_holdout_stage31.json"]
    amendments = entry.get("amendments", [])
    expected = amendments[-1]["new_sha256"] if amendments else entry["sha256"]

    assert hashlib.sha256(HOLDOUT_31.read_bytes()).hexdigest() == expected
    assert entry["frozen"] is True


def test_stage31_holdout_is_disjoint_from_other_splits():
    holdout = load_task_file(HOLDOUT_31)
    assert holdout.data["split"] == "final_holdout"
    others = [
        load_task_file(p).tasks
        for p in (DEVELOPMENT, VALIDATION, CELERY_DEVELOPMENT, CELERY_VALIDATION, SUPPLEMENT)
    ]
    other_ids = {t["id"] for tasks in others for t in tasks}
    other_symbols = set().union(*(symbols_of(tasks) for tasks in others))

    assert not {t["id"] for t in holdout.tasks} & other_ids
    assert not symbols_of(holdout.tasks) & other_symbols
    for task in holdout.tasks:
        assert task["category"] in CATEGORIES
        assert task["difficulty"] in {"easy", "medium", "hard"}
