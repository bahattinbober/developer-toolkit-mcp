"""Controlled Claude Code comparison: without vs with the toolkit MCP server.

Each task runs twice in a fresh, non-persistent ``claude -p`` session in the
task's repository, once per condition, with the order alternated per task:

* ``A`` (baseline): built-in read-only tools ``Read, Grep, Glob``.
* ``B`` (toolkit):  the same built-in tools plus every tool of this MCP server.
* ``C`` (toolkit only, optional): no built-in tools, only this MCP server.

Both conditions get the identical prompt, which never mentions the toolkit.
``--strict-mcp-config`` ignores the user's own MCP servers; no Claude Code
configuration is written. Write and shell tools are unavailable in both.

Measured per run (from Claude Code's stream-json output): API token usage as
reported by Claude Code (input, cache creation, cache read, output), cost
estimate, duration, turns, tool calls by name, characters of tool results and
the final answer. The answer is scored automatically against the grounded
task's evidence ranges (file + overlapping cited line range) and required
symbols. Claim correctness needs manual review and is not scored here.

The MCP server receives a private HOME so its embedding cache is separate from
the user's default cache; pass ``--server-home`` with a pre-warmed cache to
avoid a multi-minute cold index build inside the first semantic call.

Usage (consumes Claude usage; run only deliberately):
    PYTHONPATH=src:benchmarks uv run python benchmarks/run_claude_code_ab.py \
        --tasks benchmarks/grounded_tasks_development.json \
        --server-home /path/to/home --model sonnet --output out.jsonl
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SERVER_NAME = "devtoolkit"
BUILTIN_TOOLS = "Read,Grep,Glob"

PROMPT = (
    "Answer this question about the repository in the current directory.\n\n"
    "Question: {query}\n\n"
    "Requirements:\n"
    "- Base the answer on the actual source code; do not guess.\n"
    "- For every claim, cite the evidence as path:start-end line ranges "
    "(workspace-relative paths).\n"
    "- Do not modify any files.\n"
    "- Keep the answer concise."
)

CITATION = re.compile(
    r"([A-Za-z0-9_./\-]+\.py)(?::|#L|, lines? |\s+lines?\s+)(\d+)(?:\s*[-–]\s*L?(\d+))?"
)


def load_tasks(paths: list[Path], ids: set[str] | None) -> list[dict[str, Any]]:
    tasks = []
    for path in paths:
        data = json.loads(path.read_text())
        repositories = data["repositories"]
        for task in data["tasks"]:
            if ids and task["id"] not in ids:
                continue
            repo = repositories[task["repository"]]
            task = dict(task)
            task["_workspace"] = str(Path(repo["local_path_hint"]).expanduser())
            task["_revision"] = repo["revision"]
            task["_source"] = path.name
            tasks.append(task)
    return tasks


def git_head(workspace: str) -> str:
    return subprocess.run(
        ["git", "-C", workspace, "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def mcp_config(workspace: str, server_home: Path, directory: Path) -> Path:
    config = {
        "mcpServers": {
            SERVER_NAME: {
                "type": "stdio",
                "command": "/bin/bash",
                "args": [str(ROOT / "scripts" / "run_mcp.sh")],
                "env": {"DEVTOOLKIT_WORKSPACE": workspace, "HOME": str(server_home)},
            }
        }
    }
    path = directory / "mcp.json"
    path.write_text(json.dumps(config))
    return path


def command(condition: str, prompt: str, model: str, config: Path | None) -> list[str]:
    builtin = "" if condition == "C" else BUILTIN_TOOLS
    allowed = builtin
    args = [
        "claude",
        "-p",
        prompt,
        "--output-format",
        "stream-json",
        "--verbose",
        "--model",
        model,
        "--no-session-persistence",
        "--strict-mcp-config",
        "--tools",
        builtin,
    ]
    if condition in ("B", "C"):
        assert config is not None
        args += ["--mcp-config", str(config)]
        allowed = ",".join(filter(None, [allowed, f"mcp__{SERVER_NAME}"]))
    args += ["--allowedTools", allowed]
    return args


def result_text(block: dict[str, Any]) -> str:
    content = block.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    return ""


def parse_stream(lines: list[str]) -> dict[str, Any]:
    tool_calls: dict[str, int] = {}
    tool_errors = 0
    tool_result_chars = 0
    tool_results = 0
    final: dict[str, Any] | None = None
    init: dict[str, Any] = {}
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            init = {
                "model": event.get("model"),
                "mcp_servers": event.get("mcp_servers"),
                "tools": event.get("tools"),
            }
        elif kind == "assistant":
            for block in event["message"].get("content", []):
                if block.get("type") == "tool_use":
                    name = block["name"]
                    tool_calls[name] = tool_calls.get(name, 0) + 1
        elif kind == "user":
            content = event.get("message", {}).get("content", [])
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    tool_results += 1
                    tool_result_chars += len(result_text(block))
                    tool_errors += bool(block.get("is_error"))
        elif kind == "result":
            final = event
    return {
        "init": init,
        "tool_calls": tool_calls,
        "tool_call_total": sum(tool_calls.values()),
        "tool_results": tool_results,
        "tool_errors": tool_errors,
        "tool_result_chars": tool_result_chars,
        "final": final,
    }


def overlaps(cited: tuple[int, int], expected: list[int], slack: int = 3) -> bool:
    return cited[0] <= expected[1] + slack and cited[1] >= expected[0] - slack


def score(task: dict[str, Any], answer: str) -> dict[str, Any]:
    citations = []
    for match in CITATION.finditer(answer):
        start = int(match.group(2))
        end = int(match.group(3) or start)
        citations.append(
            (match.group(1).lstrip("./"), min(start, end), max(start, end))
        )

    def file_matches(cited: str, expected: str) -> bool:
        return (
            cited == expected
            or expected.endswith("/" + cited)
            or cited.endswith(expected)
        )

    evidence_hits = []
    for evidence in task["evidence"]:
        hit = any(
            file_matches(path, evidence["file"]) and overlaps((a, b), evidence["lines"])
            for path, a, b in citations
        )
        evidence_hits.append({"id": evidence["id"], "hit": hit})
    evidence_files = sorted({evidence["file"] for evidence in task["evidence"]})
    files_cited = [
        expected
        for expected in evidence_files
        if any(file_matches(path, expected) for path, _, _ in citations)
    ]
    symbols = [s["qualified_name"] for s in task["required_symbols"]]
    mentioned = [s for s in symbols if s.split(".")[-1] in answer]
    hits = sum(entry["hit"] for entry in evidence_hits)
    return {
        "citations": len(citations),
        "evidence_hits": evidence_hits,
        "evidence_recall": hits / len(evidence_hits) if evidence_hits else None,
        "evidence_file_recall": len(files_cited) / len(evidence_files),
        "required_symbol_recall": len(mentioned) / len(symbols) if symbols else None,
    }


def run_one(
    task: dict[str, Any],
    condition: str,
    model: str,
    server_home: Path,
    timeout: int,
) -> dict[str, Any]:
    prompt = PROMPT.format(query=task["query"])
    with tempfile.TemporaryDirectory(prefix="cc-ab-") as tmp:
        config = (
            mcp_config(task["_workspace"], server_home, Path(tmp))
            if condition in ("B", "C")
            else None
        )
        argv = command(condition, prompt, model, config)
        start = time.perf_counter()
        status = "completed"
        try:
            completed = subprocess.run(
                argv,
                check=False,
                cwd=task["_workspace"],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout,
                env={**os.environ},
            )
            stdout, stderr, code = (
                completed.stdout,
                completed.stderr,
                completed.returncode,
            )
        except subprocess.TimeoutExpired as exc:
            status = "timeout"
            stdout = (
                exc.stdout.decode()
                if isinstance(exc.stdout, bytes)
                else exc.stdout or ""
            )
            stderr = (
                exc.stderr.decode()
                if isinstance(exc.stderr, bytes)
                else exc.stderr or ""
            )
            code = None
        wall = time.perf_counter() - start

    parsed = parse_stream(stdout.splitlines())
    final = parsed.pop("final") or {}
    answer = final.get("result") or ""
    if status == "completed" and (code != 0 or final.get("is_error") or not final):
        status = "failed"
    init = parsed.pop("init")
    toolkit_tools = sorted(t for t in init.get("tools") or [] if t.startswith("mcp__"))
    usage = final.get("usage") or {}
    record = {
        "task_id": task["id"],
        "repository": task["repository"],
        "category": task["category"],
        "condition": condition,
        "status": status,
        "exit_code": code,
        "wall_seconds": round(wall, 2),
        "model_reported": init.get("model"),
        "mcp_servers": init.get("mcp_servers"),
        "toolkit_tools_available": len(toolkit_tools),
        "builtin_tools_available": sorted(
            t for t in init.get("tools") or [] if not t.startswith("mcp__")
        ),
        "num_turns": final.get("num_turns"),
        "duration_ms": final.get("duration_ms"),
        "total_cost_usd": final.get("total_cost_usd"),
        "usage": {
            key: usage.get(key)
            for key in (
                "input_tokens",
                "cache_creation_input_tokens",
                "cache_read_input_tokens",
                "output_tokens",
            )
        },
        "permission_denials": len(final.get("permission_denials") or []),
        **parsed,
        "answer_chars": len(answer),
        "answer": answer,
        "score": score(task, answer),
    }
    if status != "completed":
        record["stderr_excerpt"] = stderr[-2000:]
    return record


def rotate(conditions: str, index: int) -> tuple[str, ...]:
    """Latin-square style order: shift the condition order per task."""
    shift = index % len(conditions)
    return tuple(conditions[shift:] + conditions[:shift])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tasks", type=Path, nargs="+", required=True)
    parser.add_argument("--task-ids", nargs="*")
    parser.add_argument("--server-home", type=Path, required=True)
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--conditions",
        default="AB",
        help="A=built-ins, B=built-ins+toolkit, C=toolkit only (e.g. AB, C, ABC)",
    )
    args = parser.parse_args()
    if not args.conditions or set(args.conditions) - set("ABC"):
        raise SystemExit("--conditions must use A, B and C")

    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite {args.output}")
    if any("validation" in path.name for path in args.tasks):
        raise SystemExit("Validation splits are held out; use development tasks.")

    tasks = load_tasks(args.tasks, set(args.task_ids) if args.task_ids else None)
    for task in tasks:
        head = git_head(task["_workspace"])
        if head != task["_revision"]:
            raise SystemExit(
                f"{task['_workspace']} is at {head}, expected {task['_revision']}"
            )

    header = {
        "type": "header",
        "schema": "claude-code-ab/1",
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": args.model,
        "builtin_tools": BUILTIN_TOOLS,
        "prompt_template": PROMPT,
        "tasks": [task["id"] for task in tasks],
        "claude_version": subprocess.run(
            ["claude", "--version"], check=False, capture_output=True, text=True
        ).stdout.strip(),
    }
    with args.output.open("x") as out:
        out.write(json.dumps(header) + "\n")
        for index, task in enumerate(tasks):
            order = rotate(args.conditions, index)
            for position, condition in enumerate(order):
                record = run_one(
                    task, condition, args.model, args.server_home, args.timeout
                )
                record["order"] = "".join(order)
                record["position"] = position
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                out.flush()
                print(
                    f"{task['id']} {condition}: {record['status']} "
                    f"turns={record['num_turns']} tools={record['tool_call_total']} "
                    f"cost={record['total_cost_usd']} "
                    f"evidence={record['score']['evidence_recall']}",
                    flush=True,
                )


if __name__ == "__main__":
    main()
