"""Weighted reciprocal rank fusion for retrieval results."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

SymbolKey = tuple[str, str]


@dataclass(frozen=True)
class FusionHit:
    file: str
    qualified_name: str
    score: float
    ranks: dict[str, int]


def reciprocal_rank_fusion(
    rankings: Mapping[str, Sequence[SymbolKey]],
    *,
    weights: Mapping[str, float] | None = None,
    k: int = 60,
    limit: int = 50,
) -> list[FusionHit]:
    """Combine ranked symbol lists using weighted RRF."""

    if not 1 <= k <= 10000:
        raise ValueError("k must be between 1 and 10000.")

    if not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")

    weights = dict(weights or {})

    if weights.keys() - rankings.keys():
        raise ValueError("Unknown ranking weight.")

    for weight in weights.values():
        if not math.isfinite(weight) or weight < 0:
            raise ValueError("Weights must be finite and non-negative.")

    contributions: dict[SymbolKey, dict[str, float]] = {}

    positions: dict[SymbolKey, dict[str, int]] = {}

    for method, ranking in rankings.items():
        weight = weights.get(method, 1.0)

        if weight == 0:
            continue

        seen: set[SymbolKey] = set()

        for rank, key in enumerate(ranking, start=1):
            if (
                not isinstance(key, tuple)
                or len(key) != 2
                or not all(isinstance(value, str) and value for value in key)
            ):
                raise ValueError("Invalid symbol key.")

            if key in seen:
                continue

            seen.add(key)

            contributions.setdefault(key, {})[method] = weight / (k + rank)

            positions.setdefault(key, {})[method] = rank

    hits = [
        FusionHit(
            file=key[0],
            qualified_name=key[1],
            score=math.fsum(scores.values()),
            ranks=dict(sorted(positions[key].items())),
        )
        for key, scores in contributions.items()
    ]

    hits.sort(
        key=lambda hit: (
            -hit.score,
            min(hit.ranks.values()),
            hit.file,
            hit.qualified_name,
        )
    )

    return hits[:limit]
