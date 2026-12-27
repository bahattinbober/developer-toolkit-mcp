"""Cache-aware local embedding generation."""

from dataclasses import dataclass

from developer_toolkit.retrieval.embedding import (
    EmbeddingError,
    OllamaEmbeddingClient,
)
from developer_toolkit.retrieval.embedding_cache import EmbeddingCache
from developer_toolkit.retrieval.model_identity import (
    resolve_model_identity,
)


@dataclass(frozen=True)
class CachedEmbeddingResult:
    vectors: list[list[float]]
    total_documents: int
    unique_documents: int
    cache_hits: int
    cache_misses: int
    generated_vectors: int
    api_batches: int


class CachedEmbeddingService:
    """Reuse persistent vectors and generate missing embeddings."""

    def __init__(
        self,
        client: OllamaEmbeddingClient,
        cache: EmbeddingCache,
    ):
        self.client = client
        self.cache = cache

        self._verify_identity()

    def _verify_identity(self) -> None:
        actual = resolve_model_identity(self.client.config)
        expected = self.cache.identity

        if actual != expected:
            raise EmbeddingError("Embedding cache identity mismatch.")

    def embed_documents(
        self,
        documents: list[str],
    ) -> CachedEmbeddingResult:
        self._verify_identity()

        prepared = []

        for document in documents:
            if not isinstance(document, str) or not document.strip():
                raise ValueError("Document must be non-empty text.")

            text = document.strip()
            key = "search_document: " + text

            if len(key) > self.client.config.max_input_chars:
                raise ValueError("Document exceeds character limit.")

            prepared.append(key)

        unique = list(dict.fromkeys(prepared))

        resolved = {}
        missing = []

        for key in unique:
            try:
                vector = self.cache.get(key)
            except ValueError:
                # A corrupt cached vector is regenerated and overwritten.
                vector = None

            if vector is None:
                missing.append(key)
            else:
                resolved[key] = vector

        cache_hits = len(resolved)
        api_batches = 0
        batch_size = self.client.config.batch_size

        for start in range(0, len(missing), batch_size):
            keys = missing[start : start + batch_size]

            self._verify_identity()

            vectors = self.client.embed_documents(
                [key.removeprefix("search_document: ") for key in keys]
            )

            self._verify_identity()

            if len(vectors) != len(keys):
                raise EmbeddingError("Embedding count mismatch.")

            entries = list(zip(keys, vectors, strict=True))

            self.cache.put_many(entries)

            for key in keys:
                vector = self.cache.get(key)

                if vector is None:
                    raise EmbeddingError("Cache write verification failed.")

                resolved[key] = vector

            api_batches += 1

        return CachedEmbeddingResult(
            vectors=[resolved[key].copy() for key in prepared],
            total_documents=len(documents),
            unique_documents=len(unique),
            cache_hits=cache_hits,
            cache_misses=len(missing),
            generated_vectors=len(missing),
            api_batches=api_batches,
        )
