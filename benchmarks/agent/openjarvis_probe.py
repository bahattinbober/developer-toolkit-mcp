"""Reconstruct the tool list that ``jarvis ask --tools`` would give an agent.

Executed by ``tool_probe.py`` with OpenJarvis's own interpreter (``uv run
--no-sync python -I``) and the isolated OPENJARVIS_HOME/OPENJARVIS_CONFIG.
Uses OpenJarvis's existing functions in the same order as
``openjarvis.cli.ask``: tool-name resolution, registry tools, MCP tools
(include/exclude/allowed filters), de-duplication, skills gate, and the
OpenAI-format conversion that the orchestrator sends to the engine.

Only lists MCP tools: it never calls a tool, so it builds no semantic index
and performs no inference. Writes one JSON document to the given path.

Limitation: this reconstructs the loading path; it does not intercept the
request that the agent actually sends to the model.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def probe(requested: str) -> dict:
    from openjarvis.cli._tool_names import resolve_tool_names
    from openjarvis.cli.ask import _build_tools
    from openjarvis.core.config import load_config
    from openjarvis.mcp.loader import load_mcp_tools_from_config
    from openjarvis.tools._stubs import ToolExecutor

    config = load_config()

    tool_names = resolve_tool_names(
        requested,
        getattr(config.tools, "enabled", None),
        getattr(config.agent, "tools", None),
    )

    import openjarvis.tools  # noqa: F401  (registers built-in tools)

    registry_tools = _build_tools(
        tool_names,
        config,
        None,
        config.intelligence.default_model,
    )

    mcp_tools, clients = load_mcp_tools_from_config(
        config.tools.mcp,
        allowed_names=set(tool_names) if tool_names else None,
        config_dir=config._config_dir,
    )

    try:
        tools = list(registry_tools)
        existing = {tool.spec.name for tool in tools}
        discovered_mcp = [tool.spec.name for tool in mcp_tools]

        for tool in mcp_tools:
            if tool.spec.name not in existing:
                tools.append(tool)
                existing.add(tool.spec.name)

        openai_tools = ToolExecutor(tools).get_openai_tools()
    finally:
        for client in clients:
            try:
                client.close()
            except Exception as exc:  # noqa: BLE001 - report, keep probe result
                print(f"MCP client close failed: {exc}", file=sys.stderr)

    return {
        "resolved_tool_names": tool_names,
        "registry_tools": [tool.spec.name for tool in registry_tools],
        "mcp_tools": discovered_mcp,
        "clients_closed": len(clients),
        "openai_tools": openai_tools,
        "effective_config": {
            "config_dir": str(config._config_dir),
            "agent_max_turns": config.agent.max_turns,
            "agent_context_from_memory": config.agent.context_from_memory,
            "skills_enabled": config.skills.enabled,
            "telemetry_enabled": config.telemetry.enabled,
            "telemetry_db_path": config.telemetry.db_path,
            "traces_enabled": config.traces.enabled,
            "traces_db_path": config.traces.db_path,
            "mcp_enabled": config.tools.mcp.enabled,
            "mcp_servers": config.tools.mcp.servers,
            "default_model": config.intelligence.default_model,
            "default_engine": config.engine.default,
        },
    }


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("usage: openjarvis_probe.py TOOL[,TOOL...] OUTPUT_JSON")

    result = probe(sys.argv[1])
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
