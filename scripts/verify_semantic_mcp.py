"""Verify semantic tools through a real MCP session."""

import argparse
import asyncio
import json
import os
import time
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call(session, name, arguments=None):
    start = time.perf_counter()

    result = await session.call_tool(name, arguments or {})

    elapsed = (time.perf_counter() - start) * 1000

    if result.isError:
        raise RuntimeError(f"{name} failed: {result.content}")

    print(f"\nTOOL: {name}")
    print(f"LATENCY: {elapsed:.3f} ms")

    return json.loads(result.content[0].text)


async def verify(workspace):
    root = Path(__file__).resolve().parents[1]

    parameters = StdioServerParameters(
        command="/bin/bash",
        args=[str(root / "scripts" / "run_mcp.sh")],
        env={
            **os.environ,
            "DEVTOOLKIT_WORKSPACE": str(workspace),
        },
    )

    async with (
        stdio_client(parameters) as streams,
        ClientSession(
            *streams,
            read_timeout_seconds=timedelta(minutes=20),
        ) as session,
    ):
        await session.initialize()

        print("MCP CONNECTION: PASS")

        tools = await session.list_tools()

        names = {tool.name for tool in tools.tools}

        expected = {
            "generate_uuid",
            "calculate_hash",
            "get_current_datetime",
            "get_system_info",
            "analyze_project",
            "detect_tech_stack",
            "extract_source",
            "search_code",
            "semantic_search",
            "get_task_context",
            "get_index_status",
            "refresh_semantic_index",
        }

        assert names == expected

        print("DISCOVERED TOOLS:", len(names))

        for tool in tools.tools:
            print(" -", tool.name)

            assert "workspace" not in (tool.inputSchema.get("properties", {}))

        print("WORKSPACE SCHEMA CHECK: PASS")

        initial = await call(session, "get_index_status")

        assert initial["ready"] is False
        assert initial["generation"] == 0

        print("LAZY INITIALIZATION: PASS")

        lexical = await call(
            session,
            "get_task_context",
            {
                "task": "estimate_prompt_tokens",
                "method": "lexical",
                "max_chars": 4000,
                "include_dependencies": False,
            },
        )

        assert lexical["method"] == "lexical"
        assert lexical["source_chars"] <= 4000
        assert lexical["chunks"]

        status = await call(session, "get_index_status")

        assert status["ready"] is False

        print("LEXICAL WITHOUT INDEX: PASS")

        search = await call(
            session,
            "semantic_search",
            {
                "query": ("Recognize Radeon graphics hardware on the local machine"),
                "limit": 5,
            },
        )

        assert search["method"] == "semantic"
        assert search["index_generation"] == 1
        assert search["returned_candidates"] == 5

        print("\nSEMANTIC SEARCH RESULTS")

        for candidate in search["candidates"]:
            print(
                candidate["rank"],
                round(candidate["semantic_score"], 6),
                candidate["qualified_name"],
                candidate["file"],
                candidate["line"],
            )

        ready = await call(session, "get_index_status")

        assert ready["ready"] is True
        assert ready["generation"] == 1

        print("\nINDEX STATISTICS")
        print(json.dumps(ready, indent=2))

        tasks = [
            (
                (
                    "Calculate how many tokens a conversation "
                    "will consume before inference"
                ),
                "estimate_prompt_tokens",
            ),
            (
                ("Periodically receive incoming messages from an IMAP mailbox"),
                "EmailChannel._imap_poll_loop",
            ),
            (
                ("Find scheduled jobs whose execution time has arrived"),
                "SchedulerStore.get_due_tasks",
            ),
        ]

        for task, target in tasks:
            context = await call(
                session,
                "get_task_context",
                {
                    "task": task,
                    "max_chars": 12000,
                    "candidate_limit": 50,
                    "max_chunks": 20,
                    "include_dependencies": True,
                },
            )

            assert context["method"] == "semantic"
            assert context["index_generation"] == 1
            assert context["source_chars"] <= 12000
            assert context["extraction_errors"] == 0
            assert context["chunks"]

            symbols = [chunk["symbol"] for chunk in context["chunks"]]

            rank = symbols.index(target) + 1 if target in symbols else None

            print("TASK:", task)
            print("TARGET:", target)
            print("TARGET CHUNK RANK:", rank)
            print("SOURCE CHARS:", context["source_chars"])
            print("CHUNKS:", len(context["chunks"]))

            for chunk in context["chunks"][:5]:
                print(
                    chunk["symbol"],
                    chunk["file"],
                    chunk["lines"],
                )

        repeated = await call(
            session,
            "semantic_search",
            {
                "query": "Find Python token estimation",
                "limit": 3,
            },
        )

        assert repeated["index_generation"] == 1

        print("INDEX REUSE: PASS")

        refreshed = await call(session, "refresh_semantic_index")

        assert refreshed["status"] == "completed"
        assert refreshed["generation"] == 2

        print("\nREFRESH STATISTICS")
        print(json.dumps(refreshed, indent=2))

        final = await call(session, "get_index_status")

        assert final["ready"] is True
        assert final["generation"] == 2

        print("\nFINAL STATUS")
        print(json.dumps(final, indent=2))

        print("\nREAL MCP SEMANTIC VERIFICATION: PASS")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--workspace",
        type=Path,
        required=True,
    )

    args = parser.parse_args()
    workspace = args.workspace.resolve(strict=True)

    if not workspace.is_dir():
        raise ValueError("Workspace must be a directory.")

    asyncio.run(verify(workspace))


if __name__ == "__main__":
    main()
