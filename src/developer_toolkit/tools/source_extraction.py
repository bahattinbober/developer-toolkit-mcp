"""Bounded source extraction from authorized workspaces."""

import json

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import resolve_workspace
from developer_toolkit.tools.source_scope import (
    read_source_text,
    validate_source_path,
)


def extract_source(
    config: ToolkitConfig,
    file: str,
    start_line: int = 1,
    end_line: int | None = None,
    max_lines: int = 200,
    max_chars: int = 16000,
) -> str:
    """Extract a bounded range of Python source lines."""

    if start_line < 1:
        raise ValueError("start_line must be positive.")

    if end_line is not None and end_line < start_line:
        raise ValueError("Invalid line range.")

    if not 1 <= max_lines <= 500:
        raise ValueError("max_lines must be between 1 and 500.")

    if not 1 <= max_chars <= 32000:
        raise ValueError("max_chars must be between 1 and 32000.")

    root = resolve_workspace(config.workspace)
    requested = validate_source_path(file)

    source, _ = read_source_text(root, requested, config.max_file_size)

    lines = source.splitlines()

    total_lines = len(lines)

    if total_lines and start_line > total_lines:
        raise ValueError("start_line exceeds file length.")

    requested_end = end_line if end_line is not None else total_lines

    available_end = min(requested_end, total_lines)

    bounded_end = min(
        available_end,
        start_line + max_lines - 1,
    )

    selected = []
    char_count = 0
    character_limited = False

    for line in lines[start_line - 1 : bounded_end]:
        required = len(line) + bool(selected)

        if char_count + required > max_chars:
            character_limited = True
            break

        selected.append(line)
        char_count += required

    content = "\n".join(selected)

    actual_end = start_line + len(selected) - 1 if selected else None

    return json.dumps(
        {
            "file": requested.as_posix(),
            "language": "Python",
            "total_file_lines": total_lines,
            "start_line": start_line,
            "end_line": actual_end,
            "returned_lines": len(selected),
            "character_count": len(content),
            "line_limited": bounded_end < available_end,
            "character_limited": character_limited,
            "truncated": (bounded_end < available_end or character_limited),
            "content": content,
        },
        indent=2,
        ensure_ascii=False,
    )
