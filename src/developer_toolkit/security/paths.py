"""Workspace path validation and access restrictions."""

from pathlib import Path


class WorkspaceAccessError(ValueError):
    """Raised when a path violates workspace restrictions."""


def resolve_workspace(root: str | Path) -> Path:
    """Resolve and validate an authorized workspace directory."""
    workspace = Path(root).expanduser().resolve(strict=True)

    if not workspace.is_dir():
        raise WorkspaceAccessError("Workspace must be a directory.")

    return workspace


def resolve_safe_path(
    workspace: Path,
    requested_path: str | Path,
) -> Path:
    """Resolve a path without allowing access outside the workspace."""
    root = resolve_workspace(workspace)
    target = (root / requested_path).resolve()

    if not target.is_relative_to(root):
        raise WorkspaceAccessError(
            "Access outside the authorized workspace is denied."
        )

    return target
