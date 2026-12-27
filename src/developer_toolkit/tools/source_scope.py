"""Shared eligibility rules and bounded reads for authorized Python source."""

import errno
import io
import os
import tokenize
from pathlib import Path, PurePath

from developer_toolkit.security.secure_open import open_workspace_file
from developer_toolkit.tools.project import IGNORED_DIRS, SENSITIVE_NAMES

SOURCE_SUFFIX = ".py"


class SourceSkipped(ValueError):
    """A source file is outside the readable scope for a specific reason."""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason


def is_sensitive_name(name: str) -> bool:
    """Return whether a file name is excluded as sensitive (case-insensitive)."""
    return name.lower() in SENSITIVE_NAMES


def is_excluded_directory(name: str) -> bool:
    """Return whether a directory name is hidden or ignored."""
    return name.startswith(".") or name in IGNORED_DIRS


def is_source_file_name(name: str) -> bool:
    """Return whether a file name is an eligible Python source file name."""
    return (
        not name.startswith(".")
        and name.endswith(SOURCE_SUFFIX)
        and not is_sensitive_name(name)
    )


def validate_source_path(file: str | PurePath) -> Path:
    """Validate a workspace-relative Python source path without touching disk."""
    requested = Path(file)

    if requested.is_absolute() or ".." in requested.parts:
        raise ValueError("A workspace-relative path is required.")

    if any(is_excluded_directory(part) for part in requested.parts):
        raise ValueError("Access to ignored paths is denied.")

    if is_sensitive_name(requested.name):
        raise ValueError("Access to sensitive files is denied.")

    if requested.suffix != SOURCE_SUFFIX:
        raise ValueError("Only Python source files are supported.")

    return requested


def read_source_text(
    root: Path,
    relative: str | PurePath,
    max_file_size: int,
) -> tuple[str, int]:
    """Read and decode one source file securely and within a size limit.

    Returns the decoded text and the number of bytes read.
    Raises SourceSkipped for oversized, binary, undecodable files or links.
    """
    data = bytearray()

    try:
        with open_workspace_file(root, relative) as file_fd:
            if os.fstat(file_fd).st_size > max_file_size:
                raise SourceSkipped("too_large", "Source file exceeds size limit.")

            while len(data) <= max_file_size:
                chunk = os.read(file_fd, min(65536, max_file_size + 1 - len(data)))

                if not chunk:
                    break

                data.extend(chunk)

    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise SourceSkipped("symlink", "Symbolic links are not supported.") from exc
        raise

    if len(data) > max_file_size:
        raise SourceSkipped("too_large", "Source file exceeds size limit.")

    raw = bytes(data)

    if b"\x00" in raw:
        raise SourceSkipped("binary", "Binary files are not supported.")

    try:
        encoding, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
        text = raw.decode(encoding)
    except (SyntaxError, UnicodeError, LookupError) as exc:
        raise SourceSkipped(
            "decode_error", "Source file could not be decoded."
        ) from exc

    return text, len(raw)
