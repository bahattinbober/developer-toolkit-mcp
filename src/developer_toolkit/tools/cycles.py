"""Detect strongly connected components in dependency graphs."""

import json

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.tools.dependency_graph import (
    build_dependency_graph,
)


def find_strongly_connected_components(adjacency):
    """Find SCCs using iterative Kosaraju traversal."""

    graph = {node: list(targets) for node, targets in adjacency.items()}

    for targets in list(graph.values()):
        for target in targets:
            graph.setdefault(target, [])

    reverse = {node: [] for node in graph}

    for node, targets in graph.items():
        for target in targets:
            reverse[target].append(node)

    visited = set()
    finish_order = []

    for start, targets in graph.items():
        if start in visited:
            continue

        visited.add(start)
        stack = [(start, iter(targets))]

        while stack:
            node, children = stack[-1]

            try:
                child = next(children)
            except StopIteration:
                finish_order.append(node)
                stack.pop()
                continue

            if child not in visited:
                visited.add(child)
                stack.append((child, iter(graph[child])))

    visited.clear()
    components = []

    for start in reversed(finish_order):
        if start in visited:
            continue

        component = []
        stack = [start]
        visited.add(start)

        while stack:
            node = stack.pop()
            component.append(node)

            for child in reverse[node]:
                if child not in visited:
                    visited.add(child)
                    stack.append(child)

        components.append(component)

    return components


def find_circular_dependencies(adjacency):
    """Return mutually reachable groups containing cycles."""

    components = find_strongly_connected_components(adjacency)

    cycles = []

    for component in components:
        if len(component) > 1:
            cycles.append(sorted(component))

        elif component:
            node = component[0]

            if node in adjacency.get(node, []):
                cycles.append(component)

    return sorted(
        cycles,
        key=lambda group: (-len(group), group),
    )


def analyze_circular_dependencies(
    config: ToolkitConfig,
    source_root: str = "src",
    limit: int = 20,
    max_members: int = 30,
) -> str:
    """Summarize circular dependency groups."""

    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100.")

    if not 1 <= max_members <= 100:
        raise ValueError("max_members must be between 1 and 100.")

    graph = build_dependency_graph(config, source_root)

    adjacency = graph["adjacency"]
    modules = graph["modules"]

    cycles = find_circular_dependencies(adjacency)

    affected = sum(len(group) for group in cycles)

    results = []

    for group in cycles[:limit]:
        members = set(group)

        internal_edges = sum(
            target in members for node in group for target in adjacency[node]
        )

        results.append(
            {
                "size": len(group),
                "internal_edges": internal_edges,
                "members": [
                    {
                        "module": node,
                        "file": modules[node],
                    }
                    for node in group[:max_members]
                ],
                "members_limited": len(group) > max_members,
            }
        )

    indexed = graph["indexed_modules"]

    return json.dumps(
        {
            "workspace": graph["workspace"],
            "source_root": graph["source_root"],
            "indexed_modules": indexed,
            "analyzed_modules": graph["analyzed_modules"],
            "total_edges": graph["total_edges"],
            "circular_groups": len(cycles),
            "affected_modules": affected,
            "affected_percentage": (
                round(affected / indexed * 100, 2) if indexed else 0.0
            ),
            "largest_group_size": (len(cycles[0]) if cycles else 0),
            "self_import_records": graph["self_import_records"],
            "groups": results,
            "returned_groups": len(results),
            "results_limited": len(cycles) > limit,
            "ambiguous_module_count": len(graph["ambiguous_modules"]),
            "unresolved_imports": (graph["import_distribution"]["unresolved"]),
            "parse_errors": graph["parse_errors"],
            "truncated": graph["truncated"],
        },
        indent=2,
    )
