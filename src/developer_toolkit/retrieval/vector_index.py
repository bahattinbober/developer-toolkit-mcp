"""Exact vector similarity search for prepared documents."""

from dataclasses import dataclass

import numpy as np

from developer_toolkit.retrieval.document_preparation import (
    PreparedChunk,
)
from developer_toolkit.retrieval.embedding import normalize_vector


@dataclass(frozen=True)
class VectorSearchHit:
    chunk: PreparedChunk
    score: float


class VectorIndex:
    """Search normalized float32 embedding vectors."""

    def __init__(
        self,
        chunks: list[PreparedChunk],
        vectors: list[list[float]],
        dimensions: int = 768,
    ):
        if not 1 <= dimensions <= 8192:
            raise ValueError("Invalid embedding dimensions.")

        if len(chunks) != len(vectors):
            raise ValueError("Chunk and vector count mismatch.")

        ids = {chunk.chunk_id for chunk in chunks}

        if len(ids) != len(chunks):
            raise ValueError("Duplicate chunk IDs.")

        self.dimensions = dimensions
        self.chunks = tuple(chunks)

        normalized = []

        for vector in vectors:
            if len(vector) != dimensions:
                raise ValueError("Embedding dimension mismatch.")

            normalized.append(normalize_vector(vector))

        self._matrix = np.asarray(
            normalized,
            dtype=np.float32,
        ).reshape(len(chunks), dimensions)

        self._matrix.setflags(write=False)

    @property
    def size(self) -> int:
        return len(self.chunks)

    @property
    def memory_bytes(self) -> int:
        return self._matrix.nbytes

    def search(
        self,
        query: list[float],
        limit: int = 20,
        unique_documents: bool = True,
    ) -> list[VectorSearchHit]:
        """Return the most similar chunks or unique documents."""

        if not 1 <= limit <= 500:
            raise ValueError("Invalid search limit.")

        if len(query) != self.dimensions:
            raise ValueError("Query dimension mismatch.")

        query_vector = np.asarray(
            normalize_vector(query),
            dtype=np.float32,
        )

        if not self.chunks:
            return []

        scores = self._matrix @ query_vector

        scores = np.clip(scores, -1.0, 1.0)

        order = sorted(
            range(self.size),
            key=lambda index: (
                -float(scores[index]),
                self.chunks[index].file,
                self.chunks[index].qualified_name,
                self.chunks[index].chunk_index,
                self.chunks[index].chunk_id,
            ),
        )

        results = []
        seen = set()

        for index in order:
            chunk = self.chunks[index]

            if unique_documents:
                if chunk.document_id in seen:
                    continue

                seen.add(chunk.document_id)

            results.append(
                VectorSearchHit(
                    chunk=chunk,
                    score=float(scores[index]),
                )
            )

            if len(results) == limit:
                break

        return results
