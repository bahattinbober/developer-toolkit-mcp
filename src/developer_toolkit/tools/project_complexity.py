"""Workspace-wide Python complexity analysis."""

import heapq
import json
import os
import stat
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import (
    resolve_safe_path,
    resolve_workspace,
)
from developer_toolkit.tools.complexity import analyze_functions
from developer_toolkit.tools.project import (
    IGNORED_DIRS,
    SENSITIVE_NAMES,
)


def analyze_project_complexity(
    config: ToolkitConfig,
    top_n: int = 20,
) -> str:
    """Rank Python functions by estimated complexity."""

    if not 1 <= top_n <= 100:
        raise ValueError("top_n must be between 1 and 100.")

    root = resolve_workspace(config.workspace)

    distribution = {
        "low": 0,
        "moderate": 0,
        "high": 0,
        "very_high": 0,
    }

    top_functions = []
    total_functions = 0
    total_complexity = 0
    analyzed_files = 0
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

                functions = analyze_functions(data)

            except (SyntaxError, UnicodeError, RecursionError):
                parse_errors += 1
                continue
            except (OSError, ValueError):
                skipped += 1
                continue

            analyzed_files += 1

            for function in functions:
                total_functions += 1

                score = function["complexity"]
                total_complexity += score
                distribution[function["grade"]] += 1

                item = {
                    "file": path.relative_to(root).as_posix(),
                    **function,
                }

                entry = (
                    score,
                    -total_functions,
                    item,
                )

                if len(top_functions) < top_n:
                    heapq.heappush(top_functions, entry)
                elif entry[:2] > top_functions[0][:2]:
                    heapq.heapreplace(top_functions, entry)

        if truncated:
            break

    ranked = [entry[2] for entry in sorted(top_functions, reverse=True)]

    average = round(total_complexity / total_functions, 2) if total_functions else 0.0

    return json.dumps(
        {
            "workspace": str(root),
            "language": "Python",
            "analyzed_files": analyzed_files,
            "total_functions": total_functions,
            "average_complexity": average,
            "max_complexity": (ranked[0]["complexity"] if ranked else 0),
            "distribution": distribution,
            "top_functions": ranked,
            "scanned_files": scanned,
            "skipped_files": skipped,
            "parse_errors": parse_errors,
            "truncated": truncated,
        },
        indent=2,
    )
