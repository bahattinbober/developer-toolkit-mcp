"""Load and verify source-grounded retrieval tasks.

A task names required symbols, exact evidence line ranges with anchor strings
and claims. Verification checks every label against the pinned repository so
that line drift or a wrong label fails loudly instead of skewing results.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

from developer_toolkit.retrieval.documents import build_documents

CATEGORIES = frozenset(
    {
        "exact_symbol_lookup",
        "natural_language_discovery",
        "configuration_runtime",
        "similar_implementations",
        "large_function",
        "cross_module_trace",
        "error_handling_security",
        # Stage 33 additions
        "dependency_analysis",
        "bug_localization",
        "root_cause",
        "change_impact",
        "multi_step_reasoning",
        "multi_evidence",
        "ambiguous_terminology",
        # Stage 35 addition: the requested behaviour does not exist; the
        # evidence shows what the code does instead.
        "insufficient_evidence",
    }
)
SPLITS = frozenset({"development", "validation", "final_holdout"})


@dataclass(frozen=True)
class TaskFile:
    path: Path
    sha256: str
    data: dict

    @property
    def tasks(self) -> list[dict]:
        return self.data["tasks"]


def load_task_file(path: Path) -> TaskFile:
    raw = path.read_bytes()
    data = json.loads(raw)

    if data.get("schema") != "grounded-retrieval-tasks/1":
        raise ValueError(f"{path}: unsupported schema")

    if data.get("split") not in SPLITS:
        raise ValueError(f"{path}: invalid split")

    return TaskFile(path=path, sha256=hashlib.sha256(raw).hexdigest(), data=data)


def git_revision(repository: Path) -> str:
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", str(repository), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    ).stdout.strip()


class _SourceCache:
    def __init__(self, root: Path) -> None:
        self.root = root
        self._lines: dict[str, list[str]] = {}
        self._symbols: dict[str, dict[str, list[tuple[int, int]]]] = {}

    def lines(self, file: str) -> list[str]:
        if file not in self._lines:
            self._lines[file] = (
                (self.root / file).read_text(encoding="utf-8").splitlines()
            )
        return self._lines[file]

    def symbols(self, file: str) -> dict[str, list[tuple[int, int]]]:
        if file not in self._symbols:
            table: dict[str, list[tuple[int, int]]] = {}
            source = "\n".join(self.lines(file))
            for document in build_documents(source, file):
                table.setdefault(document.qualified_name, []).append(
                    (document.start_line, document.end_line)
                )
            self._symbols[file] = table
        return self._symbols[file]


def verify_task(task: dict, cache: _SourceCache) -> list[str]:
    """Return a list of problems; empty means the labels match the source."""

    problems: list[str] = []
    tid = task.get("id", "?")

    for key in (
        "id",
        "query",
        "category",
        "required_symbols",
        "evidence",
        "required_claims",
    ):
        if not task.get(key):
            problems.append(f"{tid}: missing {key}")

    if task.get("category") not in CATEGORIES:
        problems.append(f"{tid}: unknown category {task.get('category')}")

    for secondary in task.get("secondary_categories", []):
        if secondary not in CATEGORIES:
            problems.append(f"{tid}: unknown secondary category {secondary}")

    symbol_ranges = []

    for symbol in task.get("required_symbols", []):
        try:
            ranges = cache.symbols(symbol["file"]).get(symbol["qualified_name"])
        except OSError as exc:
            problems.append(f"{tid}: cannot read {symbol['file']}: {exc}")
            continue

        if not ranges:
            problems.append(
                f"{tid}: symbol not found {symbol['file']}::{symbol['qualified_name']}"
            )
        elif len(ranges) > 1:
            problems.append(f"{tid}: ambiguous symbol {symbol['qualified_name']}")
        else:
            symbol_ranges.append((symbol["file"], *ranges[0]))

    evidence_ids = set()

    for evidence in task.get("evidence", []):
        evidence_ids.add(evidence["id"])
        start, end = evidence["lines"]

        try:
            lines = cache.lines(evidence["file"])
        except OSError as exc:
            problems.append(f"{tid}/{evidence['id']}: cannot read file: {exc}")
            continue

        if not 1 <= start <= end <= len(lines):
            problems.append(f"{tid}/{evidence['id']}: range {start}-{end} outside file")
            continue

        window = "\n".join(lines[start - 1 : end])

        for anchor in evidence.get("anchors", []):
            if anchor not in window:
                problems.append(
                    f"{tid}/{evidence['id']}: anchor not in range: {anchor!r}"
                )

    for claim in task.get("required_claims", []):
        for reference in claim.get("evidence", []):
            if reference not in evidence_ids:
                problems.append(f"{tid}/{claim['id']}: unknown evidence {reference}")

    for file, first, last in symbol_ranges:
        if not any(
            evidence["file"] == file
            and evidence["lines"][0] <= last
            and evidence["lines"][1] >= first
            for evidence in task.get("evidence", [])
        ):
            problems.append(
                f"{tid}: required symbol at {file}:{first} has no evidence range"
            )

    for negative in task.get("hard_negatives", []):
        try:
            found = cache.symbols(negative["file"]).get(negative["qualified_name"])
        except OSError:
            found = None

        if not found:
            problems.append(
                f"{tid}: hard negative not found {negative['file']}::{negative['qualified_name']}"
            )

    for alternative in task.get("acceptable_alternatives", []):
        if "lines" in alternative:
            start, end = alternative["lines"]

            try:
                total = len(cache.lines(alternative["file"]))
            except OSError:
                total = 0

            if not 1 <= start <= end <= total:
                problems.append(
                    f"{tid}: alternative range outside {alternative['file']}"
                )

    return problems


def verify_task_file(task_file: TaskFile, repositories: dict[str, Path]) -> list[str]:
    problems: list[str] = []
    ids = [task["id"] for task in task_file.tasks]

    if len(ids) != len(set(ids)):
        problems.append("duplicate task ids")

    caches: dict[str, _SourceCache] = {}

    for name, spec in task_file.data["repositories"].items():
        root = repositories.get(name)

        if root is None:
            problems.append(f"repository {name} not available")
            continue

        revision = git_revision(root)

        if revision != spec["revision"]:
            problems.append(
                f"repository {name} at {revision}, labels pinned to {spec['revision']}"
            )

        caches[name] = _SourceCache(root)

    for task in task_file.tasks:
        cache = caches.get(task.get("repository"))

        if cache is None:
            problems.append(f"{task.get('id')}: repository unavailable")
            continue

        problems.extend(verify_task(task, cache))

    return problems
