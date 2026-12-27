"""Conventional literal text search over authorized Python source."""

import json
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import resolve_workspace
from developer_toolkit.tools.source_scope import (
    SourceSkipped,
    is_excluded_directory,
    is_source_file_name,
    read_source_text,
    validate_source_path,
)

MAX_QUERY_CHARS = 500
MAX_RESULTS_LIMIT = 200
MIN_OUTPUT_CHARS = 1000
MAX_OUTPUT_CHARS = 32000
MAX_LINE_CHARS = 240
MAX_TOTAL_BYTES = 64 * 1024 * 1024
ELLIPSIS = "..."


@dataclass
class _ScanState:
    matches: list[dict] = field(default_factory=list)
    files_visited: int = 0
    files_searched: int = 0
    files_skipped: int = 0
    files_with_matches: int = 0
    bytes_scanned: int = 0
    read_errors: int = 0
    error_files: list[str] = field(default_factory=list)
    truncation_reasons: list[str] = field(default_factory=list)

    def stop(self, reason: str) -> None:
        if reason not in self.truncation_reasons:
            self.truncation_reasons.append(reason)


def _serialize(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def _validate_scope(root: Path, path: str) -> tuple[Path, str, bool]:
    """Resolve a directory or single-file scope beneath root without
    following links. Returns (scope, label, is_file)."""
    if not isinstance(path, str) or not path.strip():
        raise ValueError("path must be a workspace-relative directory or file.")

    requested = Path(path.strip())

    if requested.is_absolute() or ".." in requested.parts:
        raise ValueError("A workspace-relative path is required.")

    if any(is_excluded_directory(part) for part in requested.parts):
        raise ValueError("Access to ignored paths is denied.")

    current = root

    for index, part in enumerate(requested.parts):
        current = current / part

        try:
            info = os.lstat(current)
        except FileNotFoundError as exc:
            raise ValueError("Search path not found.") from exc

        if stat.S_ISLNK(info.st_mode):
            raise ValueError("Symbolic links are not supported in the search path.")

        if stat.S_ISREG(info.st_mode) and index == len(requested.parts) - 1:
            validate_source_path(requested)
            return current, requested.as_posix(), True

        if not stat.S_ISDIR(info.st_mode):
            raise ValueError("Search path must be a directory or a Python file.")

    label = requested.as_posix() if requested.parts else "."
    return current, label, False


def _shorten(line: str, position: int, length: int) -> tuple[str, bool]:
    """Shorten a long line while keeping the first match visible."""
    text = line.strip()
    offset = len(line) - len(line.lstrip())
    position = max(0, position - offset)

    if len(text) <= MAX_LINE_CHARS:
        return text, False

    budget = MAX_LINE_CHARS - 2 * len(ELLIPSIS)
    context = max(0, (budget - length) // 2)
    start = max(0, min(position - context, len(text) - budget))
    end = start + budget

    prefix = ELLIPSIS if start > 0 else ""
    suffix = ELLIPSIS if end < len(text) else ""

    return prefix + text[start:end] + suffix, True


def _find(line: str, query: str, folded_query: str | None) -> int:
    if folded_query is None:
        return line.find(query)

    folded = line.casefold()
    index = folded.find(folded_query)

    if index < 0:
        return -1

    # casefold can change lengths; fall back to a lower-case position.
    if len(folded) != len(line):
        lowered = line.lower().find(query.lower())
        return max(lowered, 0)

    return index


def _search_file(
    root: Path,
    relative: str,
    query: str,
    folded_query: str | None,
    max_results: int,
    config: ToolkitConfig,
    state: _ScanState,
) -> None:
    try:
        text, size = read_source_text(root, relative, config.max_file_size)
    except SourceSkipped as exc:
        if exc.reason == "decode_error":
            state.read_errors += 1
            state.error_files.append(relative)
        else:
            state.files_skipped += 1
        return
    except (OSError, ValueError):
        state.read_errors += 1
        state.error_files.append(relative)
        return

    state.files_searched += 1
    state.bytes_scanned += size
    matched = False

    for number, line in enumerate(text.splitlines(), start=1):
        position = _find(line, query, folded_query)

        if position < 0:
            continue

        if len(state.matches) >= max_results:
            state.stop("max_results")
            return

        if not matched:
            matched = True
            state.files_with_matches += 1

        snippet, shortened = _shorten(line, position, len(query))
        entry = {"file": relative, "line": number, "text": snippet}

        if shortened:
            entry["line_shortened"] = True

        state.matches.append(entry)


def _scan(
    root: Path,
    scope: Path,
    query: str,
    folded_query: str | None,
    max_results: int,
    config: ToolkitConfig,
) -> _ScanState:
    state = _ScanState()

    def directory_error(_: OSError) -> None:
        state.read_errors += 1

    for directory, dirs, files in os.walk(
        scope, followlinks=False, onerror=directory_error
    ):
        current = Path(directory)

        dirs[:] = sorted(
            name
            for name in dirs
            if not is_excluded_directory(name) and not (current / name).is_symlink()
        )

        for name in sorted(files):
            if state.truncation_reasons:
                return state

            if state.files_visited >= config.max_files:
                state.stop("max_files")
                return state

            state.files_visited += 1
            path = current / name

            if not is_source_file_name(name):
                continue

            try:
                info = os.lstat(path)
            except OSError:
                state.read_errors += 1
                continue

            if not stat.S_ISREG(info.st_mode):
                state.files_skipped += 1
                continue

            if info.st_size > config.max_file_size:
                state.files_skipped += 1
                continue

            if state.bytes_scanned + info.st_size > MAX_TOTAL_BYTES:
                state.stop("max_total_bytes")
                return state

            _search_file(
                root,
                path.relative_to(root).as_posix(),
                query,
                folded_query,
                max_results,
                config,
                state,
            )

        if state.truncation_reasons:
            return state

    return state


def search_code(
    config: ToolkitConfig,
    query: str,
    case_sensitive: bool = False,
    path: str = ".",
    max_results: int = 50,
    max_output_chars: int = 12000,
) -> str:
    """Search authorized Python source for a literal substring."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must be non-empty text.")

    if len(query) > MAX_QUERY_CHARS:
        raise ValueError(f"Query must not exceed {MAX_QUERY_CHARS} characters.")

    if "\n" in query or "\r" in query:
        raise ValueError("Query must be a single line.")

    if not 1 <= max_results <= MAX_RESULTS_LIMIT:
        raise ValueError(f"max_results must be between 1 and {MAX_RESULTS_LIMIT}.")

    if not MIN_OUTPUT_CHARS <= max_output_chars <= MAX_OUTPUT_CHARS:
        raise ValueError(
            f"max_output_chars must be between {MIN_OUTPUT_CHARS} "
            f"and {MAX_OUTPUT_CHARS}."
        )

    root = resolve_workspace(config.workspace)
    scope, scope_label, is_file = _validate_scope(root, path)
    folded_query = None if case_sensitive else query.casefold()

    if is_file:
        state = _ScanState(files_visited=1)
        try:
            read_source_text(root, scope_label, config.max_file_size)
        except SourceSkipped as exc:
            raise ValueError(str(exc)) from exc
        _search_file(root, scope_label, query, folded_query, max_results, config, state)
    else:
        state = _scan(root, scope, query, folded_query, max_results, config)

    matches = state.matches
    payload = {
        "query": query,
        "case_sensitive": case_sensitive,
        "path": scope_label,
        "returned_matches": len(matches),
        "files_with_matches": state.files_with_matches,
        "files_searched": state.files_searched,
        "files_skipped": state.files_skipped,
        "read_errors": state.read_errors,
        "truncated": bool(state.truncation_reasons),
        "truncation_reasons": state.truncation_reasons,
        "matches": matches,
    }

    if state.error_files:
        payload["error_files"] = state.error_files[:10]

    while True:
        payload["returned_matches"] = len(matches)
        payload["truncated"] = bool(state.truncation_reasons)

        if state.truncation_reasons:
            payload["notice"] = (
                "Results are incomplete. Narrow the query or path to see more."
            )

        text = _serialize(payload)

        if len(text) <= max_output_chars:
            return text

        if not matches:
            raise ValueError("Search metadata exceeds the output budget.")

        overflow = len(text) - max_output_chars
        removed = 0

        while matches and removed < overflow:
            removed += len(_serialize(matches.pop())) + 1

        state.stop("max_output_chars")
