"""Experimental evidence availability report (Stage 30.3.12).

Describes what retrieval selected and what it left out, with bounded
metadata. It never states that the selected evidence is sufficient, and the
similarity values are raw cosine similarities, not confidences.
"""

import time
from datetime import UTC, datetime

from developer_toolkit.context.budget import subtract_ranges

REPORT_VERSION = "availability/1"
MAX_OMITTED_LIMIT = 25
_MAX_NAME = 160

SIMILARITY_NOTE = (
    "similarity is the raw cosine between the query and the best-matching "
    "embedding input of a symbol; it is not calibrated and is not a "
    "confidence or probability of relevance"
)
REPORT_NOTICE = (
    "This report lists what retrieval selected and omitted. It does not "
    "establish that the selected code is sufficient or correct."
)


def _name(candidate: dict) -> str:
    name = candidate.get("qualified_name") or candidate.get("name") or ""
    return name[:_MAX_NAME]


def _similarity(candidate: dict) -> float | None:
    value = candidate.get("semantic_score")
    return round(float(value), 4) if value is not None else None


def _lines(candidate: dict) -> list[int]:
    start = candidate["line"]
    return [start, candidate.get("end_line") or start]


def build_availability_report(
    package: dict,
    candidates: list[dict],
    *,
    method: str,
    max_chunks: int,
    index_info: dict | None = None,
    max_omitted: int = 10,
    now: float | None = None,
) -> dict:
    """Summarize selected and omitted ranked candidates for one package."""

    if not 0 <= max_omitted <= MAX_OMITTED_LIMIT:
        raise ValueError("Invalid omitted-candidate limit.")

    by_rank = {c["rank"]: c for c in candidates if c.get("rank") is not None}

    selected = []
    packed_ranks = set()
    covered: dict[str, list[tuple[int, int]]] = {}

    for chunk in package["chunks"]:
        rank = chunk.get("candidate_rank")
        source = by_rank.get(rank) if rank is not None else None
        packed_ranks.add(rank)
        covered.setdefault(chunk["file"], []).append(
            (chunk["start_line"], chunk["end_line"])
        )

        entry = {
            "file": chunk["file"],
            "symbol": chunk["symbol"][:_MAX_NAME],
            "lines": [chunk["start_line"], chunk["end_line"]],
            # None: added by scope expansion, not by the ranker.
            "rank": rank,
            "similarity": _similarity(source) if source else None,
            "truncated": chunk["truncated"],
        }

        if chunk.get("partial_symbol"):
            entry["symbol_lines"] = chunk["symbol_lines"]

        selected.append(entry)

    omitted = []

    for candidate in sorted(by_rank.values(), key=lambda c: c["rank"]):
        if candidate["rank"] in packed_ranks:
            continue

        first, last = _lines(candidate)

        if not subtract_ranges(first, last, covered.get(candidate["file"], [])):
            continue  # fully contained in packed chunks

        omitted.append(candidate)

    limits = {
        "limited": package["limited"],
        "remaining_chars": package["remaining_chars"],
        "chunk_limit_reached": package["total_chunks"] >= max_chunks,
        "truncated_chunks": sum(1 for c in package["chunks"] if c["truncated"]),
        "skipped_ranges": package["skipped_ranges"],
        "empty_ranges": package.get("empty_ranges", 0),
        "extraction_errors": package["extraction_errors"],
        "ranked_candidates": len(by_rank),
    }

    index: dict = {"method": method}

    if index_info is not None:
        built_at = index_info.get("built_at")
        current = time.time() if now is None else now
        index.update(
            {
                "representation": index_info.get("representation"),
                "generation": index_info.get("generation"),
                "built_at": (
                    datetime.fromtimestamp(built_at, UTC).isoformat(timespec="seconds")
                    if built_at
                    else None
                ),
                "age_seconds": round(current - built_at) if built_at else None,
                "freshness": (
                    "files changed after built_at are not reflected until "
                    "the index is refreshed"
                ),
            }
        )

    report = {
        "version": REPORT_VERSION,
        "selected": selected,
        "omitted": [
            {
                "file": c["file"],
                "symbol": _name(c),
                "lines": _lines(c),
                "rank": c["rank"],
                "similarity": _similarity(c),
            }
            for c in omitted[:max_omitted]
        ],
        "omitted_total": len(omitted),
        "limits": limits,
        "index": index,
        "notice": REPORT_NOTICE,
    }

    if any(c.get("semantic_score") is not None for c in by_rank.values()):
        report["similarity_note"] = SIMILARITY_NOTE

    return report
