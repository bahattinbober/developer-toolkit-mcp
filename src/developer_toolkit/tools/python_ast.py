"""Static Python source structure analysis."""

import ast
import json
import os
import stat
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import (
    resolve_safe_path,
    resolve_workspace,
)
from developer_toolkit.tools.project import (
    IGNORED_DIRS,
    SENSITIVE_NAMES,
)


def analyze_python_structure(config: ToolkitConfig) -> str:
    """Analyze Python syntax without executing source code."""

    root = resolve_workspace(config.workspace)

    totals = {
        "files": 0,
        "functions": 0,
        "async_functions": 0,
        "classes": 0,
        "import_statements": 0,
    }

    scanned = 0
    skipped = 0
    parse_errors = 0
    truncated = False

    for directory, dirs, files in os.walk(root, followlinks=False):
        current = Path(directory)

        dirs[:] = sorted(
            name
            for name in dirs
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
                path.suffix != ".py"
                or name.startswith(".")
                or name.lower() in SENSITIVE_NAMES
                or path.is_symlink()
            ):
                skipped += 1
                continue

            try:
                safe_path = resolve_safe_path(root, path)
                info = safe_path.stat()

                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size > config.max_file_size
                ):
                    skipped += 1
                    continue

                with safe_path.open("rb") as handle:
                    data = handle.read(config.max_file_size + 1)

                if len(data) > config.max_file_size or b"\x00" in data:
                    skipped += 1
                    continue

                tree = ast.parse(data)

                counts = {
                    "functions": 0,
                    "async_functions": 0,
                    "classes": 0,
                    "import_statements": 0,
                }

                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef):
                        counts["functions"] += 1
                    elif isinstance(node, ast.AsyncFunctionDef):
                        counts["async_functions"] += 1
                    elif isinstance(node, ast.ClassDef):
                        counts["classes"] += 1
                    elif isinstance(node, (ast.Import, ast.ImportFrom)):
                        counts["import_statements"] += 1

            except (SyntaxError, UnicodeError, RecursionError):
                parse_errors += 1
                continue
            except (OSError, ValueError):
                skipped += 1
                continue

            totals["files"] += 1

            for key, value in counts.items():
                totals[key] += value

        if truncated:
            break

    return json.dumps(
        {
            "workspace": str(root),
            "language": "Python",
            "totals": totals,
            "scanned_files": scanned,
            "skipped_files": skipped,
            "parse_errors": parse_errors,
            "truncated": truncated,
        },
        indent=2,
    )
