"""Detect project technologies from configuration files."""

import json

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import resolve_workspace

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
    "GitHub Actions": [
        ".github/workflows/*.yml",
        ".github/workflows/*.yaml",
    ],
}


def detect_tech_stack(config: ToolkitConfig) -> str:
    """Detect technology indicators in the workspace."""
    root = resolve_workspace(config.workspace)
    technologies = []

    for technology, patterns in TECH_MARKERS.items():
        evidence = set()

        for pattern in patterns:
            for path in root.glob(pattern):
                relative = path.relative_to(root)

                if any(
                    (root / parent).is_symlink()
                    for parent in [relative, *relative.parents]
                ):
                    continue

                if not path.is_file():
                    continue

                if not path.resolve().is_relative_to(root):
                    continue

                evidence.add(relative.as_posix())

        if evidence:
            technologies.append({
                "name": technology,
                "evidence": sorted(evidence),
            })

    return json.dumps(
        {
            "workspace": str(root),
            "technologies": technologies,
            "total_technologies": len(technologies),
        },
        indent=2,
    )
