"""Select relevant Python symbols in a single workspace scan."""

import heapq
import os
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.task_analyzer import (
    TaskAnalysis,
    split_identifier,
)
from developer_toolkit.security.paths import resolve_workspace
from developer_toolkit.security.secure_open import open_workspace_file
from developer_toolkit.tools.project import IGNORED_DIRS, SENSITIVE_NAMES
from developer_toolkit.tools.symbols import extract_symbols


def match_symbol(symbol, file, analysis):
    """Return preliminary relevance score and matching evidence."""

    name = symbol["name"].casefold()
    qualified = symbol["qualified_name"].casefold()

    parts = {part.casefold() for part in split_identifier(symbol["qualified_name"])}

    score = 0
    reasons = []

    if file in analysis.file_paths:
        score += 100
        reasons.append("explicit_file")

    for identifier in analysis.identifiers:
        term = identifier.casefold()

        if term == qualified:
            score += 80
            reasons.append(f"qualified:{identifier}")
        elif term == name:
            score += 60
            reasons.append(f"identifier:{identifier}")

    for keyword in analysis.keywords:
        term = keyword.casefold()

        if term == name:
            score += 20
            reasons.append(f"name:{keyword}")
        elif term in parts:
            score += 10
            reasons.append(f"keyword:{keyword}")

    return score, reasons


def select_candidates(
    config: ToolkitConfig,
    analysis: TaskAnalysis,
    limit: int = 100,
) -> dict:
    """Find bounded symbol candidates without repeated scans."""

    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")

    if config.max_file_size < 1 or config.max_files < 1:
        raise ValueError("Invalid workspace scan limits.")

    root = resolve_workspace(config.workspace)

    candidates = []
    scanned = 0
    analyzed = 0
    skipped = 0
    parse_errors = 0
    total_matches = 0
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

            relative = path.relative_to(root).as_posix()

            try:
                with open_workspace_file(root, relative) as fd:
                    info = os.fstat(fd)

                    if info.st_size > config.max_file_size:
                        skipped += 1
                        continue

                    with os.fdopen(fd, "rb", closefd=False) as handle:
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
                score, reasons = match_symbol(symbol, relative, analysis)

                if score <= 0:
                    continue

                total_matches += 1

                candidate = {
                    "file": relative,
                    **symbol,
                    "score": score,
                    "reasons": reasons,
                }

                entry = (
                    score,
                    -total_matches,
                    candidate,
                )

                if len(candidates) < limit:
                    heapq.heappush(candidates, entry)
                elif entry[:2] > candidates[0][:2]:
                    heapq.heapreplace(candidates, entry)

        if truncated:
            break

    results = [
        entry[2]
        for entry in sorted(
            candidates,
            key=lambda entry: entry[:2],
            reverse=True,
        )
    ]

    return {
        "workspace": str(root),
        "task": analysis.task,
        "total_matches": total_matches,
        "returned_candidates": len(results),
        "results_limited": total_matches > len(results),
        "candidates": results,
        "scanned_files": scanned,
        "analyzed_files": analyzed,
        "skipped_files": skipped,
        "parse_errors": parse_errors,
        "truncated": truncated,
    }
