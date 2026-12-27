"""Prepare semantic documents for bounded embedding requests."""

import hashlib
from dataclasses import dataclass

from developer_toolkit.retrieval.documents import SemanticDocument


@dataclass(frozen=True)
class PreparationConfig:
    max_chars: int = 4000
    overlap_chars: int = 300

    def __post_init__(self):
        if not 512 <= self.max_chars <= 12000:
            raise ValueError("Invalid chunk character limit.")

        if not 0 <= self.overlap_chars < self.max_chars // 2:
            raise ValueError("Invalid chunk overlap.")


@dataclass(frozen=True)
class PreparedChunk:
    chunk_id: str
    document_id: str
    file: str
    qualified_name: str
    kind: str
    chunk_index: int
    total_chunks: int
    start_offset: int
    end_offset: int
    text: str
    # Source line range represented by this chunk. Symbol-mode chunks cover
    # the whole document span; window-mode chunks cover only their window.
    start_line: int = 0
    end_line: int = 0
    # True when the window holds only part of one over-long source line.
    partial_line: bool = False


def _make_chunk_id(
    document_id: str,
    index: int,
    text: str,
) -> str:
    payload = f"{document_id}:{index}:{text}"

    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def prepare_document(
    document: SemanticDocument,
    config: PreparationConfig | None = None,
) -> list[PreparedChunk]:
    """Split a document while preserving symbol identity."""

    config = config or PreparationConfig()

    # Reserve space for the embedding client's document prefix.
    max_chars = config.max_chars - len("search_document: ")

    if not document.text.strip():
        raise ValueError("Document text is empty.")

    if len(document.text) <= max_chars:
        parts = [(0, len(document.text), document.text)]

    else:
        header = (
            f"File: {document.file}\n"
            f"Symbol: {document.qualified_name}\n"
            f"Kind: {document.kind}\n\n"
        )

        capacity = max_chars - len(header)

        if capacity <= config.overlap_chars:
            raise ValueError("Metadata leaves insufficient chunk capacity.")

        parts = []
        start = 0

        while start < len(document.text):
            end = min(
                start + capacity,
                len(document.text),
            )

            if end < len(document.text):
                boundary = document.text.rfind(
                    "\n",
                    start + capacity // 2,
                    end,
                )

                if boundary >= start:
                    candidate = boundary + 1

                    if candidate - start > config.overlap_chars:
                        end = candidate

            text = header + document.text[start:end]

            parts.append((start, end, text))

            if end == len(document.text):
                break

            start = end - config.overlap_chars

    total = len(parts)

    return [
        PreparedChunk(
            chunk_id=_make_chunk_id(
                document.document_id,
                index,
                text,
            ),
            document_id=document.document_id,
            file=document.file,
            qualified_name=document.qualified_name,
            kind=document.kind,
            chunk_index=index,
            total_chunks=total,
            start_offset=start,
            end_offset=end,
            text=text,
            start_line=document.start_line,
            end_line=document.end_line,
        )
        for index, (start, end, text) in enumerate(parts)
    ]


def prepare_documents(
    documents: list[SemanticDocument],
    config: PreparationConfig | None = None,
) -> list[PreparedChunk]:
    """Prepare multiple documents in deterministic order."""

    config = config or PreparationConfig()

    chunks = []

    for document in documents:
        chunks.extend(prepare_document(document, config))

    return chunks
