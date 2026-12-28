import hashlib
import json
import os
import platform
import uuid

from datetime import datetime
from pathlib import Path
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("Developer Toolkit")


@mcp.tool()
def generate_uuid() -> str:
    """Generate a unique UUID verification code."""
    return str(uuid.uuid4())


@mcp.tool()
def calculate_hash(text: str) -> str:
    """Calculate the SHA-256 hash of the supplied text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@mcp.tool()
def get_current_datetime() -> str:
    """Return the actual current system date and time."""
    return datetime.now().astimezone().isoformat()


@mcp.tool()
def get_system_info() -> str:
    """Return local operating system and CPU information."""
    return json.dumps({
        "hostname": platform.node(),
        "os": platform.system(),
        "kernel": platform.release(),
        "architecture": platform.machine(),
        "logical_cpu_count": os.cpu_count(),
        "python_version": platform.python_version()
    }, indent=2)


@mcp.tool()
def get_project_stats() -> str:
    """Count source files and lines in the OpenJarvis source directory."""
    root = Path.home() / "AI" / "OpenJarvis" / "src"

    extensions = {".py", ".rs", ".ts", ".tsx", ".js"}
    stats = {}

    for path in root.rglob("*"):
        if path.is_symlink() or not path.is_file():
            continue

        if path.suffix not in extensions:
            continue

        try:
            lines = len(
                path.read_text(
                    encoding="utf-8",
                    errors="replace"
                ).splitlines()
            )
        except OSError:
            continue

        entry = stats.setdefault(
            path.suffix,
            {"files": 0, "lines": 0}
        )

        entry["files"] += 1
        entry["lines"] += lines

    return json.dumps({
        "directory": str(root),
        "languages": stats,
        "total_files": sum(
            v["files"] for v in stats.values()
        ),
        "total_lines": sum(
            v["lines"] for v in stats.values()
        )
    }, indent=2)


if __name__ == "__main__":
    mcp.run(transport="stdio")
