"""Read-only Git repository analysis."""

import json
import os
import subprocess

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import resolve_workspace


class GitAnalysisError(RuntimeError):
    """Raised when Git analysis cannot be completed."""


def _run_git(root, *args):
    """Execute a fixed, read-only Git command."""
    env = {
        key: value for key, value in os.environ.items() if not key.startswith("GIT_")
    }

    env.update(
        {
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_NO_REPLACE_OBJECTS": "1",
        }
    )

    try:
        result = subprocess.run(
            [
                "git",
                "--no-pager",
                "-c",
                "core.fsmonitor=false",
                "-C",
                str(root),
                *args,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            env=env,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GitAnalysisError("Git command failed.") from exc

    return result


def analyze_git(config: ToolkitConfig) -> str:
    """Analyze Git metadata inside the configured workspace."""
    root = resolve_workspace(config.workspace)

    check = _run_git(root, "rev-parse", "--show-toplevel")

    if check.returncode != 0 or check.stdout.strip() != str(root):
        return json.dumps(
            {
                "workspace": str(root),
                "is_git_repository": False,
            },
            indent=2,
        )

    branch = _run_git(root, "symbolic-ref", "--quiet", "--short", "HEAD")
    head = _run_git(root, "rev-parse", "--verify", "HEAD")
    status = _run_git(
        root,
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=normal",
        "--ignore-submodules=all",
    )

    if status.returncode != 0:
        raise GitAnalysisError("Unable to read repository status.")

    has_commits = head.returncode == 0
    commit_count = 0
    recent_commits = []

    if has_commits:
        count = _run_git(root, "rev-list", "--count", "HEAD")
        history = _run_git(
            root,
            "log",
            "-10",
            "--format=%H%x00%aI%x00%s",
            "HEAD",
        )

        if count.returncode != 0 or history.returncode != 0:
            raise GitAnalysisError("Unable to read commit history.")

        commit_count = int(count.stdout.strip())

        for line in history.stdout.splitlines():
            parts = line.split("\x00", 2)

            if len(parts) == 3:
                recent_commits.append(
                    {
                        "hash": parts[0],
                        "date": parts[1],
                        "subject": parts[2],
                    }
                )

    changed_files = []
    untracked_files = []

    entries = iter(status.stdout.split("\x00"))

    for entry in entries:
        if not entry or len(entry) < 4:
            continue

        code = entry[:2]
        path = entry[3:]

        if code == "??":
            untracked_files.append(path)
        else:
            change = {
                "status": code,
                "path": path,
            }

            if "R" in code or "C" in code:
                change["original_path"] = next(entries, "")

            changed_files.append(change)

    return json.dumps(
        {
            "workspace": str(root),
            "is_git_repository": True,
            "branch": (branch.stdout.strip() if branch.returncode == 0 else None),
            "detached_head": branch.returncode != 0 and has_commits,
            "head": head.stdout.strip() if has_commits else None,
            "total_commits": commit_count,
            "is_clean": not changed_files and not untracked_files,
            "changed_files": changed_files,
            "untracked_files": untracked_files,
            "recent_commits": recent_commits,
        },
        indent=2,
    )
