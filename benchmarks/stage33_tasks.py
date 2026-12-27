"""Stage 33 task specs: anchor-based authoring, resolution and checks.

Task authors write *specs* (JSON) where every evidence range is given by
anchor strings, never by typed line numbers. This module resolves specs to the
``grounded-retrieval-tasks/1`` format, verifies them against the pinned
repositories with :mod:`grounded_tasks`, and runs extra Stage 33 checks
(claim keyword groups, wording leakage, duplicates).

    # check one spec file (prints problems only; exit 1 on problems)
    PYTHONPATH=src:benchmarks uv run python benchmarks/stage33_tasks.py check SPEC
    # build a frozen task file from one or more specs
    PYTHONPATH=src:benchmarks uv run python benchmarks/stage33_tasks.py build \
        --split development --output OUT SPEC [SPEC ...]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from grounded_tasks import _SourceCache, git_revision, verify_task

# Pinned local corpora. OpenJarvis points at a detached local clone at the
# labelled commit: the owner's working checkout (~/AI/OpenJarvis) moved to a
# feature branch on 2026-12-27 16:13 during Stage 33, so it is no longer the
# labelled corpus. The task files keep their original local_path_hint; every
# Stage 33 tool resolves roots through repo_root() instead.
REPOS = {
    "openjarvis": (
        "~/AI/corpora/openjarvis-70643a08",
        "70643a080198bac69313ba14b8c02759a6ba1918",
    ),
    "celery": ("~/AI/celery", "3f4d8d795ad128bd7430cc5dc174a802cded425c"),
    "mcp_sdk": (
        "~/AI/corpora/mcp-python-sdk-1.30.0",
        "d4b987a43320f593821d8d49471547f49d4fbc91",
    ),
    # Stage 35 fresh corpora: wheel contents of the toolkit's locked
    # dependencies, each committed once in a local repository (no network).
    "httpx": ("~/AI/corpora/httpx-0.29.0", "37eb6c12d2c6488b832568480488088b03288cb5"),
    "starlette": ("~/AI/corpora/starlette-1.10.0", "6ef2e4ce0fcafd9dd2a7e02e289645d4cbf72586"),
    "click": ("~/AI/corpora/click-8.5.1", "f108ea88eb851e2308e33d6093917bd817697e91"),
}
DIFFICULTIES = {"easy", "medium", "hard"}
IDENTIFIER = re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*\b")


def repo_root(name: str) -> Path:
    return Path(REPOS[name][0]).expanduser()


def resolve_evidence(item: dict, lines: list[str]) -> tuple[int, int]:
    """Return 1-based (start, end) from anchor strings.

    ``start``: first line containing it (searched from the first line
    containing ``within`` if given). ``end``: first line at or after start
    containing it. Raises ValueError when an anchor is missing.
    """

    begin = 0
    if item.get("within"):
        found = [i for i, line in enumerate(lines) if item["within"] in line]
        if not found:
            raise ValueError(f"within not found: {item['within']!r}")
        begin = found[0]
    starts = [i for i in range(begin, len(lines)) if item["start"] in lines[i]]
    if not starts:
        raise ValueError(f"start not found: {item['start']!r}")
    start = starts[0]
    ends = [i for i in range(start, len(lines)) if item["end"] in lines[i]]
    if not ends:
        raise ValueError(f"end not found after start: {item['end']!r}")
    end = ends[0]
    if end - start > 200:
        raise ValueError(f"range longer than 200 lines ({end - start + 1})")
    return start + 1, end + 1


def resolve_task(spec: dict, cache: _SourceCache) -> tuple[dict, list[str]]:
    problems: list[str] = []
    task = {key: value for key, value in spec.items() if key != "evidence"}
    evidence = []
    for item in spec.get("evidence", []):
        try:
            lines = cache.lines(item["file"])
            start, end = resolve_evidence(item, lines)
        except (OSError, ValueError, KeyError) as exc:
            problems.append(f"{spec.get('id')}/{item.get('id')}: {exc}")
            continue
        evidence.append(
            {
                "id": item["id"],
                "file": item["file"],
                "lines": [start, end],
                "anchors": item.get("anchors", []),
            }
        )
    task["evidence"] = evidence
    task.setdefault("secondary_categories", [])
    task.setdefault("acceptable_alternatives", [])
    task.setdefault("hard_negatives", [])
    return task, problems


def _identifiers_in_query(query: str) -> set[str]:
    return {
        token
        for token in IDENTIFIER.findall(query)
        if "_" in token or "." in token or re.search(r"[a-z][A-Z]", token)
    }


def stage33_checks(task: dict) -> list[str]:
    """Checks beyond the grounded verifier."""

    problems: list[str] = []
    tid = task.get("id", "?")
    if task.get("difficulty") not in DIFFICULTIES:
        problems.append(f"{tid}: difficulty must be one of {sorted(DIFFICULTIES)}")
    if task.get("repository") not in REPOS:
        problems.append(f"{tid}: unknown repository")
    for claim in task.get("required_claims", []):
        groups = claim.get("keywords")
        if not groups or not all(
            isinstance(group, list) and group and all(isinstance(k, str) and k.strip() for k in group)
            for group in groups
        ):
            problems.append(f"{tid}/{claim.get('id')}: keywords must be a non-empty list of non-empty string lists")
    # Wording leakage: the query must not name required qualified symbols.
    query = task.get("query", "")
    leaked = []
    for symbol in task.get("required_symbols", []):
        name = symbol["qualified_name"]
        last = name.rsplit(".", 1)[-1]
        if name in query or (len(last) > 3 and re.search(rf"\b{re.escape(last)}\b", query)):
            leaked.append(name)
    if leaked and task.get("category") != "exact_symbol_lookup":
        problems.append(f"{tid}: query names required symbols {leaked} (only allowed for exact_symbol_lookup)")
    for symbol in task.get("required_symbols", []):
        if symbol["file"] in query:
            problems.append(f"{tid}: query reveals file path {symbol['file']}")
    return problems


def check_specs(specs: list[dict]) -> tuple[list[dict], list[str]]:
    problems: list[str] = []
    caches: dict[str, _SourceCache] = {}
    for name, (path, revision) in REPOS.items():
        root = Path(path).expanduser()
        actual = git_revision(root)
        if actual != revision:
            problems.append(f"repository {name} at {actual}, expected {revision}")
        caches[name] = _SourceCache(root)
    tasks = []
    ids = [spec.get("id") for spec in specs]
    for dup in {i for i in ids if ids.count(i) > 1}:
        problems.append(f"duplicate id {dup}")
    queries = [spec.get("query", "").strip().lower() for spec in specs]
    for dup in {q for q in queries if queries.count(q) > 1}:
        problems.append(f"duplicate query {dup[:60]!r}")
    for spec in specs:
        cache = caches.get(spec.get("repository"))
        if cache is None:
            problems.append(f"{spec.get('id')}: unknown repository {spec.get('repository')}")
            continue
        task, resolve_problems = resolve_task(spec, cache)
        problems.extend(resolve_problems)
        if not resolve_problems:
            problems.extend(verify_task(task, cache))
        problems.extend(stage33_checks(task))
        tasks.append(task)
    return tasks, problems


def load_specs(paths: list[Path]) -> list[dict]:
    specs: list[dict] = []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        specs.extend(data["tasks"] if isinstance(data, dict) else data)
    return specs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check")
    check.add_argument("specs", nargs="+", type=Path)
    build = sub.add_parser("build")
    build.add_argument("--split", required=True, choices=["development", "validation", "final_holdout"])
    build.add_argument("--output", required=True, type=Path)
    build.add_argument("--provenance", required=True)
    build.add_argument("specs", nargs="+", type=Path)
    args = parser.parse_args(argv)

    specs = load_specs(args.specs)
    tasks, problems = check_specs(specs)
    for problem in problems:
        print(problem)
    if args.command == "check":
        print(f"{len(specs)} specs, {len(problems)} problems")
        return 1 if problems else 0
    if problems:
        print("refusing to build with problems", file=sys.stderr)
        return 1
    if args.output.exists():
        print(f"refusing to overwrite {args.output}", file=sys.stderr)
        return 1
    used = sorted({task["repository"] for task in tasks})
    data = {
        "schema": "grounded-retrieval-tasks/1",
        "split": args.split,
        "created": "2026-12-27",
        "provenance": args.provenance,
        "repositories": {
            name: {"local_path_hint": REPOS[name][0], "revision": REPOS[name][1]}
            for name in used
        },
        "tasks": tasks,
    }
    args.output.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {len(tasks)} tasks to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
