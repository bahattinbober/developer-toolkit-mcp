"""Workspace-wide Python symbol search."""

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
from developer_toolkit.tools.symbols import extract_symbols


def search_symbols(
    config: ToolkitConfig,
    query: str,
    kind: str = "all",
    exact: bool = False,
    case_sensitive: bool = False,
    limit: int = 50,
) -> str:
    """Search Python symbols inside the authorized workspace."""

    if not query.strip():
        raise ValueError("Search query must not be empty.")

    if len(query) > 256:
        raise ValueError("Search query is too long.")

    if kind not in {"all", "function", "class", "method"}:
        raise ValueError("Invalid symbol kind.")

    if not 1 <= limit <= 200:
        raise ValueError("limit must be between 1 and 200.")

    root = resolve_workspace(config.workspace)

    needle = query if case_sensitive else query.casefold()

    results = []
    total_matches = 0
    scanned = 0
    analyzed = 0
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

                symbols = extract_symbols(data)

            except (SyntaxError, UnicodeError, RecursionError):
                parse_errors += 1
                continue
            except (OSError, ValueError):
                skipped += 1
                continue

            analyzed += 1

            for symbol in symbols:
                if kind != "all" and symbol["kind"] != kind:
                    continue

                candidates = [
                    symbol["name"],
                    symbol["qualified_name"],
                ]

                if not case_sensitive:
                    candidates = [value.casefold() for value in candidates]

                if exact:
                    matched = needle in candidates
                else:
                    matched = any(needle in value for value in candidates)

                if not matched:
                    continue

                total_matches += 1

                if len(results) < limit:
                    results.append(
                        {
                            "file": path.relative_to(root).as_posix(),
                            **symbol,
                        }
                    )

        if truncated:
            break

    return json.dumps(
        {
            "workspace": str(root),
            "query": query,
            "kind": kind,
            "exact": exact,
            "case_sensitive": case_sensitive,
            "total_matches": total_matches,
            "returned_matches": len(results),
            "results_limited": total_matches > len(results),
            "results": results,
            "scanned_files": scanned,
            "analyzed_files": analyzed,
            "skipped_files": skipped,
            "parse_errors": parse_errors,
            "truncated": truncated,
        },
        indent=2,
    )
