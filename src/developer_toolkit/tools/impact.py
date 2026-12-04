"""Static change impact analysis for Python modules."""

import json
from collections import Counter, deque

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.dependency_graph import (
    build_dependency_graph,
)


def find_impacted_modules(
    adjacency,
    target,
    max_depth=None,
):
    """Find reverse-reachable modules and shortest distances."""

    if target not in adjacency:
        raise ValueError("Target module not found.")

    if max_depth is not None and max_depth < 1:
        raise ValueError("max_depth must be positive.")

    reverse = {module: set() for module in adjacency}

    for module, dependencies in adjacency.items():
        for dependency in dependencies:
            reverse.setdefault(dependency, set()).add(module)

    distances = {target: 0}
    queue = deque([target])

    while queue:
        current = queue.popleft()
        depth = distances[current]

        if max_depth is not None and depth >= max_depth:
            continue

        for dependent in sorted(reverse[current]):
            if dependent in distances:
                continue

            distances[dependent] = depth + 1
            queue.append(dependent)

    distances.pop(target)

    return distances


def analyze_change_impact(
    config: ToolkitConfig,
    target: str,
    source_root: str = "src",
    limit: int = 30,
    max_depth: int | None = None,
) -> str:
    """Estimate modules potentially affected by a change."""

    if not 1 <= limit <= 200:
        raise ValueError("limit must be between 1 and 200.")

    if max_depth is not None and max_depth < 1:
        raise ValueError("max_depth must be positive.")

    graph = build_dependency_graph(config, source_root)

    modules = graph["modules"]
    adjacency = graph["adjacency"]

    if target not in modules:
        by_path = {path: module for module, path in modules.items()}

        target = by_path.get(target, target)

    if target not in modules:
        raise ValueError("Target module not found.")

    distances = find_impacted_modules(
        adjacency,
        target,
        max_depth,
    )

    ranked = sorted(
        distances.items(),
        key=lambda item: (item[1], item[0]),
    )

    distribution = Counter(distances.values())

    direct = distribution.get(1, 0)
    total = len(distances)
    indexed = graph["indexed_modules"]

    return json.dumps(
        {
            "workspace": graph["workspace"],
            "target_module": target,
            "target_file": modules[target],
            "indexed_modules": indexed,
            "analyzed_modules": graph["analyzed_modules"],
            "direct_dependents": direct,
            "indirect_dependents": total - direct,
            "total_impacted_modules": total,
            "impact_percentage": (
                round(total / (indexed - 1) * 100, 2) if indexed > 1 else 0.0
            ),
            "maximum_distance": max(distances.values(), default=0),
            "depth_distribution": dict(sorted(distribution.items())),
            "max_depth": max_depth,
            "impacted_modules": [
                {
                    "module": module,
                    "file": modules[module],
                    "distance": distance,
                    "relationship": ("direct" if distance == 1 else "indirect"),
                }
                for module, distance in ranked[:limit]
            ],
            "returned_modules": min(total, limit),
            "results_limited": total > limit,
            "ambiguous_module_count": len(graph["ambiguous_modules"]),
            "unresolved_imports": (graph["import_distribution"]["unresolved"]),
            "parse_errors": graph["parse_errors"],
            "truncated": graph["truncated"],
        },
        indent=2,
    )
