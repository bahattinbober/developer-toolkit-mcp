"""Bounded source context packing for coding agents."""

import json
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass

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


@dataclass(frozen=True)
class DiversityConfig:
    """Experimental redundancy penalties, in rank positions (Stage 30.3.11).

    A candidate's effective position is its position in the relevance order
    plus ``file_penalty`` per chunk already packed from its file, plus
    ``family_penalty`` per chunk already packed from its top-level symbol
    family, plus ``residue_penalty`` times the fraction of its range already
    packed. Only positions are used, never raw scores, so the order does not
    depend on how a ranker scales its scores. There is no per-file quota: a
    highly ranked candidate from an already used file still wins against a
    much lower ranked one.
    """

    file_penalty: float = 3.0
    family_penalty: float = 3.0
    residue_penalty: float = 10.0

    def __post_init__(self):
        for value in (self.file_penalty, self.family_penalty, self.residue_penalty):
            if not 0 <= value <= 1000:
                raise ValueError("Invalid diversity penalty.")


PACKING_STRATEGIES = ("rank", "diverse")


def _family(candidate: dict) -> tuple[str, str]:
    name = candidate.get("qualified_name") or candidate.get("name") or ""
    return candidate["file"], name.split(".", 1)[0]


def _candidate_range(candidate: dict, match_windows: bool) -> tuple[int, int, bool]:
    start = candidate["line"]
    end = candidate.get("end_line") or start

    if match_windows and candidate.get("match_start_line"):
        first = candidate["match_start_line"]
        last = candidate.get("match_end_line") or first

        if start <= first <= last <= end:
            return first, last, (first, last) != (start, end)

    return start, end, False


def _covered_fraction(first: int, last: int, covered: list[tuple[int, int]]) -> float:
    total = last - first + 1
    open_lines = sum(b - a + 1 for a, b in subtract_ranges(first, last, covered))
    return 1 - open_lines / total


def _diverse_order(
    ranked: list[dict],
    diversity: DiversityConfig,
    covered: dict,
    file_chunks: dict,
    family_chunks: dict,
    match_windows: bool,
) -> Iterator[dict]:
    """Yield candidates by effective position; reads the live packing state."""

    pending = list(enumerate(ranked))

    def effective(item: tuple[int, dict]) -> tuple[float, int]:
        position, candidate = item
        first, last, _ = _candidate_range(candidate, match_windows)
        value = (
            position
            + diversity.file_penalty * file_chunks[candidate["file"]]
            + diversity.family_penalty * family_chunks[_family(candidate)]
            + diversity.residue_penalty
            * _covered_fraction(first, last, covered[candidate["file"]])
        )
        return value, position

    while pending:
        best = min(pending, key=effective)
        pending.remove(best)
        yield best[1]


def pack_context(
    config: ToolkitConfig,
    candidates: list[dict],
    max_chars: int = 24000,
    max_chunks: int = 20,
    max_lines_per_chunk: int = 120,
    max_chars_per_file: int = 8000,
    *,
    match_windows: bool = False,
    strategy: str = "rank",
    diversity: DiversityConfig | None = None,
) -> dict:
    """Pack ranked source ranges within a character budget.

    Experimental options (defaults keep the production behaviour):
    ``match_windows`` extracts a candidate's matched window
    (``match_start_line``/``match_end_line``, window-mode retrieval) instead
    of starting at the symbol head; ``strategy="diverse"`` orders candidates
    with :class:`DiversityConfig` redundancy penalties.
    """

    if not 1 <= max_chars <= 200000:
        raise ValueError("Invalid character budget.")

    if not 1 <= max_chunks <= 100:
        raise ValueError("Invalid chunk limit.")

    if not 1 <= max_lines_per_chunk <= 500:
        raise ValueError("Invalid line limit.")

    if not 1 <= max_chars_per_file <= 100000:
        raise ValueError("Invalid per-file budget.")

    if strategy not in PACKING_STRATEGIES:
        raise ValueError("Unknown packing strategy.")

    if diversity is not None and strategy != "diverse":
        raise ValueError("Diversity settings require the diverse strategy.")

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
    file_chunks: dict = defaultdict(int)
    family_chunks: dict = defaultdict(int)

    used_chars = 0
    skipped = 0
    empty_ranges = 0
    errors = 0
    limited = False

    order: Iterator[dict] | list[dict] = ranked

    if strategy == "diverse":
        order = _diverse_order(
            ranked,
            diversity or DiversityConfig(),
            covered,
            file_chunks,
            family_chunks,
            match_windows,
        )

    for candidate in order:
        if used_chars >= max_chars or len(chunks) >= max_chunks:
            limited = True
            break

        file = candidate["file"]
        start, end, partial_symbol = _candidate_range(candidate, match_windows)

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

            if not content.strip():
                # Whitespace-only residue (e.g. blank lines left between
                # members already packed): no source to show, so it must not
                # spend a chunk slot, characters or line coverage.
                empty_ranges += 1
                continue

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
                "candidate_rank": candidate.get("rank"),
            }

            if partial_symbol:
                # The matched window is only part of the symbol.
                chunk["partial_symbol"] = True
                chunk["symbol_lines"] = [
                    candidate["line"],
                    candidate.get("end_line") or candidate["line"],
                ]

            chunks.append(chunk)
            file_chunks[file] += 1
            family_chunks[_family(candidate)] += 1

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
        "empty_ranges": empty_ranges,
        "extraction_errors": errors,
        "limited": limited,
        "chunks": chunks,
    }
