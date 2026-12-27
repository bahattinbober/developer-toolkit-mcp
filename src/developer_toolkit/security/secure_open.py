"""Race-resistant file access within an authorized workspace."""

import os
import stat
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from developer_toolkit.security.paths import (
    WorkspaceAccessError,
    resolve_workspace,
)


@contextmanager
def open_workspace_file(
    workspace: str | Path,
    requested_path: str | Path,
) -> Iterator[int]:
    """Open a regular file beneath a workspace without following symlinks."""

    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise WorkspaceAccessError(
            "Secure file access is not supported on this platform."
        )

    relative = Path(requested_path)

    if (
        relative.is_absolute()
        or not relative.parts
        or ".." in relative.parts
        or "." in relative.parts
    ):
        raise WorkspaceAccessError("Invalid workspace-relative path.")

    root = resolve_workspace(workspace)

    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory_fd = os.open(root, flags)

    try:
        for part in relative.parts[:-1]:
            next_fd = os.open(
                part,
                flags,
                dir_fd=directory_fd,
            )

            os.close(directory_fd)
            directory_fd = next_fd

        file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK

        file_fd = os.open(
            relative.parts[-1],
            file_flags,
            dir_fd=directory_fd,
        )

        try:
            info = os.fstat(file_fd)

            if not stat.S_ISREG(info.st_mode):
                raise WorkspaceAccessError("Expected a regular file.")

            yield file_fd

        finally:
            os.close(file_fd)

    finally:
        os.close(directory_fd)


def read_workspace_bytes(
    workspace: str | Path,
    requested_path: str | Path,
    limit: int,
) -> bytes | None:
    """Read at most ``limit`` bytes of a regular workspace file, race-free.

    Opens with ``open_workspace_file`` (no symlinks in any component, regular
    files only, non-blocking so a FIFO cannot hang the server). Returns None
    if the file is larger than ``limit``.
    """

    with open_workspace_file(workspace, requested_path) as fd:
        if os.fstat(fd).st_size > limit:
            return None

        chunks = []
        remaining = limit + 1

        while remaining > 0:
            chunk = os.read(fd, min(remaining, 1 << 20))

            if not chunk:
                break

            chunks.append(chunk)
            remaining -= len(chunk)

        data = b"".join(chunks)

    return None if len(data) > limit else data
