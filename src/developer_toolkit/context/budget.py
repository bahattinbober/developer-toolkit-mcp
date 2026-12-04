"""Bounded source context packing for coding agents."""

import json
from collections import defaultdict

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.source_extraction import extract_source


def subtract_ranges(
    start: int,
    end: int,
    covered: list[tuple[int, int]],
) -> list[tuple[int, int]]:
    """Return line ranges not already included."""

    remaining = [(start, end)]

    for left, right in sorted(covered):
        updated = []

        for first, last in remaining:
            if right < first or left > last:
                updated.append((first, last))
                continue

            if first < left:
                updated.append((first, left - 1))

            if last > right:
                updated.append((right + 1, last))

        remaining = updated

    return remaining


def pack_context(
    config: ToolkitConfig,
    candidates: list[dict],
    max_chars: int = 24000,
    max_chunks: int = 20,
    max_lines_per_chunk: int = 120,
    max_chars_per_file: int = 8000,
) -> dict:
    """Pack ranked source ranges within a character budget."""

    if not 1 <= max_chars <= 200000:
        raise ValueError("Invalid character budget.")

    if not 1 <= max_chunks <= 100:
        raise ValueError("Invalid chunk limit.")

    if not 1 <= max_lines_per_chunk <= 500:
        raise ValueError("Invalid line limit.")

    if not 1 <= max_chars_per_file <= 100000:
        raise ValueError("Invalid per-file budget.")

    ranked = sorted(
        candidates,
        key=lambda item: (
            -item["score"],
            item["file"],
            item["line"],
        ),
    )

    chunks = []
    covered = defaultdict(list)
    file_usage = defaultdict(int)

    used_chars = 0
    skipped = 0
    errors = 0
    limited = False

    for candidate in ranked:
        if used_chars >= max_chars or len(chunks) >= max_chunks:
            limited = True
            break

        file = candidate["file"]
        start = candidate["line"]
        end = candidate.get("end_line") or start

        ranges = subtract_ranges(
            start,
            end,
            covered[file],
        )

        if not ranges:
            skipped += 1
            continue

        for first, last in ranges:
            remaining = min(
                max_chars - used_chars,
                max_chars_per_file - file_usage[file],
                32000,
            )

            if remaining <= 0:
                limited = True
                break

            if len(chunks) >= max_chunks:
                limited = True
                break

            try:
                result = json.loads(
                    extract_source(
                        config,
                        file=file,
                        start_line=first,
                        end_line=last,
                        max_lines=max_lines_per_chunk,
                        max_chars=remaining,
                    )
                )
            except (
                OSError,
                ValueError,
                SyntaxError,
                LookupError,
            ):
                errors += 1
                continue

            if not result["returned_lines"]:
                skipped += 1
                limited = True
                continue

            content = result["content"]
            size = len(content)

            chunk = {
                "file": file,
                "symbol": candidate.get(
                    "qualified_name",
                    candidate.get("name", ""),
                ),
                "score": candidate["score"],
                "start_line": result["start_line"],
                "end_line": result["end_line"],
                "returned_lines": result["returned_lines"],
                "character_count": size,
                "truncated": result["truncated"],
                "content": content,
            }

            chunks.append(chunk)

            covered[file].append(
                (
                    result["start_line"],
                    result["end_line"],
                )
            )

            used_chars += size
            file_usage[file] += size

            if result["truncated"]:
                limited = True

    return {
        "max_chars": max_chars,
        "used_chars": used_chars,
        "remaining_chars": max_chars - used_chars,
        "budget_utilization": round(used_chars / max_chars * 100, 2),
        "total_chunks": len(chunks),
        "total_files": len({chunk["file"] for chunk in chunks}),
        "total_lines": sum(chunk["returned_lines"] for chunk in chunks),
        "skipped_ranges": skipped,
        "extraction_errors": errors,
        "limited": limited,
        "chunks": chunks,
    }
