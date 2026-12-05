"""Shared metrics for candidate-level retrieval evaluation."""

from statistics import mean


def evaluate_retrieval(results, targets, limit=50):
    """Evaluate ranked file and symbol pairs."""

    if not targets:
        raise ValueError("Targets must not be empty.")

    if not 1 <= limit <= 500:
        raise ValueError("Invalid evaluation limit.")

    positions = {}

    for rank, result in enumerate(results[:limit], start=1):
        key = tuple(result)
        positions.setdefault(key, rank)

    ranks = [positions.get(tuple(target)) for target in targets]

    valid = [rank for rank in ranks if rank is not None]

    best = min(valid, default=None)

    return {
        "ranks": ranks,
        "hit_at_1": best == 1,
        "hit_at_5": best is not None and best <= 5,
        "hit_at_10": best is not None and best <= 10,
        "reciprocal_rank": 1 / best if best else 0,
        "recall_at_50": sum(rank is not None and rank <= 50 for rank in ranks)
        / len(targets),
        "recall_at_10": sum(rank is not None and rank <= 10 for rank in ranks)
        / len(targets),
        "all_targets_at_10": all(rank is not None and rank <= 10 for rank in ranks),
        "all_targets_at_50": all(rank is not None and rank <= 50 for rank in ranks),
    }


def summarize_retrieval(rows):
    if not rows:
        raise ValueError("Results must not be empty.")

    metrics = [
        "hit_at_1",
        "hit_at_5",
        "hit_at_10",
        "reciprocal_rank",
        "recall_at_50",
        "recall_at_10",
        "all_targets_at_10",
        "all_targets_at_50",
        "latency_ms",
    ]

    return {
        "cases": len(rows),
        **{metric: round(mean(row[metric] for row in rows), 4) for metric in metrics},
    }
