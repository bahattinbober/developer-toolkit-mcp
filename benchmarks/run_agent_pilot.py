"""Nine-run agent pilot: three tasks across three cumulative tool groups.

Default mode only verifies tool isolation for every group (no inference).
``--execute`` runs the pilot: an index warm-up, one model warm-up run and
nine measured runs in a balanced rotating group order. Every attempt is
appended to a JSONL file as soon as it finishes. Answers are kept for
manual, source-grounded scoring with benchmarks/agent_pilot_tasks.json.

Repositories are only read. Nothing is reset, stashed or overwritten.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from benchmarks.agent.experiment import ExperimentResult, run_experiment
from benchmarks.agent.runner import AgentRunner, RunnerConfig
from benchmarks.agent.telemetry import isolated_environment
from benchmarks.agent.tool_probe import LIMITATION, ToolProbeError, probe_tools
from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine
from developer_toolkit.tools.source_scope import (
    is_excluded_directory,
    is_source_file_name,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TASKS = PROJECT_ROOT / "benchmarks" / "agent_pilot_tasks.json"
OLLAMA_URL = "http://127.0.0.1:11434"
EMBEDDING_MODEL = "nomic-embed-text:latest"

GROUPS: dict[str, tuple[str, ...]] = {
    "A": ("search_code", "extract_source"),
    "B": ("search_code", "extract_source", "semantic_search"),
    "C": ("search_code", "extract_source", "semantic_search", "get_task_context"),
}

ORDERS = ("ABC", "BCA", "CAB")

WARMUP_PROMPT = "Reply with the single word READY. Do not call any tools."


def schedule(task_ids: list[str]) -> list[tuple[str, str]]:
    """Balanced rotation: task i uses ORDERS[i % 3]."""
    return [
        (task_id, group)
        for index, task_id in enumerate(task_ids)
        for group in ORDERS[index % len(ORDERS)]
    ]


def git_state(root: Path) -> dict[str, Any]:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        ).stdout

    return {
        "root": str(root),
        "head": git("rev-parse", "HEAD").strip(),
        "status_porcelain": git(
            "--no-optional-locks", "status", "--porcelain"
        ).splitlines(),
    }


def source_fingerprint(root: Path, scopes: tuple[str, ...] = (".",)) -> dict:
    """Hash every eligible Python source file below the given scopes."""
    digest = hashlib.sha256()
    files = 0

    for scope in scopes:
        for directory, dirs, names in os.walk(root / scope, followlinks=False):
            current = Path(directory)
            dirs[:] = sorted(
                name
                for name in dirs
                if not is_excluded_directory(name) and not (current / name).is_symlink()
            )

            for name in sorted(names):
                path = current / name

                if not is_source_file_name(name) or path.is_symlink():
                    continue

                digest.update(path.relative_to(root).as_posix().encode())
                digest.update(b"\0")
                digest.update(hashlib.sha256(path.read_bytes()).digest())
                files += 1

    return {"files": files, "sha256": digest.hexdigest()}


def repository_snapshot(openjarvis_root: Path) -> dict[str, Any]:
    return {
        "openjarvis": {
            **git_state(openjarvis_root),
            "python_sources": source_fingerprint(openjarvis_root),
        },
        "toolkit": {
            **git_state(PROJECT_ROOT),
            "python_sources": source_fingerprint(
                PROJECT_ROOT, ("src", "benchmarks", "scripts")
            ),
        },
    }


def sources_unchanged(before: dict, after: dict) -> bool:
    return all(
        before[repo]["head"] == after[repo]["head"]
        and before[repo]["python_sources"] == after[repo]["python_sources"]
        for repo in ("openjarvis", "toolkit")
    )


def ollama_models(names: tuple[str, ...]) -> dict[str, Any]:
    """Read local model identities from Ollama's tag list."""
    try:
        with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=10) as reply:
            models = json.load(reply).get("models", [])
    except (OSError, ValueError) as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}

    found = {model.get("name"): model for model in models}

    return {
        name: (
            {
                "digest": found[name].get("digest"),
                "size": found[name].get("size"),
                "modified_at": found[name].get("modified_at"),
                "details": found[name].get("details"),
            }
            if name in found
            else None
        )
        for name in names
    }


def serialize_result(result: ExperimentResult) -> dict[str, Any]:
    data = dataclasses.asdict(result)

    if result.probe is not None:
        data["probe"] = result.probe.to_dict()

    if result.agent is not None:
        data["agent"]["metrics"] = {
            "tool_calls": result.agent.tool_call_count,
            "successful_tool_calls": result.agent.successful_tool_calls,
            "tool_output_chars": result.agent.tool_output_chars,
            "answer_chars": len(result.agent.content),
        }

    data["semantic_index"] = [
        {
            "tool": event.get("tool"),
            "elapsed_seconds": event.get("elapsed_seconds"),
            **event["index"],
        }
        for event in result.tool_events
        if isinstance(event.get("index"), dict)
    ]

    return data


class ResultLog:
    """Append-only JSONL output that refuses to overwrite existing files."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        self.handle = os.fdopen(fd, "w", encoding="utf-8")
        self.path = path

    def write(self, record: dict[str, Any]) -> None:
        record = {"recorded_at": datetime.now(UTC).isoformat(), **record}
        self.handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        self.handle.flush()
        os.fsync(self.handle.fileno())

    def close(self) -> None:
        self.handle.close()


def verify_groups(
    runner: AgentRunner,
    openjarvis_home: Path,
    log: ResultLog,
) -> bool:
    ok = True

    for group, tools in GROUPS.items():
        record: dict[str, Any] = {"phase": "isolation_probe", "group": group}

        try:
            with isolated_environment(
                openjarvis_home, tools, max_turns=runner.config.max_turns
            ) as environment:
                started = time.perf_counter()
                result = probe_tools(runner.root, environment)
                record.update(
                    status="ok",
                    probe_seconds=round(time.perf_counter() - started, 3),
                    probe=result.to_dict(),
                )
        except ToolProbeError as exc:
            ok = False
            record.update(status="probe_failed", error=str(exc))

        log.write(record)
        print(f"group {group}: {record['status']}", file=sys.stderr)

    return ok


def warm_index(openjarvis_root: Path) -> dict[str, Any]:
    """Build the semantic index in-process to warm the embedding cache.

    Measured runs start new MCP server processes, so each still builds its
    in-memory index; the tool event log records that cold build per run.
    """
    engine = SemanticRetrievalEngine(ToolkitConfig(workspace=openjarvis_root))
    started = time.perf_counter()
    statistics = engine.refresh()

    return {
        "wall_seconds": round(time.perf_counter() - started, 3),
        "statistics": dataclasses.asdict(statistics),
        "model_digest": engine.status()["model_digest"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--openjarvis-root", type=Path, default=Path.home() / "AI" / "OpenJarvis"
    )
    parser.add_argument(
        "--openjarvis-home", type=Path, default=Path.home() / ".openjarvis"
    )
    parser.add_argument("--tasks", type=Path, default=DEFAULT_TASKS)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Run the nine-run pilot. Without it only tool isolation is verified.",
    )
    args = parser.parse_args()

    runner = AgentRunner(RunnerConfig(openjarvis_root=args.openjarvis_root))
    tasks = json.loads(args.tasks.read_text(encoding="utf-8"))
    prompts = {task["id"]: task["prompt"] for task in tasks["tasks"]}
    plan = schedule(list(prompts))

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    mode = "pilot" if args.execute else "isolation"
    output = args.output or (
        PROJECT_ROOT / "benchmarks" / "results" / f"agent-{mode}-{stamp}.jsonl"
    )
    log = ResultLog(output)
    print(f"writing {log.path}", file=sys.stderr)

    try:
        snapshot = repository_snapshot(runner.root)
        log.write(
            {
                "phase": "header",
                "mode": mode,
                "runner_config": {
                    **dataclasses.asdict(runner.config),
                    "openjarvis_root": str(runner.root),
                },
                "command_template": runner.build_command("<task>", ("<tools>",)),
                "environment": {"JARVIS_NUM_CTX": str(runner.config.context_window)},
                "groups": {name: list(tools) for name, tools in GROUPS.items()},
                "schedule": [{"task": t, "group": g} for t, g in plan],
                "tasks_file": str(args.tasks),
                "tasks_sha256": hashlib.sha256(args.tasks.read_bytes()).hexdigest(),
                "models": ollama_models((runner.config.model, EMBEDDING_MODEL)),
                "repositories": snapshot,
                "probe_limitation": LIMITATION,
            }
        )

        if not verify_groups(runner, args.openjarvis_home, log):
            log.write({"phase": "aborted", "reason": "tool isolation failed"})
            return 1

        if not args.execute:
            return 0

        try:
            log.write({"phase": "index_warmup", **warm_index(runner.root)})
        except Exception as exc:  # noqa: BLE001 - recorded, pilot continues
            log.write({"phase": "index_warmup", "status": "failed", "error": repr(exc)})

        warmup = run_experiment(
            runner,
            task=WARMUP_PROMPT,
            tools=GROUPS["A"],
            original_home=args.openjarvis_home,
        )
        log.write({"phase": "model_warmup", "result": serialize_result(warmup)})

        for sequence, (task_id, group) in enumerate(plan, start=1):
            before = repository_snapshot(runner.root)
            print(f"run {sequence}/9: {task_id} group {group}", file=sys.stderr)

            result = run_experiment(
                runner,
                task=prompts[task_id],
                tools=GROUPS[group],
                original_home=args.openjarvis_home,
            )
            after = repository_snapshot(runner.root)
            unchanged = sources_unchanged(snapshot, before) and sources_unchanged(
                before, after
            )

            log.write(
                {
                    "phase": "measured",
                    "sequence": sequence,
                    "task_id": task_id,
                    "group": group,
                    "tools": list(GROUPS[group]),
                    "status": result.status,
                    "sources_unchanged": unchanged,
                    "repository_status_after": {
                        repo: after[repo]["status_porcelain"]
                        for repo in ("openjarvis", "toolkit")
                    },
                    "result": serialize_result(result),
                }
            )
            print(f"  -> {result.status}", file=sys.stderr)

            if not unchanged:
                log.write({"phase": "aborted", "reason": "source changed during pilot"})
                return 1

        return 0
    finally:
        log.close()


if __name__ == "__main__":
    sys.exit(main())
