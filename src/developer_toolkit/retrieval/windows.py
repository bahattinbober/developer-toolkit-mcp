"""Experimental window-based document representation (Stage 30.3.10).

Symbol mode embeds at most the first ``max_source_chars`` of every symbol, so
code beyond that limit is invisible to retrieval. Window mode keeps the symbol
representation for every symbol whose document fits in one embedding input
(identical text, so the embedding cache is reused) and represents larger
symbols by overlapping, line-aligned windows over the symbol's *own* lines:
the symbol span minus the spans of nested symbols (which have their own
documents and windows). Every non-blank line inside an indexed symbol is
therefore represented by at least one embedding input of its innermost
symbol, with exact start and end lines.
"""

import hashlib
from dataclasses import dataclass

from developer_toolkit.retrieval.document_preparation import (
    PreparationConfig,
    PreparedChunk,
    prepare_document,
)
from developer_toolkit.retrieval.documents import SemanticDocument

# Part of every window's embedding text: changing the window format changes
# the text, hence the content-addressed embedding cache key.
WINDOW_FORMAT_VERSION = "1"

_EMBEDDING_PREFIX = "search_document: "
_MAX_HEADER_FIELD = 300


@dataclass(frozen=True)
class WindowConfig:
    lines: int = 40
    overlap: int = 10
    # Embedding input limit, identical to the symbol-mode preparation limit.
    max_chars: int = 4000

    def __post_init__(self):
        if not 5 <= self.lines <= 400:
            raise ValueError("Invalid window line count.")

        if not 0 <= self.overlap <= self.lines // 2:
            raise ValueError("Invalid window overlap.")

        if not 1024 <= self.max_chars <= 12000:
            raise ValueError("Invalid window character limit.")


def _own_segments(
    document: SemanticDocument,
    nested: list[tuple[int, int]],
    lines: list[str],
) -> list[tuple[int, int]]:
    """Contiguous line ranges of the symbol not covered by nested symbols."""

    excluded = set()

    for first, last in nested:
        # Decorator lines belong to the decorated child, not to the parent.
        while first - 1 > document.start_line and lines[first - 2].lstrip().startswith(
            "@"
        ):
            first -= 1

        excluded.update(range(first, last + 1))

    segments = []
    current = None

    for number in range(document.start_line, document.end_line + 1):
        if number in excluded:
            if current is not None:
                segments.append(current)
                current = None
            continue

        current = (current[0], number) if current else (number, number)

    if current is not None:
        segments.append(current)

    trimmed = []

    for first, last in segments:
        while first <= last and not lines[first - 1].strip():
            first += 1

        while last >= first and not lines[last - 1].strip():
            last -= 1

        if first <= last:
            trimmed.append((first, last))

    return trimmed


def _header(document: SemanticDocument, first: int, last: int) -> str:
    parts = [
        f"File: {document.file}",
        f"Symbol: {document.qualified_name}",
        f"Kind: {document.kind}",
        f"Signature: {document.signature[:_MAX_HEADER_FIELD]}",
    ]

    if document.docstring:
        parts.append(f"Documentation: {document.docstring[:_MAX_HEADER_FIELD]}")

    parts.append(
        f"Window v{WINDOW_FORMAT_VERSION}: lines {first}-{last} of "
        f"{document.start_line}-{document.end_line}"
    )

    return "\n".join(parts) + "\nSource:\n"


def _segment_windows(
    document: SemanticDocument,
    first: int,
    last: int,
    lines: list[str],
    config: WindowConfig,
) -> list[tuple[int, int, str, bool]]:
    """Slide line-aligned windows over one segment."""

    budget = config.max_chars - len(_EMBEDDING_PREFIX)
    windows = []
    start = first

    while start <= last:
        # The header length depends only on the line numbers' digits; use the
        # widest possible header for this segment to keep the bound exact.
        header = _header(document, last, last)
        capacity = budget - len(header)

        if capacity < 200:
            raise ValueError("Window header leaves insufficient capacity.")

        line = lines[start - 1]

        if len(line) > capacity:
            # One over-long line: split it into pieces, each mapped to the
            # same line and flagged partial.
            for offset in range(0, len(line), capacity):
                piece = line[offset : offset + capacity]

                if piece.strip():
                    windows.append((start, start, piece, True))

            start += 1
            continue

        end = start
        size = len(line)

        while end < last and end - start + 1 < config.lines:
            following = len(lines[end]) + 1

            if size + following > capacity:
                break

            size += following
            end += 1

        source = "\n".join(lines[start - 1 : end])
        windows.append((start, end, source, False))

        if end >= last:
            break

        start += max(1, (end - start + 1) - config.overlap)

    return windows


def build_windows(
    documents: list[SemanticDocument],
    source_lines: dict[str, list[str]],
    config: WindowConfig | None = None,
    preparation: PreparationConfig | None = None,
) -> list[PreparedChunk]:
    """Prepare embedding inputs in window mode, in deterministic order."""

    config = config or WindowConfig()
    preparation = preparation or PreparationConfig(max_chars=config.max_chars)

    by_file: dict[str, list[SemanticDocument]] = {}

    for document in documents:
        by_file.setdefault(document.file, []).append(document)

    chunks: list[PreparedChunk] = []

    for document in documents:
        lines = source_lines.get(document.file)

        if lines is None or document.end_line > len(lines):
            raise ValueError(f"Source lines unavailable for {document.file}.")

        span = "\n".join(lines[document.start_line - 1 : document.end_line])
        complete = document.source == span

        if complete:
            prepared = prepare_document(document, preparation)

            if len(prepared) == 1:
                # Same text as symbol mode: the cached embedding is reused.
                chunks.append(prepared[0])
                continue

        nested = [
            (other.start_line, other.end_line)
            for other in by_file[document.file]
            if other is not document
            and other.start_line > document.start_line
            and other.end_line <= document.end_line
        ]

        pieces = []

        for first, last in _own_segments(document, nested, lines):
            pieces.extend(_segment_windows(document, first, last, lines, config))

        total = len(pieces)

        for index, (first, last, source, partial) in enumerate(pieces):
            text = _header(document, first, last) + source
            chunk_id = hashlib.sha256(
                f"{document.document_id}:w{index}:{text}".encode()
            ).hexdigest()

            chunks.append(
                PreparedChunk(
                    chunk_id=chunk_id,
                    document_id=document.document_id,
                    file=document.file,
                    qualified_name=document.qualified_name,
                    kind=document.kind,
                    chunk_index=index,
                    total_chunks=total,
                    start_offset=0,
                    end_offset=len(source),
                    text=text,
                    start_line=first,
                    end_line=last,
                    partial_line=partial,
                )
            )

    return chunks
