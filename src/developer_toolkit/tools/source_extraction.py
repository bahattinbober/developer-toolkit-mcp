"""Bounded source extraction from authorized workspaces."""

import errno
import io
import json
import os
import tokenize
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import resolve_workspace
from developer_toolkit.security.secure_open import open_workspace_file
from developer_toolkit.tools.project import (
    IGNORED_DIRS,
    SENSITIVE_NAMES,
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
    requested = Path(file)

    if requested.is_absolute() or ".." in requested.parts:
        raise ValueError("A workspace-relative path is required.")

    if any(part.startswith(".") or part in IGNORED_DIRS for part in requested.parts):
        raise ValueError("Access to ignored paths is denied.")

    if requested.name.lower() in SENSITIVE_NAMES:
        raise ValueError("Access to sensitive files is denied.")

    if requested.suffix != ".py":
        raise ValueError("Only Python source files are supported.")

    data_buffer = bytearray()

    try:
        with open_workspace_file(root, requested) as file_fd:
            info = os.fstat(file_fd)

            if info.st_size > config.max_file_size:
                raise ValueError("Source file exceeds size limit.")

            while len(data_buffer) <= config.max_file_size:
                remaining = config.max_file_size + 1 - len(data_buffer)

                if remaining <= 0:
                    break

                chunk = os.read(file_fd, min(65536, remaining))

                if not chunk:
                    break

                data_buffer.extend(chunk)

    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ValueError("Symbolic links are not supported.") from exc
        raise

    data = bytes(data_buffer)

    if len(data) > config.max_file_size:
        raise ValueError("Source file exceeds size limit.")

    if b"\x00" in data:
        raise ValueError("Binary files are not supported.")

    encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)

    lines = data.decode(encoding).splitlines()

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
