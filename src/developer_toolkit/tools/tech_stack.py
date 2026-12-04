"""Detect technology indicators across nested workspaces."""

import json
import os
from collections import defaultdict
from fnmatch import fnmatchcase
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import resolve_workspace
from developer_toolkit.tools.project import IGNORED_DIRS

TECH_MARKERS = {
    "Python": [
        "pyproject.toml",
        "requirements.txt",
        "setup.py",
        "Pipfile",
    ],
    "Node.js": ["package.json"],
    "TypeScript": ["tsconfig.json"],
    "Rust": ["Cargo.toml"],
    "Go": ["go.mod"],
    "Dart / Flutter": ["pubspec.yaml"],
    "Java / Maven": ["pom.xml"],
    "Gradle": ["build.gradle", "build.gradle.kts"],
    "Docker": ["Dockerfile"],
    "Docker Compose": [
        "compose.yaml",
        "compose.yml",
        "docker-compose.yml",
        "docker-compose.yaml",
    ],
    "Next.js": [
        "next.config.js",
        "next.config.mjs",
        "next.config.ts",
    ],
    "Vite": [
        "vite.config.js",
        "vite.config.ts",
        "vite.config.mjs",
    ],
    "Terraform": ["*.tf"],
}


def detect_tech_stack(config: ToolkitConfig) -> str:
    """Detect technology indicators throughout the workspace."""

    root = resolve_workspace(config.workspace)
    evidence = defaultdict(set)

    scanned = 0
    truncated = False

    for directory, dirs, files in os.walk(root, followlinks=False):
        current = Path(directory)

        dirs[:] = sorted(
            name
            for name in dirs
            if name not in IGNORED_DIRS
            and (not name.startswith(".") or name == ".github")
            and not (current / name).is_symlink()
        )

        for name in sorted(files):
            if scanned >= config.max_files:
                truncated = True
                break

            scanned += 1

            path = current / name

            try:
                if path.is_symlink() or not path.is_file():
                    continue

                if not path.resolve().is_relative_to(root):
                    continue

                relative = path.relative_to(root)

            except (OSError, ValueError):
                continue

            relative_name = relative.as_posix()

            for technology, patterns in TECH_MARKERS.items():
                if any(fnmatchcase(name, pattern) for pattern in patterns):
                    evidence[technology].add(relative_name)

            if relative.parent == Path(".github/workflows") and path.suffix in {
                ".yml",
                ".yaml",
            }:
                evidence["GitHub Actions"].add(relative_name)

        if truncated:
            break

    technologies = [
        {
            "name": technology,
            "evidence": sorted(paths),
        }
        for technology, paths in sorted(evidence.items())
    ]

    return json.dumps(
        {
            "workspace": str(root),
            "technologies": technologies,
            "total_technologies": len(technologies),
            "scanned_files": scanned,
            "truncated": truncated,
        },
        indent=2,
    )
