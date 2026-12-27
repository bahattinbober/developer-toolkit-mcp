"""Stage 35 agent harness: production toolkit vs a strengthened native baseline.

Reuses the Stage 33 single-loop agent (``stage33_agent.run_agent``) and adds:

- ``find_definition``: exact Python definition lookup (``def``/``class`` by
  name), a ctags-like capability realistic coding agents have, so the native
  baseline is not limited to text grep;
- history compaction (``compact_history``) for every condition: when a turn's
  prompt passes 75 % of the context window, older tool outputs are replaced by
  a placeholder (the agent may call the tool again);
- the production ``get_task_context`` path: ``SemanticService.context`` with
  the default ``rrf`` method, i.e. exactly what the MCP tool returns;
- turn budgets and models as explicit, recorded parameters.

Conditions:

- ``N``  strengthened native: list_dir, glob, grep, read_file, find_definition
- ``P``  N + production get_task_context (default method rrf)
- ``Q``  N + experimental query-expansion context (Stage 33 H, ``Prrfrw_L120_K20``)

Rows are keyed by (task, condition, rep, model, max_turns); an existing key is
skipped, so a run resumes with the same ``--output``. A row is written only
after its episode has finished.

    PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_agent.py \
        --tasks T.json --conditions N,P --max-turns 10,30 --model qwen3.5:4b \
        --output R.jsonl --cache-path C
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import stage33_agent as base
from stage33_agent import (
    CONTEXT_SCHEMA,
    INTERNAL_LLM,
    NATIVE_SCHEMAS,
    NativeTools,
    ToolError,
    _clip,
    _schema,
    read_text,
    run_agent,
    walk_files,
)

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,99}$")

FIND_DEFINITION_SCHEMA = _schema(
    "find_definition",
    "Find where a Python function, method or class with this exact name is "
    "defined. Returns path:line: definition line for each match.",
    {"name": {"type": "string"}, "path": {"type": "string"}},
    ["name"],
)


class StrongNativeTools(NativeTools):
    """Stage 33 native tools plus exact definition lookup."""

    def find_definition(self, name: str, path: str = ".") -> str:
        if not isinstance(name, str):
            raise ToolError("name must be a string")
        name = name.strip().rsplit(".", 1)[-1]
        if not IDENTIFIER.match(name):
            raise ToolError("name must be a Python identifier")
        pattern = re.compile(rf"^\s*(?:async\s+def|def|class)\s+{re.escape(name)}\b")
        relative = base._relative(self.root, path)
        results: list[str] = []
        for file in walk_files(self.root, relative):
            if file.suffix != ".py":
                continue
            try:
                text = read_text(self.root, file)
            except (OSError, ToolError):
                continue
            for number, line in enumerate(text.splitlines(), 1):
                if pattern.match(line):
                    results.append(f"{file}:{number}: {line.strip()[:200]}")
                    if len(results) >= 50:
                        break
        return _clip("\n".join(results) or "(no definition found)")


CONDITIONS: dict[str, dict[str, Any]] = {
    "N": {"context": None},
    "P": {"context": "production_rrf"},
    "Q": {"context": "Prrfrw_L120_K20"},
}

COMPACT_AT = 0.75


class ProductionContext:
    """The MCP tool's code path: SemanticService.context(method="rrf")."""

    def __init__(self, root: Path, cache_path: Path) -> None:
        from developer_toolkit.config import ToolkitConfig
        from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine
        from developer_toolkit.semantic_service import SemanticService

        config = ToolkitConfig(workspace=root)
        self.service = SemanticService(config)
        # Same engine class and settings as the server, with a scratch cache.
        self.service.engine = SemanticRetrievalEngine(config, cache_path=cache_path)
        self.service.engine.refresh()

    def __call__(self, task: str) -> str:
        return self.service.context(task=task, max_chars=12000)


REGEX_GREP_SCHEMA = {
    "type": "function",
    "function": {
        "name": "grep",
        "description": (
            "Search file contents with a regular expression (like ripgrep), e.g. "
            "'redirect|location' or 'def \\w+_timeout'. Set regex to false for a "
            "literal string. Returns path:line: text for each match, at most "
            "max_results."
        ),
        "parameters": next(
            s["function"]["parameters"]
            for s in NATIVE_SCHEMAS
            if s["function"]["name"] == "grep"
        ),
    },
}


def regex_default_grep(native: NativeTools) -> Callable[..., str]:
    """grep that treats the pattern as a regex unless regex=False (Stage 35
    sensitivity fix: the literal default made '|' alternations silently
    return no matches). An invalid regex is searched literally."""

    def grep(pattern: str, regex: bool = True, **kwargs) -> str:
        if regex:
            try:
                re.compile(pattern)
            except (re.error, TypeError):
                regex = False
        return native.grep(pattern, regex=regex, **kwargs)

    return grep


def tools_for(
    condition: str,
    root: Path,
    provider: Callable[[str], str] | None,
    regex_grep: bool = False,
) -> tuple[list[dict], dict[str, Callable[..., str]]]:
    native = StrongNativeTools(root)
    schemas = [*NATIVE_SCHEMAS, FIND_DEFINITION_SCHEMA]
    if regex_grep:
        schemas = [
            REGEX_GREP_SCHEMA if s["function"]["name"] == "grep" else s for s in schemas
        ]
    handlers: dict[str, Callable[..., str]] = {
        "list_dir": native.list_dir,
        "glob": native.glob,
        "grep": regex_default_grep(native) if regex_grep else native.grep,
        "read_file": native.read_file,
        "find_definition": native.find_definition,
    }
    if CONDITIONS[condition]["context"]:
        if provider is None:
            raise ValueError("context condition needs a provider")

        def context(task: str) -> str:
            if not isinstance(task, str) or not task.strip() or len(task) > 2000:
                raise ToolError("task must be non-empty text (at most 2000 characters)")
            return provider(task)

        schemas.append(CONTEXT_SCHEMA)
        handlers["get_task_context"] = context
    return schemas, handlers


def timeout_for(max_turns: int) -> float:
    return float(min(1200, 300 + 30 * max_turns))


def main() -> int:
    import stage33_retrieval  # noqa: F401  (registers experimental configs)
    from grounded_tasks import load_task_file
    from stage33_lab import Lab
    from stage33_tasks import repo_root

    parser = argparse.ArgumentParser()
    parser.add_argument("--tasks", type=Path, nargs="+", required=True)
    parser.add_argument("--conditions", required=True)
    parser.add_argument(
        "--max-turns", default="10", help="comma-separated turn budgets"
    )
    parser.add_argument("--reps", type=int, default=1)
    parser.add_argument("--model", default="qwen3.5:4b")
    parser.add_argument("--num-ctx", type=int, default=16384)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cache-path", type=Path, required=True)
    parser.add_argument("--ids", default="")
    parser.add_argument("--allow-final-holdout", action="store_true")
    parser.add_argument(
        "--regex-grep",
        action="store_true",
        help="grep treats patterns as regex by default (sensitivity run)",
    )
    parser.add_argument(
        "--think",
        action="store_true",
        help="enable the model's thinking mode (exploratory; default off)",
    )
    args = parser.parse_args()

    conditions = args.conditions.split(",")
    unknown = [c for c in conditions if c not in CONDITIONS]
    if unknown:
        raise SystemExit(f"unknown conditions {unknown}")
    budgets = [int(b) for b in args.max_turns.split(",")]
    tasks: list[tuple[dict, dict]] = []
    for path in args.tasks:
        task_file = load_task_file(path)
        if task_file.data["split"] == "final_holdout" and not args.allow_final_holdout:
            raise SystemExit("final held-out tasks need --allow-final-holdout")
        for task in task_file.tasks:
            tasks.append((task, {"path": str(path), "sha256": task_file.sha256}))
    if args.ids:
        wanted = set(args.ids.split(","))
        tasks = [t for t in tasks if t[0]["id"] in wanted]

    done = set()
    if args.output.exists():
        for line in args.output.read_text().splitlines():
            row = json.loads(line)
            done.add(
                (
                    row["task_id"],
                    row["condition"],
                    row["rep"],
                    row["model"],
                    row["max_turns"],
                )
            )

    providers: dict[tuple[str, str], Callable[[str], str]] = {}
    labs: dict[str, Any] = {}

    def provider(condition: str, repository: str) -> Callable[[str], str] | None:
        kind = CONDITIONS[condition]["context"]
        if kind is None:
            return None
        if (kind, repository) not in providers:
            if kind == "production_rrf":
                providers[(kind, repository)] = ProductionContext(
                    repo_root(repository), args.cache_path
                )
            else:
                if repository not in labs:
                    labs[repository] = Lab(
                        repo_root(repository),
                        args.cache_path,
                        representations=("symbol",),
                    )
                lab = labs[repository]

                def lab_context(task: str, lab=lab, kind=kind) -> str:
                    built = lab.build(kind, task, budget=12000)
                    internal = built["meta"].get("internal_llm")
                    if internal:
                        INTERNAL_LLM.append(internal)
                    return built["compact"]

                providers[(kind, repository)] = lab_context
        return providers[(kind, repository)]

    cells = [(c, b) for b in budgets for c in conditions]
    for index, (task, source) in enumerate(tasks):
        repository = task["repository"]
        root = repo_root(repository)
        for rep in range(args.reps):
            shift = (index + rep) % len(cells)
            for condition, max_turns in cells[shift:] + cells[:shift]:
                key = (task["id"], condition, rep, args.model, max_turns)
                if key in done:
                    continue
                schemas, handlers = tools_for(
                    condition,
                    root,
                    provider(condition, repository),
                    regex_grep=args.regex_grep,
                )
                record = run_agent(
                    task["query"],
                    schemas,
                    handlers,
                    args.model,
                    max_turns=max_turns,
                    num_ctx=args.num_ctx,
                    timeout=timeout_for(max_turns),
                    compact_history=COMPACT_AT,
                    think=args.think,
                )
                row = {
                    "task_id": task["id"],
                    "repository": repository,
                    "category": task["category"],
                    "condition": condition,
                    "rep": rep,
                    "model": args.model,
                    "think": args.think,
                    "regex_grep": args.regex_grep,
                    "max_turns": max_turns,
                    "compact_history": COMPACT_AT,
                    "tools": [s["function"]["name"] for s in schemas],
                    "context_config": CONDITIONS[condition]["context"],
                    "dataset": source["path"],
                    "dataset_sha256": source["sha256"],
                    "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    **record,
                }
                with args.output.open("a") as handle:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                print(
                    f"{task['id']} {condition} T{max_turns} r{rep} {record['status']} "
                    f"turns={record['turns']} tokens={record['all_processed_tokens']} "
                    f"elided={record['elided_tool_outputs']} {record['seconds']}s",
                    flush=True,
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
