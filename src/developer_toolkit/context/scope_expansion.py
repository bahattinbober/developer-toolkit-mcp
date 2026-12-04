"""Expand candidates with their enclosing lexical scopes."""

import os
from collections import defaultdict

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.secure_open import open_workspace_file
from developer_toolkit.tools.symbols import extract_symbols


def expand_scopes(
    config: ToolkitConfig,
    candidates: list[dict],
    max_seeds: int = 5,
    max_parents: int = 2,
) -> dict:
    """Find enclosing scopes for highly ranked symbols."""

    if not 1 <= max_seeds <= 20:
        raise ValueError("Invalid seed limit.")

    if not 1 <= max_parents <= 5:
        raise ValueError("Invalid parent limit.")

    if config.max_file_size < 1:
        raise ValueError("Invalid file size limit.")

    ranked = sorted(
        candidates,
        key=lambda item: (
            -item["score"],
            item["file"],
            item["line"],
        ),
    )

    grouped = defaultdict(list)

    for candidate in ranked[:max_seeds]:
        if candidate.get("parent"):
            grouped[candidate["file"]].append(candidate)

    existing = {(item["file"], item["line"]) for item in candidates}

    expanded = {}
    errors = 0

    for file, seeds in sorted(grouped.items()):
        try:
            with open_workspace_file(config.workspace, file) as fd:
                if os.fstat(fd).st_size > config.max_file_size:
                    errors += 1
                    continue

                with os.fdopen(fd, "rb", closefd=False) as handle:
                    data = handle.read(config.max_file_size + 1)

            if len(data) > config.max_file_size or b"\x00" in data:
                errors += 1
                continue

            symbols = extract_symbols(data)

        except (
            OSError,
            ValueError,
            SyntaxError,
            UnicodeError,
            RecursionError,
        ):
            errors += 1
            continue

        for seed in seeds:
            parent = seed.get("parent")
            child_line = seed["line"]

            for depth in range(1, max_parents + 1):
                if not parent:
                    break

                matches = [
                    symbol
                    for symbol in symbols
                    if symbol["qualified_name"] == parent
                    and symbol["line"] < child_line <= symbol["end_line"]
                ]

                if not matches:
                    break

                symbol = max(
                    matches,
                    key=lambda item: item["line"],
                )

                key = (file, symbol["line"])

                score = max(
                    1,
                    int(seed["score"] * 0.9 / depth),
                )

                if key not in existing:
                    previous = expanded.get(key)

                    if previous is None or score > previous["score"]:
                        expanded[key] = {
                            "file": file,
                            **symbol,
                            "score": score,
                            "reasons": [
                                "lexical_parent",
                                f"scope_depth:{depth}",
                            ],
                        }

                parent = symbol.get("parent")
                child_line = symbol["line"]

    results = sorted(
        expanded.values(),
        key=lambda item: (
            -item["score"],
            item["file"],
            item["line"],
        ),
    )

    return {
        "total_expanded": len(results),
        "extraction_errors": errors,
        "candidates": results,
    }
