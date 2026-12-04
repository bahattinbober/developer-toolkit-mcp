"""Configuration for the developer toolkit."""

import os
from dataclasses import dataclass
from pathlib import Path

from developer_toolkit.security.paths import resolve_workspace


@dataclass(frozen=True)
class ToolkitConfig:
    """Immutable toolkit runtime configuration."""

    workspace: Path
    max_file_size: int = 2 * 1024 * 1024
    max_files: int = 20000

    @classmethod
    def from_env(cls) -> "ToolkitConfig":
        workspace = os.environ.get("DEVTOOLKIT_WORKSPACE")

        if not workspace:
            raise ValueError(
                "DEVTOOLKIT_WORKSPACE must be configured."
            )

        return cls(
            workspace=resolve_workspace(workspace)
        )
