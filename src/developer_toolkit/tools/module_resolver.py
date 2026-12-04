"""Resolve static Python imports against a local module index."""

import sys
from pathlib import PurePosixPath


def module_name_from_path(
    path: str,
    source_root: str = "",
) -> str:
    """Convert a Python file path into a module name."""

    relative = PurePosixPath(path)

    if source_root:
        relative = relative.relative_to(PurePosixPath(source_root))

    if relative.suffix != ".py":
        raise ValueError("Expected a Python source file.")

    parts = list(relative.with_suffix("").parts)

    if parts[-1] == "__init__":
        parts.pop()

    return ".".join(parts)


def resolve_import(
    declaration: dict,
    current_module: str,
    is_package: bool,
    module_index: dict[str, str],
) -> dict:
    """Resolve an import without loading or executing modules."""

    module = declaration["module"]
    name = declaration["name"]
    level = declaration["level"]

    if level:
        package = current_module if is_package else current_module.rpartition(".")[0]

        parts = package.split(".") if package else []

        if not parts or level > len(parts):
            return {
                "status": "unresolved",
                "module": module,
                "file": None,
                "reason": "invalid_relative_import",
            }

        prefix = parts[: len(parts) - level + 1]

        module = ".".join(prefix + ([module] if module else []))

    candidates = []

    if declaration["kind"] == "from" and name not in {None, "*"}:
        candidates.append(f"{module}.{name}" if module else name)

    if module:
        candidates.append(module)

    for candidate in candidates:
        if candidate in module_index:
            return {
                "status": "internal",
                "module": candidate,
                "file": module_index[candidate],
                "reason": None,
            }

    if level:
        return {
            "status": "unresolved",
            "module": module,
            "file": None,
            "reason": "local_module_not_found",
        }

    root = module.split(".")[0]

    if root in sys.stdlib_module_names:
        status = "stdlib"
    elif any(key == root or key.startswith(root + ".") for key in module_index):
        status = "unresolved"
    else:
        status = "external_candidate"

    return {
        "status": status,
        "module": module,
        "file": None,
        "reason": None,
    }
