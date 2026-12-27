"""Validate every exposed MCP tool through a real stdio session.

Launches ``scripts/run_mcp.sh`` exactly as an MCP client would, against a
generated fixture workspace (unicode names, CRLF, Latin-1, NUL bytes, an
oversized file, an outward symlink, sensitive and ignored files) and,
optionally, against a large real repository. Each check records pass/fail,
latency and output size; the report is written as JSON.

The child process gets a temporary HOME so the embedding cache is isolated
from the user's default cache. Semantic checks need local Ollama with
``nomic-embed-text``; pass ``--skip-semantic`` to run without it.

Usage:
    uv run python scripts/validate_mcp_tools.py --output report.json \
        [--large-workspace ~/AI/OpenJarvis] [--skip-semantic]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import platform
import resource
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]

EXPECTED_TOOLS = {
    "generate_uuid",
    "calculate_hash",
    "get_current_datetime",
    "get_system_info",
    "analyze_project",
    "detect_tech_stack",
    "extract_source",
    "search_code",
    "get_index_status",
    "refresh_semantic_index",
    "semantic_search",
    "get_task_context",
}

SECRET_MARKER = "VALIDATION_SECRET_MARKER_7f3a"
OUTSIDE_MARKER = "VALIDATION_OUTSIDE_MARKER_91c2"


def build_fixture(root: Path, outside: Path) -> Path:
    """Create a small workspace that exercises edge cases."""

    workspace = root / "workspace"
    package = workspace / "pkg"
    package.mkdir(parents=True)

    (workspace / "pyproject.toml").write_text(
        '[project]\nname = "fixture"\ndependencies = ["requests"]\n'
    )
    (package / "__init__.py").write_text("")
    (package / "billing.py").write_text(
        "class InvoiceCalculator:\n"
        '    """Compute invoice totals including tax."""\n\n'
        "    def total_with_tax(self, amount: float, rate: float) -> float:\n"
        "        return amount * (1 + rate)\n\n\n"
        "def retry_payment(attempts: int) -> bool:\n"
        '    """Retry a failed card payment a bounded number of times."""\n'
        "    for _ in range(attempts):\n"
        "        if charge_card():\n"
        "            return True\n"
        "    return False\n\n\n"
        "def charge_card() -> bool:\n"
        "    return False\n"
    )
    (package / "modül_çalışma.py").write_text(
        'def selamla(isim: str) -> str:\n    return f"Merhaba {isim} — ünicode"\n',
        encoding="utf-8",
    )
    (package / "with space.py").write_text("def spaced_name():\n    return 1\n")
    (package / "crlf.py").write_bytes(b"def crlf_function():\r\n    return 2\r\n")
    (package / "latin.py").write_bytes(
        b"# -*- coding: latin-1 -*-\ndef latin_text():\n    return '\xe9t\xe9'\n"
    )
    (package / "binary.py").write_bytes(b"def nul():\n    return 1\x00\n")
    (package / "huge.py").write_text("x = 1\n" * 400_000)  # ~2.4 MB > 2 MiB

    (outside / "leak.py").write_text(f"LEAK = '{OUTSIDE_MARKER}'\n")
    (package / "link.py").symlink_to(outside / "leak.py")
    (workspace / "linkdir").symlink_to(outside, target_is_directory=True)

    (workspace / ".env").write_text(f"TOKEN={SECRET_MARKER}\n")
    (workspace / "secrets.py").write_text(f"KEY = '{SECRET_MARKER}'\n")
    for ignored in ("node_modules", ".venv", ".git", "__pycache__"):
        (workspace / ignored).mkdir()
        (workspace / ignored / "ignored.py").write_text(f"HIDDEN = '{SECRET_MARKER}'\n")

    return workspace


class Recorder:
    def __init__(self, session: ClientSession, label: str):
        self.session = session
        self.label = label
        self.checks: list[dict[str, Any]] = []

    async def check(
        self,
        name: str,
        tool: str,
        arguments: dict[str, Any] | None,
        expect_error: bool,
        predicate: Callable[[Any, str], bool] | None = None,
    ) -> Any:
        start = time.perf_counter()
        error_text = None
        parsed: Any = None
        text = ""

        try:
            result = await self.session.call_tool(tool, arguments or {})
            text = "".join(
                part.text for part in result.content if hasattr(part, "text")
            )
            is_error = bool(result.isError)
        except Exception as exc:  # noqa: BLE001 - any protocol failure fails the check
            is_error = True
            error_text = f"{type(exc).__name__}: {exc}"

        elapsed_ms = (time.perf_counter() - start) * 1000

        if not is_error:
            try:
                parsed = json.loads(text)
            except ValueError:
                parsed = text

        passed = is_error == expect_error

        if passed and predicate is not None:
            try:
                passed = bool(predicate(parsed, text))
            except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
                passed = False
                error_text = f"predicate raised {type(exc).__name__}: {exc}"

        # Never let source or secrets leak into the report.
        leaked = SECRET_MARKER in text or OUTSIDE_MARKER in text
        if leaked:
            passed = False

        entry = {
            "workspace": self.label,
            "check": name,
            "tool": tool,
            "expect_error": expect_error,
            "is_error": is_error,
            "passed": passed,
            "leaked_marker": leaked,
            "latency_ms": round(elapsed_ms, 2),
            "output_chars": len(text),
        }
        if is_error:
            entry["error_excerpt"] = (error_text or text)[:200]
        self.checks.append(entry)

        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {self.label}:{tool}:{name} ({elapsed_ms:.0f} ms)")
        return parsed


def server_parameters(workspace: Path, home: Path) -> StdioServerParameters:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("DEVTOOLKIT_")
    }
    env["HOME"] = str(home)
    env["DEVTOOLKIT_WORKSPACE"] = str(workspace)
    return StdioServerParameters(
        command="/bin/bash",
        args=[str(ROOT / "scripts" / "run_mcp.sh")],
        env=env,
    )


async def fixture_checks(r: Recorder, skip_semantic: bool) -> None:
    tools = await r.session.list_tools()
    names = {tool.name for tool in tools.tools}
    r.checks.append(
        {
            "workspace": r.label,
            "check": "discovery",
            "tool": "list_tools",
            "passed": names == EXPECTED_TOOLS
            and all(
                "workspace" not in tool.inputSchema.get("properties", {})
                and tool.description
                for tool in tools.tools
            ),
            "discovered": sorted(names),
        }
    )
    print(f"[{'PASS' if names == EXPECTED_TOOLS else 'FAIL'}] discovery {len(names)}")

    # Utilities
    await r.check(
        "uuid4",
        "generate_uuid",
        None,
        False,
        lambda p, t: len(t) == 36 and t[14] == "4",
    )
    await r.check(
        "known_hash",
        "calculate_hash",
        {"text": "abc"},
        False,
        lambda p, t: (
            t == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        ),
    )
    await r.check("empty_hash", "calculate_hash", {"text": ""}, False)
    await r.check("unicode_hash", "calculate_hash", {"text": "çğış—🙂"}, False)
    await r.check("missing_arg", "calculate_hash", {}, True)
    await r.check("wrong_type", "calculate_hash", {"text": 5}, True)
    await r.check(
        "iso_datetime",
        "get_current_datetime",
        None,
        False,
        lambda p, t: datetime.fromisoformat(t).tzinfo is not None,
    )
    await r.check(
        "system_info",
        "get_system_info",
        None,
        False,
        lambda p, t: {"os", "architecture", "python_version"} <= set(p),
    )

    # Project analysis
    await r.check(
        "fixture_stats",
        "analyze_project",
        None,
        False,
        lambda p, t: p["truncated"] is False and SECRET_MARKER not in t,
    )
    await r.check(
        "fixture_stack",
        "detect_tech_stack",
        None,
        False,
        lambda p, t: "Python" in t,
    )

    # extract_source
    await r.check(
        "range",
        "extract_source",
        {"file": "pkg/billing.py", "start_line": 4, "end_line": 5},
        False,
        lambda p, t: "total_with_tax" in t,
    )
    await r.check(
        "unicode_file",
        "extract_source",
        {"file": "pkg/modül_çalışma.py"},
        False,
        lambda p, t: "Merhaba" in t and "ünicode" in t,
    )
    await r.check(
        "space_in_name", "extract_source", {"file": "pkg/with space.py"}, False
    )
    await r.check(
        "crlf",
        "extract_source",
        {"file": "pkg/crlf.py"},
        False,
        lambda p, t: "crlf_function" in t,
    )
    await r.check(
        "latin1",
        "extract_source",
        {"file": "pkg/latin.py"},
        False,
        lambda p, t: "été" in t,
    )
    await r.check(
        "truncation",
        "extract_source",
        {"file": "pkg/billing.py", "max_lines": 2},
        False,
        lambda p, t: "true" in t.lower(),
    )
    for name, args in {
        "traversal": {"file": "../outside/leak.py"},
        "absolute": {"file": "/etc/passwd"},
        "symlink_file": {"file": "pkg/link.py"},
        "symlink_dir": {"file": "linkdir/leak.py"},
        "sensitive_env": {"file": ".env"},
        "sensitive_py": {"file": "secrets.py"},
        "sensitive_case": {"file": "SECRETS.py"},
        "ignored_dir": {"file": "node_modules/ignored.py"},
        "git_dir": {"file": ".git/ignored.py"},
        "non_python": {"file": "pyproject.toml"},
        "nul_bytes": {"file": "pkg/binary.py"},
        "oversized": {"file": "pkg/huge.py"},
        "missing": {"file": "pkg/missing.py"},
        "empty_path": {"file": ""},
        "directory": {"file": "pkg"},
        "zero_start": {"file": "pkg/billing.py", "start_line": 0},
        "reversed_range": {"file": "pkg/billing.py", "start_line": 5, "end_line": 2},
        "negative_max_lines": {"file": "pkg/billing.py", "max_lines": -1},
        "wrong_type": {"file": "pkg/billing.py", "start_line": "x"},
        "nul_in_path": {"file": "pkg/billing.py\x00.txt"},
    }.items():
        await r.check(name, "extract_source", args, True)

    # search_code
    await r.check(
        "literal",
        "search_code",
        {"query": "retry_payment"},
        False,
        lambda p, t: "pkg/billing.py" in t,
    )
    await r.check(
        "unicode_query",
        "search_code",
        {"query": "Merhaba"},
        False,
        lambda p, t: "modül_çalışma.py" in t,
    )
    await r.check(
        "regex_is_literal",
        "search_code",
        {"query": "retry_.*"},
        False,
        lambda p, t: "billing.py" not in t,
    )
    await r.check(
        "case_sensitive",
        "search_code",
        {"query": "INVOICECALCULATOR", "case_sensitive": True},
        False,
        lambda p, t: "billing.py" not in t,
    )
    await r.check(
        "scoped",
        "search_code",
        {"query": "def", "path": "pkg"},
        False,
        lambda p, t: "pkg/" in t,
    )
    await r.check(
        "single_file_scope",
        "search_code",
        {"query": "def", "path": "pkg/billing.py"},
        False,
        lambda p, t: {m["file"] for m in p["matches"]} == {"pkg/billing.py"},
    )
    await r.check(
        "excludes_secrets_and_symlinks",
        "search_code",
        {"query": "MARKER"},
        False,
        lambda p, t: SECRET_MARKER not in t and OUTSIDE_MARKER not in t,
    )
    await r.check(
        "result_bound",
        "search_code",
        {"query": "x = 1", "max_results": 1},
        False,
    )
    for name, args in {
        "empty_query": {"query": ""},
        "whitespace_query": {"query": "   "},
        "traversal_scope": {"query": "x", "path": ".."},
        "absolute_scope": {"query": "x", "path": "/etc"},
        "symlink_scope": {"query": "x", "path": "linkdir"},
        "symlink_file_scope": {"query": "x", "path": "pkg/link.py"},
        "sensitive_file_scope": {"query": "x", "path": "secrets.py"},
        "binary_file_scope": {"query": "x", "path": "pkg/binary.py"},
        "zero_results": {"query": "x", "max_results": 0},
        "huge_results": {"query": "x", "max_results": 10**9},
        "tiny_output": {"query": "x", "max_output_chars": 1},
    }.items():
        await r.check(name, "search_code", args, True)

    # Context (lexical) and semantic argument validation (no index build)
    await r.check(
        "initial_status",
        "get_index_status",
        None,
        False,
        lambda p, t: p["ready"] is False,
    )
    await r.check(
        "lexical_context",
        "get_task_context",
        {"task": "retry a failed card payment", "method": "lexical", "max_chars": 2000},
        False,
        lambda p, t: p["source_chars"] <= 2000 and "retry_payment" in t,
    )
    for name, args in {
        "empty_task": {"task": "", "method": "lexical"},
        "huge_budget": {"task": "x", "method": "lexical", "max_chars": 10**6},
        "zero_budget": {"task": "x", "method": "lexical", "max_chars": 0},
        "bad_method": {"task": "x", "method": "regex"},
        "too_long_task": {"task": "x" * 10001, "method": "lexical"},
        "bad_chunks": {"task": "x", "method": "lexical", "max_chunks": 0},
    }.items():
        await r.check(name, "get_task_context", args, True)
    for name, args in {
        "empty_query": {"query": ""},
        "zero_limit": {"query": "x", "limit": 0},
        "huge_limit": {"query": "x", "limit": 51},
    }.items():
        await r.check(name, "semantic_search", args, True)
    await r.check(
        "still_lazy",
        "get_index_status",
        None,
        False,
        lambda p, t: p["ready"] is False,
    )

    if skip_semantic:
        return

    await r.check(
        "semantic_finds_payment_retry",
        "semantic_search",
        {"query": "try charging the credit card again after it failed", "limit": 3},
        False,
        lambda p, t: (
            p["candidates"][0]["qualified_name"] in {"retry_payment", "charge_card"}
        ),
    )
    await r.check(
        "ready_after_search",
        "get_index_status",
        None,
        False,
        lambda p, t: p["ready"] is True and p["generation"] == 1,
    )
    await r.check(
        "semantic_context",
        "get_task_context",
        {"task": "how is tax added to an invoice total", "max_chars": 3000},
        False,
        lambda p, t: p["source_chars"] <= 3000 and "total_with_tax" in t,
    )
    await r.check(
        "refresh",
        "refresh_semantic_index",
        None,
        False,
        lambda p, t: p["status"] == "completed" and p["generation"] == 2,
    )


async def large_checks(r: Recorder, skip_semantic: bool) -> None:
    await r.check(
        "large_stats", "analyze_project", None, False, lambda p, t: p["total_files"] > 0
    )
    await r.check("large_stack", "detect_tech_stack", None, False)
    await r.check(
        "common_token_bounded",
        "search_code",
        {"query": "self", "max_results": 200, "max_output_chars": 12000},
        False,
        lambda p, t: len(t) <= 12000,
    )
    await r.check("rare_token", "search_code", {"query": "zzzq_not_present"}, False)
    await r.check(
        "lexical_context_large",
        "get_task_context",
        {"task": "tool execution loop guard", "method": "lexical", "max_chars": 8000},
        False,
        lambda p, t: p["source_chars"] <= 8000,
    )
    if skip_semantic:
        return
    await r.check(
        "cold_semantic_search",
        "semantic_search",
        {"query": "retry a request when the server rejects tools", "limit": 5},
        False,
        lambda p, t: len(p["candidates"]) == 5,
    )
    await r.check(
        "warm_semantic_search",
        "semantic_search",
        {"query": "estimate how many tokens a prompt uses", "limit": 5},
        False,
        lambda p, t: len(p["candidates"]) == 5,
    )
    await r.check(
        "semantic_context_large",
        "get_task_context",
        {"task": "estimate how many tokens a prompt uses", "max_chars": 8000},
        False,
        lambda p, t: p["source_chars"] <= 8000,
    )


async def run_session(
    workspace: Path, home: Path, label: str, body, skip_semantic: bool
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    start = time.perf_counter()
    parameters = server_parameters(workspace, home)
    async with (
        stdio_client(parameters) as streams,
        ClientSession(*streams, read_timeout_seconds=timedelta(minutes=20)) as session,
    ):
        init = await session.initialize()
        recorder = Recorder(session, label)
        await body(recorder, skip_semantic)
    shutdown_s = time.perf_counter() - start
    return recorder.checks, {
        "server_name": init.serverInfo.name,
        "protocol_version": init.protocolVersion,
        "session_seconds": round(shutdown_s, 2),
        "clean_shutdown": True,
    }


async def main_async(args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory(prefix="mcp-validate-") as tmp:
        tmp_path = Path(tmp)
        outside = tmp_path / "outside"
        outside.mkdir()
        home = args.server_home or tmp_path / "home"
        home.mkdir(exist_ok=True)
        workspace = build_fixture(tmp_path, outside)

        sessions = {}
        checks, sessions["fixture"] = await run_session(
            workspace, home, "fixture", fixture_checks, args.skip_semantic
        )
        if args.large_workspace:
            large, sessions["large"] = await run_session(
                args.large_workspace.resolve(strict=True),
                home,
                "large",
                large_checks,
                args.skip_semantic,
            )
            checks += large

    failed = [c for c in checks if not c["passed"]]
    report = {
        "schema": "mcp-tool-validation/1",
        "recorded_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "skip_semantic": args.skip_semantic,
        "large_workspace": str(args.large_workspace) if args.large_workspace else None,
        "sessions": sessions,
        "client_max_rss_kib_children": resource.getrusage(
            resource.RUSAGE_CHILDREN
        ).ru_maxrss,
        "total_checks": len(checks),
        "passed": len(checks) - len(failed),
        "failed": len(failed),
        "tools_covered": sorted({c["tool"] for c in checks} - {"list_tools"}),
        "checks": checks,
    }
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(f"\n{report['passed']}/{report['total_checks']} checks passed")
    for c in failed:
        print("FAILED:", c["workspace"], c["tool"], c["check"], c.get("error_excerpt"))
    return 1 if failed else 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--large-workspace", type=Path)
    parser.add_argument("--skip-semantic", action="store_true")
    parser.add_argument(
        "--server-home",
        type=Path,
        help="HOME for the server (embedding cache location); default: temporary",
    )
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(f"Refusing to overwrite {args.output}")
    raise SystemExit(asyncio.run(main_async(args)))


if __name__ == "__main__":
    main()
