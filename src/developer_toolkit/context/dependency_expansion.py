"""Bounded structural expansion of context candidates."""

from collections import deque


def build_reverse_graph(adjacency: dict) -> dict:
    """Build reverse import relationships."""

    reverse = {module: set() for module in adjacency}

    for module, dependencies in adjacency.items():
        for dependency in dependencies:
            reverse.setdefault(dependency, set()).add(module)

    return {
        module: sorted(dependents) for module, dependents in sorted(reverse.items())
    }


def walk_relationships(
    adjacency: dict,
    target: str,
    max_depth: int,
) -> dict[str, int]:
    """Find shortest distances without revisiting modules."""

    distances = {target: 0}
    queue = deque([target])

    while queue:
        current = queue.popleft()
        depth = distances[current]

        if depth >= max_depth:
            continue

        for neighbor in sorted(adjacency.get(current, [])):
            if neighbor in distances:
                continue

            distances[neighbor] = depth + 1
            queue.append(neighbor)

    distances.pop(target)

    return distances


def expand_dependencies(
    graph: dict,
    candidates: list[dict],
    max_depth: int = 1,
    max_seeds: int = 5,
    limit: int = 20,
    include_dependents: bool = True,
) -> dict:
    """Expand ranked candidates through static import relationships."""

    if not 1 <= max_depth <= 3:
        raise ValueError("max_depth must be between 1 and 3.")

    if not 1 <= max_seeds <= 20:
        raise ValueError("max_seeds must be between 1 and 20.")

    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100.")

    modules = graph["modules"]
    adjacency = graph["adjacency"]

    by_path = {path: module for module, path in modules.items()}

    reverse = build_reverse_graph(adjacency) if include_dependents else {}

    seeds = {}
    unmapped_files = set()

    ranked = sorted(
        candidates,
        key=lambda item: (
            -item["score"],
            item["file"],
            item.get("line", 0),
        ),
    )

    for candidate in ranked:
        module = by_path.get(candidate["file"])

        if module is None:
            unmapped_files.add(candidate["file"])
            continue

        if module in seeds:
            continue

        seeds[module] = candidate["score"]

        if len(seeds) >= max_seeds:
            break

    expanded = {}

    for seed, seed_score in seeds.items():
        directions = [
            ("dependency", adjacency, 0.45),
        ]

        if include_dependents:
            directions.append(("dependent", reverse, 0.30))

        for relationship, edges, weight in directions:
            distances = walk_relationships(
                edges,
                seed,
                max_depth,
            )

            for module, distance in distances.items():
                if module in seeds or module not in modules:
                    continue

                score = max(
                    1,
                    int(seed_score * weight / distance),
                )

                evidence = {
                    "seed": seed,
                    "relationship": relationship,
                    "distance": distance,
                }

                if module not in expanded:
                    expanded[module] = {
                        "module": module,
                        "file": modules[module],
                        "score": score,
                        "distance": distance,
                        "relationships": [evidence],
                    }
                    continue

                item = expanded[module]

                item["score"] = max(item["score"], score)
                item["distance"] = min(item["distance"], distance)

                item["relationships"].append(evidence)

    results = sorted(
        expanded.values(),
        key=lambda item: (
            -item["score"],
            item["distance"],
            item["module"],
        ),
    )

    return {
        "seed_modules": [
            {
                "module": module,
                "file": modules[module],
                "score": score,
            }
            for module, score in seeds.items()
        ],
        "unmapped_files": sorted(unmapped_files),
        "total_related_modules": len(results),
        "returned_modules": min(len(results), limit),
        "results_limited": len(results) > limit,
        "related_modules": results[:limit],
        "max_depth": max_depth,
        "include_dependents": include_dependents,
        "graph_truncated": graph.get("truncated", False),
        "graph_parse_errors": graph.get("parse_errors", 0),
    }
