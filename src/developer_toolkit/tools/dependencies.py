"""Read-only dependency manifest analysis."""

import json
import stat
import tomllib

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import (
    resolve_safe_path,
    resolve_workspace,
)


def _read_manifest(config, name):
    root = resolve_workspace(config.workspace)
    candidate = root / name

    if candidate.is_symlink():
        return None

    path = resolve_safe_path(root, name)

    if not path.exists():
        return None

    info = path.stat()

    if not stat.S_ISREG(info.st_mode):
        raise ValueError("Manifest is not a regular file.")

    if info.st_size > config.max_file_size:
        raise ValueError("Manifest exceeds size limit.")

    with path.open("rb") as handle:
        data = handle.read(config.max_file_size + 1)

    if len(data) > config.max_file_size:
        raise ValueError("Manifest exceeds size limit.")

    return data.decode("utf-8")


def _python_dependencies(text):
    data = tomllib.loads(text)
    project = data.get("project", {})

    return {
        "runtime": project.get("dependencies", []),
        "optional": project.get("optional-dependencies", {}),
        "development": data.get("dependency-groups", {}),
    }


def _requirements_dependencies(text):
    requirements = []
    directives = []

    for line in text.splitlines():
        line = line.strip()

        if not line or line.startswith("#"):
            continue

        if line.startswith("-"):
            directives.append(line)
        else:
            requirements.append(line)

    return {
        "runtime": requirements,
        "unresolved_directives": directives,
    }


def _node_dependencies(text):
    data = json.loads(text)

    return {
        "runtime": data.get("dependencies", {}),
        "development": data.get("devDependencies", {}),
        "peer": data.get("peerDependencies", {}),
        "optional": data.get("optionalDependencies", {}),
    }


def _rust_dependencies(text):
    data = tomllib.loads(text)

    return {
        "runtime": data.get("dependencies", {}),
        "development": data.get("dev-dependencies", {}),
        "build": data.get("build-dependencies", {}),
        "workspace": data.get("workspace", {}).get("dependencies", {}),
    }


def analyze_dependencies(config: ToolkitConfig) -> str:
    """Analyze supported dependency manifests."""
    root = resolve_workspace(config.workspace)

    parsers = {
        "pyproject.toml": ("Python", _python_dependencies),
        "requirements.txt": ("Python", _requirements_dependencies),
        "package.json": ("Node.js", _node_dependencies),
        "Cargo.toml": ("Rust", _rust_dependencies),
    }

    manifests = []
    errors = []

    for name, (ecosystem, parser) in parsers.items():
        try:
            text = _read_manifest(config, name)

            if text is None:
                continue

            manifests.append(
                {
                    "file": name,
                    "ecosystem": ecosystem,
                    "dependencies": parser(text),
                }
            )

        except (OSError, ValueError, TypeError, AttributeError):
            errors.append(
                {
                    "file": name,
                    "error": "Manifest could not be safely parsed.",
                }
            )

    return json.dumps(
        {
            "workspace": str(root),
            "manifests": manifests,
            "total_manifests": len(manifests),
            "errors": errors,
        },
        indent=2,
        default=str,
    )
