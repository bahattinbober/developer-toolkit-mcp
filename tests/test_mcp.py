"""End-to-end MCP protocol tests."""

import json
import os
import sys
import uuid
from pathlib import Path

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.fixture
def server_parameters(tmp_path):
    source = Path(__file__).resolve().parents[1] / "src"

    (tmp_path / "main.py").write_text("print('hello')\n")
    (tmp_path / "pyproject.toml").write_text("[project]\n")

    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "developer_toolkit.server"],
        env={
            **os.environ,
            "PYTHONPATH": str(source),
            "DEVTOOLKIT_WORKSPACE": str(tmp_path),
        },
    )


@pytest.mark.asyncio
async def test_mcp_tool_discovery(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        result = await session.list_tools()

        names = {tool.name for tool in result.tools}

        assert names == {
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


@pytest.mark.asyncio
async def test_mcp_uuid_execution(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool("generate_uuid", {})

        assert not result.isError
        assert uuid.UUID(result.content[0].text).version == 4


@pytest.mark.asyncio
async def test_mcp_hash_execution(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool(
            "calculate_hash",
            {"text": "OpenJarvis"},
        )

        assert not result.isError
        assert result.content[0].text == (
            "9a6858ce5d308f6fc85d43a71297fc26e46e92d094ee1abe63687e11dc8b664a"
        )


@pytest.mark.asyncio
async def test_mcp_project_analysis(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool("analyze_project", {})

        assert not result.isError

        data = json.loads(result.content[0].text)

        assert data["total_files"] == 1
        assert data["total_lines"] == 1


@pytest.mark.asyncio
async def test_mcp_technology_detection(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool("detect_tech_stack", {})

        assert not result.isError

        data = json.loads(result.content[0].text)

        assert data["total_technologies"] == 1
        assert data["technologies"][0]["name"] == "Python"


@pytest.mark.asyncio
async def test_mcp_workspace_not_exposed(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.list_tools()

        for tool in result.tools:
            assert "workspace" not in tool.inputSchema.get("properties", {})


@pytest.mark.asyncio
async def test_mcp_extract_source(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool(
            "extract_source",
            arguments={
                "file": "main.py",
                "start_line": 1,
                "end_line": 1,
            },
        )

        assert not result.isError

        data = json.loads(result.content[0].text)

        assert data["file"] == "main.py"
        assert data["returned_lines"] == 1
        assert data["start_line"] == 1
        assert data["end_line"] == 1
        assert data["content"]


@pytest.mark.asyncio
async def test_mcp_extract_source_rejects_traversal(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool(
            "extract_source",
            arguments={"file": "../outside.py"},
        )

        assert result.isError


@pytest.mark.asyncio
async def test_mcp_extract_source_rejects_absolute_path(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool(
            "extract_source",
            arguments={"file": "/tmp/external.py"},
        )

        assert result.isError


@pytest.mark.asyncio
async def test_mcp_index_initial_status(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool("get_index_status", {})

        assert not result.isError

        data = json.loads(result.content[0].text)

        assert data["ready"] is False
        assert data["generation"] == 0
        assert data["statistics"] is None


@pytest.mark.asyncio
async def test_mcp_invalid_semantic_query(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool(
            "semantic_search",
            {"query": ""},
        )

        assert result.isError

        status = await session.call_tool("get_index_status", {})

        assert not json.loads(status.content[0].text)["ready"]


@pytest.mark.asyncio
async def test_mcp_lexical_context(server_parameters):
    workspace = Path(server_parameters.env["DEVTOOLKIT_WORKSPACE"])

    (workspace / "hardware.py").write_text(
        "def detect_gpu():\n    return 'AMD Radeon'\n"
    )

    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool(
            "get_task_context",
            {
                "task": "detect_gpu",
                "method": "lexical",
                "include_dependencies": False,
                "max_chars": 2000,
            },
        )

        assert not result.isError

        data = json.loads(result.content[0].text)

        assert data["method"] == "lexical"
        assert data["source_chars"] <= 2000

        assert any("AMD Radeon" in chunk["code"] for chunk in data["chunks"])

        status = await session.call_tool("get_index_status", {})

        assert not json.loads(status.content[0].text)["ready"]


@pytest.mark.asyncio
async def test_mcp_invalid_context_budget(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool(
            "get_task_context",
            {
                "task": "gpu",
                "max_chars": 32001,
            },
        )

        assert result.isError


@pytest.mark.asyncio
async def test_mcp_task_context_method_schema(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        result = await session.list_tools()

        tool = next(item for item in result.tools if item.name == "get_task_context")
        method = tool.inputSchema["properties"]["method"]

        # Stage 35: RRF is the default; previous methods remain available.
        assert method["enum"] == ["rrf", "semantic", "lexical"]
        assert method["default"] == "rrf"
        assert "semantic_search" not in tool.description


@pytest.mark.asyncio
async def test_mcp_search_code_schema(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()
        result = await session.list_tools()

        tool = next(item for item in result.tools if item.name == "search_code")
        properties = tool.inputSchema["properties"]

        assert tool.inputSchema["required"] == ["query"]
        assert set(properties) == {
            "query",
            "case_sensitive",
            "path",
            "max_results",
            "max_output_chars",
        }
        assert "get_task_context" not in tool.description
        assert "semantic_search" not in tool.description


@pytest.mark.asyncio
async def test_mcp_search_code(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool(
            "search_code",
            arguments={"query": "HELLO"},
        )

        assert not result.isError

        data = json.loads(result.content[0].text)

        assert data["matches"] == [
            {"file": "main.py", "line": 1, "text": "print('hello')"}
        ]
        assert data["truncated"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "arguments",
    [
        {"query": ""},
        {"query": "hello", "path": "../"},
        {"query": "hello", "path": "/tmp"},
        {"query": "hello", "max_results": 0},
    ],
)
async def test_mcp_search_code_rejects_invalid_arguments(
    server_parameters,
    arguments,
):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool("search_code", arguments=arguments)

        assert result.isError


@pytest.mark.asyncio
async def test_mcp_tools_return_plain_text_only(server_parameters):
    """String results must not be duplicated as {"result": ...} structured
    content, which clients display re-escaped (larger context)."""
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        tools = await session.list_tools()

        assert all(tool.outputSchema is None for tool in tools.tools)

        for name, arguments in (
            ("search_code", {"query": "hello"}),
            ("calculate_hash", {"text": "abc"}),
            ("get_index_status", {}),
        ):
            result = await session.call_tool(name, arguments=arguments)

            assert not result.isError
            assert result.structuredContent is None
            assert len(result.content) == 1


@pytest.mark.asyncio
async def test_mcp_search_code_single_file_scope(server_parameters):
    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        result = await session.call_tool(
            "search_code",
            arguments={"query": "hello", "path": "main.py"},
        )

        assert not result.isError

        data = json.loads(result.content[0].text)

        assert data["path"] == "main.py"
        assert [match["line"] for match in data["matches"]] == [1]


def test_tool_selection_parsing():
    from developer_toolkit.server import parse_tool_selection

    assert parse_tool_selection(None) is None
    assert parse_tool_selection("  ") is None
    assert parse_tool_selection("search_code, extract_source,") == {
        "search_code",
        "extract_source",
    }

    with pytest.raises(ValueError):
        parse_tool_selection(" , ")


def test_create_server_rejects_unknown_tool(tmp_path):
    from developer_toolkit.config import ToolkitConfig
    from developer_toolkit.server import create_server

    with pytest.raises(ValueError, match="nonexistent"):
        create_server(ToolkitConfig(workspace=tmp_path), tools={"nonexistent"})


@pytest.mark.asyncio
async def test_mcp_tool_selection_from_environment(server_parameters):
    server_parameters.env["DEVTOOLKIT_TOOLS"] = "search_code,extract_source"

    async with (
        stdio_client(server_parameters) as streams,
        ClientSession(*streams) as session,
    ):
        await session.initialize()

        tools = await session.list_tools()

        assert {tool.name for tool in tools.tools} == {
            "search_code",
            "extract_source",
        }

        result = await session.call_tool("generate_uuid", arguments={})

        assert result.isError
