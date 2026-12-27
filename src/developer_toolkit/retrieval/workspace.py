"""Build bounded retrieval documents from a local workspace."""

import os
import tokenize
from dataclasses import dataclass, field
from io import BytesIO

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.documents import (
    SemanticDocument,
    build_documents,
)
from developer_toolkit.security.paths import resolve_workspace
from developer_toolkit.security.secure_open import open_workspace_file
from developer_toolkit.tools.project import IGNORED_DIRS
from developer_toolkit.tools.source_scope import is_sensitive_name


@dataclass
class WorkspaceDocuments:
    documents: list[SemanticDocument]
    scanned_files: int = 0
    analyzed_files: int = 0
    skipped_files: int = 0
    parse_errors: int = 0
    read_errors: int = 0
    source_bytes: int = 0
    document_chars: int = 0
    truncated: bool = False
    # Full decoded source lines per analyzed file; filled only on request
    # (window mode), from the same bounded, secure read as the documents.
    source_lines: dict[str, list[str]] = field(default_factory=dict)


def collect_documents(
    config: ToolkitConfig,
    max_documents: int = 50000,
    max_document_chars: int = 100_000_000,
    max_total_bytes: int = 64 * 1024 * 1024,
    max_source_chars: int = 6000,
    keep_source_lines: bool = False,
) -> WorkspaceDocuments:
    """Collect Python retrieval documents within resource limits."""

    if not 1 <= max_documents <= 100000:
        raise ValueError("Invalid max_documents.")

    if not 1 <= max_document_chars <= 200_000_000:
        raise ValueError("Invalid max_document_chars.")

    if not 1 <= max_total_bytes <= 512 * 1024 * 1024:
        raise ValueError("Invalid max_total_bytes.")

    if not 100 <= max_source_chars <= 32000:
        raise ValueError("Invalid max_source_chars.")

    if config.max_files <= 0 or config.max_file_size <= 0:
        raise ValueError("Invalid workspace limits.")

    root = resolve_workspace(config.workspace)
    result = WorkspaceDocuments(documents=[])

    for directory, dirs, files in os.walk(
        root,
        followlinks=False,
    ):
        from pathlib import Path

        current = Path(directory)

        dirs[:] = sorted(
            name
            for name in dirs
            if not name.startswith(".")
            and name not in IGNORED_DIRS
            and not (current / name).is_symlink()
        )

        for name in sorted(files):
            if result.scanned_files >= config.max_files:
                result.truncated = True
                return result

            result.scanned_files += 1
            path = current / name

            if (
                name.startswith(".")
                or is_sensitive_name(name)
                or path.suffix != ".py"
                or path.is_symlink()
            ):
                result.skipped_files += 1
                continue

            relative = path.relative_to(root).as_posix()

            try:
                with open_workspace_file(root, relative) as fd:
                    size = os.fstat(fd).st_size

                    if size > config.max_file_size:
                        result.skipped_files += 1
                        continue

                    remaining = max_total_bytes - result.source_bytes

                    if size > remaining:
                        result.truncated = True
                        return result

                    limit = min(
                        config.max_file_size,
                        remaining,
                    )

                    data = bytearray()

                    while len(data) <= limit:
                        chunk = os.read(
                            fd,
                            min(
                                65536,
                                limit + 1 - len(data),
                            ),
                        )

                        if not chunk:
                            break

                        data.extend(chunk)

                result.source_bytes += len(data)

                if result.source_bytes > max_total_bytes:
                    result.truncated = True
                    return result

                if len(data) > config.max_file_size:
                    result.skipped_files += 1
                    continue

                if b"\x00" in data:
                    result.skipped_files += 1
                    continue

            except (OSError, ValueError):
                result.read_errors += 1
                continue

            try:
                encoding, _ = tokenize.detect_encoding(BytesIO(data).readline)

                source = data.decode(encoding)

                documents = build_documents(
                    source,
                    relative,
                    max_source_chars=max_source_chars,
                )

            except (
                SyntaxError,
                UnicodeError,
                LookupError,
                RecursionError,
            ):
                result.parse_errors += 1
                continue

            result.analyzed_files += 1

            if keep_source_lines and documents:
                result.source_lines[relative] = source.splitlines()

            for document in documents:
                if len(result.documents) >= max_documents:
                    result.truncated = True
                    return result

                if result.document_chars + len(document.text) > max_document_chars:
                    result.truncated = True
                    return result

                result.documents.append(document)
                result.document_chars += len(document.text)

    return result
