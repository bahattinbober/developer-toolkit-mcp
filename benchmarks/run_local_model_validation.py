"""Phase 32.0: OpenJarvis + local model (qwen3.5:4b) with native vs toolkit tools.

Groups:
  A  native OpenJarvis tools only: file_read, shell_exec
  B  native + toolkit: A + search_code, extract_source, semantic_search,
     get_task_context
  C  toolkit only: search_code, extract_source, semantic_search,
     get_task_context

Safety: the agent works in a ``git archive`` copy of the pinned OpenJarvis
revision (``--copy-root``), never in the user's checkout; ``jarvis`` is run
from OpenJarvis's existing virtual environment (read-only use) with the copy
as working directory, and the toolkit MCP server's workspace is the copy.
The original checkout's tracked sources are fingerprinted before and after
every run. The isolated OpenJarvis home (skills off, private telemetry and
traces, max_turns) comes from ``benchmarks.agent.telemetry``.

Answers are scored with the same citation scorer as the Claude Code A/B
(``run_claude_code_ab.score``). Development tasks only.

    PYTHONPATH=src uv run python -m benchmarks.run_local_model_validation \
        --copy-root /path/to/ojcopy --task-ids ID [ID ...] --repetitions 1 \
        --output benchmarks/results/stage32/local-pilot-<date>.jsonl
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import re
import shutil
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from benchmarks.agent.experiment import run_experiment
from benchmarks.agent.runner import AgentRunner, RunnerConfig
from benchmarks.agent.tool_probe import probe_tools
from benchmarks.run_agent_pilot import (
    ResultLog,
    ollama_models,
    repository_snapshot,
    serialize_result,
    sources_unchanged,
)
from benchmarks.run_claude_code_ab import PROMPT, score

ROOT = Path(__file__).resolve().parents[1]
OPENJARVIS = Path.home() / "AI" / "OpenJarvis"
PINNED = "70643a080198bac69313ba14b8c02759a6ba1918"
NATIVE = ("file_read", "shell_exec")
TOOLKIT = ("search_code", "extract_source", "semantic_search", "get_task_context")
GROUPS = {
    "A": NATIVE,
    "B": NATIVE + TOOLKIT,
    "C": TOOLKIT,
    # Phase 32.1 exposure variant: native tools plus only the context tool.
    "D": (*NATIVE, "get_task_context"),
}
ORDERS = ("ABC", "BCA", "CAB")
DEFAULT_TASKS = (
    ROOT / "benchmarks" / "grounded_tasks_development.json",
    ROOT / "benchmarks" / "grounded_tasks_development_supplement.json",
)
EMBEDDING_MODEL = "nomic-embed-text:latest"


FILE_MENTION = re.compile(r"[A-Za-z0-9_./\-]+\.py")
LINE_RANGE = re.compile(
    r"\b[Ll]ines?\s+(\d+)(?:\s*[-–]\s*(\d+))?|\bL(\d+)(?:\s*[-–]\s*L?(\d+))?"
)


def lenient_score(task: dict, answer: str) -> dict:
    """Secondary scorer: also counts "lines a-b" written apart from the path.

    Each bare line range is attributed to the closest ``*.py`` mention before
    it. Reported next to the strict scorer, never instead of it.
    """
    rewritten = []
    for match in LINE_RANGE.finditer(answer):
        before = FILE_MENTION.findall(answer[: match.start()])
        if before:
            start = match.group(1) or match.group(3)
            end = match.group(2) or match.group(4) or start
            rewritten.append(f"{before[-1]}:{start}-{end}")
    return score(task, answer + "\n" + "\n".join(rewritten))


class CopyRunner(AgentRunner):
    """Runs the venv's ``jarvis`` entry point with the source copy as cwd."""

    def __init__(self, config: RunnerConfig, executable: Path) -> None:
        super().__init__(config)
        self.executable = executable

    def build_command(self, task: str, tools: tuple[str, ...]) -> list[str]:
        command = super().build_command(task, tools)
        assert command[:4] == ["uv", "run", "--no-sync", "jarvis"]
        return [str(self.executable), *command[4:]]


def prepare_home(original: Path, copy_root: Path, directory: Path) -> Path:
    """A private copy of the OpenJarvis home whose toolkit workspace is the copy."""
    home = directory / "home"
    home.mkdir(mode=0o700)
    shutil.copyfile(original / "config.toml", home / "config.toml")
    servers = json.loads((original / "developer-toolkit-mcp.json").read_text())
    replaced = 0
    for server in servers if isinstance(servers, list) else [servers]:
        args = server.get("args", [])
        for index, value in enumerate(args):
            if value.startswith("DEVTOOLKIT_WORKSPACE="):
                args[index] = f"DEVTOOLKIT_WORKSPACE={copy_root}"
                replaced += 1
    if replaced != 1:
        raise SystemExit("expected exactly one DEVTOOLKIT_WORKSPACE argument")
    (home / "developer-toolkit-mcp.json").write_text(json.dumps(servers, indent=2))
    return home


def load_tasks(paths: tuple[Path, ...], ids: list[str] | None) -> list[dict]:
    tasks = []
    for path in paths:
        data = json.loads(path.read_text())
        if data["split"] != "development":
            raise SystemExit(f"{path}: development tasks only")
        tasks.extend(data["tasks"])
    if ids:
        by_id = {t["id"]: t for t in tasks}
        missing = [i for i in ids if i not in by_id]
        if missing:
            raise SystemExit(f"unknown task ids: {missing}")
        tasks = [by_id[i] for i in ids]
    return tasks


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--copy-root", type=Path, required=True)
    parser.add_argument(
        "--openjarvis-home", type=Path, default=Path.home() / ".openjarvis"
    )
    parser.add_argument("--task-ids", nargs="+")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--groups", default="ABC")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    copy_root = args.copy_root.expanduser().resolve(strict=True)
    if copy_root == OPENJARVIS.resolve() or OPENJARVIS.resolve() in copy_root.parents:
        raise SystemExit("--copy-root must not be the OpenJarvis checkout")
    executable = OPENJARVIS / ".venv" / "bin" / "jarvis"
    tasks = load_tasks(DEFAULT_TASKS, args.task_ids)

    runner = CopyRunner(
        RunnerConfig(openjarvis_root=copy_root, timeout_seconds=args.timeout),
        executable,
    )

    def prober(_root: Path, environment):
        # Lists tools with OpenJarvis's own loaders in its checkout (read-only).
        native = tuple(t for t in environment.tools if t in NATIVE)
        return probe_tools(OPENJARVIS, environment, native_tools=native)

    log = ResultLog(args.output)
    with tempfile.TemporaryDirectory(prefix="devtoolkit-local-") as scratch:
        home = prepare_home(args.openjarvis_home.expanduser(), copy_root, Path(scratch))
        baseline = repository_snapshot(OPENJARVIS)
        log.write(
            {
                "phase": "header",
                "recorded_at": datetime.now(UTC).isoformat(),
                "runner_config": {
                    **dataclasses.asdict(runner.config),
                    "openjarvis_root": str(copy_root),
                },
                "copy_of": {"repository": str(OPENJARVIS), "revision": PINNED},
                "executable": str(executable),
                "groups": {k: list(v) for k, v in GROUPS.items() if k in args.groups},
                "orders": ORDERS,
                "prompt_template": PROMPT,
                "tasks": [t["id"] for t in tasks],
                "repetitions": args.repetitions,
                "models": ollama_models((runner.config.model, EMBEDDING_MODEL)),
                "tasks_sha256": {
                    str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in DEFAULT_TASKS
                },
            }
        )
        sequence = 0
        for repetition in range(args.repetitions):
            for index, task in enumerate(tasks):
                order = ORDERS[(index + repetition) % len(ORDERS)]
                if not set(args.groups) <= set("ABC"):
                    order = args.groups
                for group in (g for g in order if g in args.groups):
                    sequence += 1
                    tools = GROUPS[group]
                    print(
                        f"run {sequence}: {task['id']} rep {repetition} group {group}",
                        file=sys.stderr,
                        flush=True,
                    )
                    started = time.perf_counter()
                    result = run_experiment(
                        runner,
                        task=PROMPT.format(query=task["query"]),
                        tools=tools,
                        original_home=home,
                        prober=prober,
                    )
                    after = repository_snapshot(OPENJARVIS)
                    unchanged = sources_unchanged(baseline, after)
                    answer = result.agent.content if result.agent else ""
                    record: dict[str, Any] = {
                        "phase": "measured",
                        "sequence": sequence,
                        "repetition": repetition,
                        "task_id": task["id"],
                        "category": task["category"],
                        "group": group,
                        "tools": list(tools),
                        "status": result.status,
                        "wall_seconds": round(time.perf_counter() - started, 2),
                        "original_sources_unchanged": unchanged,
                        "score": score(task, answer),
                        "score_lenient": lenient_score(task, answer),
                        "result": serialize_result(result),
                    }
                    log.write(record)
                    print(
                        f"  -> {result.status} recall={record['score']['evidence_recall']}",
                        file=sys.stderr,
                        flush=True,
                    )
                    if not unchanged:
                        log.write(
                            {"phase": "aborted", "reason": "original sources changed"}
                        )
                        return 1
    log.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
