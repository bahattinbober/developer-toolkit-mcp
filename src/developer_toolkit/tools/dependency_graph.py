"""Build static Python module dependency graphs."""

import json
import os
import stat
from collections import Counter
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import (
    resolve_safe_path,
    resolve_workspace,
)
from developer_toolkit.tools.imports import extract_imports
from developer_toolkit.tools.module_resolver import (
    module_name_from_path,
    resolve_import,
)
from developer_toolkit.tools.project import (
    IGNORED_DIRS,
    SENSITIVE_NAMES,
)


def build_dependency_graph(
    config: ToolkitConfig,
    source_root: str = "src",
) -> dict:
    """Build a directed graph of local Python imports."""

    root = resolve_workspace(config.workspace)
    source = resolve_safe_path(root, source_root)

    if not source.is_dir():
        raise ValueError("Source root must be a directory.")

    source_prefix = source.relative_to(root).as_posix()

    index = {}
    collisions = set()
    scanned = 0
    skipped = 0
    parse_errors = 0
    truncated = False

    for directory, dirs, files in os.walk(source, followlinks=False):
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

            try:
                safe = resolve_safe_path(root, path)
                info = safe.stat()

                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size > config.max_file_size
                ):
                    skipped += 1
                    continue

                relative = safe.relative_to(root).as_posix()

                module = module_name_from_path(
                    relative,
                    source_prefix,
                )

            except (OSError, ValueError):
                skipped += 1
                continue

            if not module:
                skipped += 1
                continue

            if module in index or module in collisions:
                collisions.add(module)
                index.pop(module, None)
                continue

            index[module] = relative

        if truncated:
            break

    adjacency = {module: set() for module in index}

    distribution = Counter(
        {
            "internal": 0,
            "stdlib": 0,
            "external_candidate": 0,
            "unresolved": 0,
        }
    )

    external = Counter()
    analyzed = 0
    self_imports = 0

    for module, relative in sorted(index.items()):
        try:
            path = resolve_safe_path(root, relative)

            if not stat.S_ISREG(path.stat().st_mode):
                skipped += 1
                continue

            with path.open("rb") as handle:
                data = handle.read(config.max_file_size + 1)

            if len(data) > config.max_file_size or b"\x00" in data:
                skipped += 1
                continue

            declarations = extract_imports(data)

        except (SyntaxError, UnicodeError, RecursionError):
            parse_errors += 1
            continue
        except (OSError, ValueError):
            skipped += 1
            continue

        analyzed += 1

        for declaration in declarations:
            resolved = resolve_import(
                declaration,
                current_module=module,
                is_package=path.name == "__init__.py",
                module_index=index,
            )

            status = resolved["status"]
            distribution[status] += 1

            if status == "internal":
                target = resolved["module"]

                if target == module:
                    self_imports += 1
                else:
                    adjacency[module].add(target)

            elif status == "external_candidate":
                external[resolved["module"].split(".")[0]] += 1

    return {
        "workspace": str(root),
        "source_root": source_prefix,
        "modules": index,
        "adjacency": {
            module: sorted(targets) for module, targets in sorted(adjacency.items())
        },
        "import_distribution": dict(distribution),
        "external_candidates": dict(external),
        "ambiguous_modules": sorted(collisions),
        "indexed_modules": len(index),
        "analyzed_modules": analyzed,
        "total_edges": sum(len(targets) for targets in adjacency.values()),
        "self_import_records": self_imports,
        "scanned_files": scanned,
        "skipped_files": skipped,
        "parse_errors": parse_errors,
        "truncated": truncated,
    }


def analyze_dependency_graph(
    config: ToolkitConfig,
    source_root: str = "src",
    top_n: int = 15,
) -> str:
    """Summarize module relationships with bounded output."""

    if not 1 <= top_n <= 100:
        raise ValueError("top_n must be between 1 and 100.")

    graph = build_dependency_graph(config, source_root)

    adjacency = graph["adjacency"]
    modules = graph["modules"]

    incoming = Counter({module: 0 for module in modules})

    for targets in adjacency.values():
        incoming.update(targets)

    outgoing = {module: len(targets) for module, targets in adjacency.items()}

    def rank(counts):
        return [
            {
                "module": module,
                "file": modules[module],
                "count": count,
            }
            for module, count in sorted(
                counts.items(),
                key=lambda item: (-item[1], item[0]),
            )[:top_n]
            if count > 0
        ]

    summary = {
        key: value
        for key, value in graph.items()
        if key
        not in {
            "modules",
            "adjacency",
            "external_candidates",
            "ambiguous_modules",
        }
    }

    summary.update(
        {
            "most_dependencies": rank(outgoing),
            "most_dependents": rank(incoming),
            "top_external_candidates": [
                {"module": name, "count": count}
                for name, count in sorted(
                    graph["external_candidates"].items(),
                    key=lambda item: (-item[1], item[0]),
                )[:top_n]
            ],
            "ambiguous_module_count": len(graph["ambiguous_modules"]),
        }
    )

    return json.dumps(summary, indent=2)
