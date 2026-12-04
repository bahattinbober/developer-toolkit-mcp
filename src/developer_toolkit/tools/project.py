"""Read-only source code analysis."""

import json
import os
import stat
from collections import defaultdict

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import (
    WorkspaceAccessError,
    resolve_safe_path,
    resolve_workspace,
)

LANGUAGES = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".rs": "Rust",
    ".go": "Go",
    ".java": "Java",
    ".cs": "C#",
    ".cpp": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".php": "PHP",
    ".rb": "Ruby",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".dart": "Dart",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".sh": "Shell",
}

IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "dist",
    "build",
    "target",
    ".next",
    "vendor",
    "coverage",
}

SENSITIVE_NAMES = {
    "secrets.py",
    "credentials.py",
    "private_key.py",
    "local_settings.py",
}


def analyze_project(config: ToolkitConfig) -> str:
    """Analyze source files inside the configured workspace."""
    root = resolve_workspace(config.workspace)

    languages = defaultdict(
        lambda: {"files": 0, "lines": 0, "bytes": 0}
    )

    scanned = 0
    skipped = 0
    truncated = False

    for directory, dirs, files in os.walk(
        root, followlinks=False
    ):
        from pathlib import Path

        current = Path(directory)

        dirs[:] = sorted(
            name for name in dirs
            if name not in IGNORED_DIRS
            and not name.startswith(".")
            and not (current / name).is_symlink()
        )

        for name in sorted(files):
            if scanned >= config.max_files:
                truncated = True
                break

            scanned += 1
            path = current / name

            if (
                name.startswith(".")
                or name.lower() in SENSITIVE_NAMES
                or path.is_symlink()
            ):
                skipped += 1
                continue

            language = LANGUAGES.get(path.suffix.lower())

            if language is None:
                skipped += 1
                continue

            try:
                safe_path = resolve_safe_path(root, path)
                info = safe_path.stat()

                if not stat.S_ISREG(info.st_mode):
                    skipped += 1
                    continue

                if info.st_size > config.max_file_size:
                    skipped += 1
                    continue

                with safe_path.open("rb") as handle:
                    data = handle.read(config.max_file_size + 1)

                if (
                    len(data) > config.max_file_size
                    or b"\x00" in data
                ):
                    skipped += 1
                    continue

                text = data.decode("utf-8", errors="replace")
                lines = len(text.splitlines())

            except (OSError, ValueError, WorkspaceAccessError):
                skipped += 1
                continue

            entry = languages[language]
            entry["files"] += 1
            entry["lines"] += lines
            entry["bytes"] += len(data)

        if truncated:
            break

    return json.dumps(
        {
            "workspace": str(root),
            "languages": dict(sorted(languages.items())),
            "total_files": sum(
                item["files"] for item in languages.values()
            ),
            "total_lines": sum(
                item["lines"] for item in languages.values()
            ),
            "total_bytes": sum(
                item["bytes"] for item in languages.values()
            ),
            "scanned_files": scanned,
            "skipped_files": skipped,
            "truncated": truncated,
        },
        indent=2,
    )
