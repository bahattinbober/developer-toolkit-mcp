"""MCP server for the developer intelligence toolkit."""

from mcp.server.fastmcp import FastMCP

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.project import analyze_project
from developer_toolkit.tools.source_extraction import extract_source
from developer_toolkit.tools.system import get_system_info
from developer_toolkit.tools.tech_stack import detect_tech_stack
from developer_toolkit.tools.utilities import (
    calculate_hash,
    generate_uuid,
    get_current_datetime,
)


def create_server(config: ToolkitConfig) -> FastMCP:
    """Create an MCP server with a fixed workspace."""
    mcp = FastMCP("Developer Intelligence Toolkit")

    mcp.tool()(generate_uuid)
    mcp.tool()(calculate_hash)
    mcp.tool()(get_current_datetime)
    mcp.tool()(get_system_info)

    @mcp.tool(name="analyze_project")
    def project_analysis() -> str:
        """Analyze source languages, files and lines in the workspace."""
        return analyze_project(config)

    @mcp.tool(name="detect_tech_stack")
    def technology_analysis() -> str:
        """Detect technologies and their configuration evidence."""
        return detect_tech_stack(config)

    @mcp.tool(name="extract_source")
    def source_extraction(
        file: str,
        start_line: int = 1,
        end_line: int | None = None,
        max_lines: int = 200,
        max_chars: int = 16000,
    ) -> str:
        """Read bounded Python source from the authorized workspace."""
        return extract_source(
            config,
            file=file,
            start_line=start_line,
            end_line=end_line,
            max_lines=max_lines,
            max_chars=max_chars,
        )

    return mcp


def main() -> None:
    """Start the MCP server using stdio transport."""
    config = ToolkitConfig.from_env()
    server = create_server(config)
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
