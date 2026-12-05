"""Reusable semantic retrieval engine for local workspaces."""

import time
from dataclasses import asdict, dataclass
from pathlib import Path
from threading import RLock

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.ranking import is_test_file
from developer_toolkit.retrieval.cached_embedding import (
    CachedEmbeddingService,
)
from developer_toolkit.retrieval.document_preparation import (
    prepare_documents,
)
from developer_toolkit.retrieval.documents import SemanticDocument
from developer_toolkit.retrieval.embedding import (
    EmbeddingConfig,
    EmbeddingError,
    OllamaEmbeddingClient,
)
from developer_toolkit.retrieval.embedding_cache import (
    CacheIdentity,
    EmbeddingCache,
)
from developer_toolkit.retrieval.model_identity import (
    resolve_model_identity,
)
from developer_toolkit.retrieval.vector_index import VectorIndex
from developer_toolkit.retrieval.workspace import collect_documents
from developer_toolkit.security.paths import resolve_workspace


@dataclass(frozen=True)
class SemanticSearchResult:
    document: SemanticDocument
    score: float
    rank: int


@dataclass(frozen=True)
class IndexStatistics:
    documents: int
    chunks: int
    scanned_files: int
    analyzed_files: int
    skipped_files: int
    parse_errors: int
    read_errors: int
    truncated: bool
    cache_hits: int
    cache_misses: int
    api_batches: int
    matrix_bytes: int
    build_seconds: float


@dataclass(frozen=True)
class IndexSnapshot:
    identity: CacheIdentity
    documents: dict[str, SemanticDocument]
    index: VectorIndex
    statistics: IndexStatistics


class SemanticRetrievalEngine:
    """Maintain a reusable semantic index for one workspace."""

    def __init__(
        self,
        config: ToolkitConfig,
        cache_path: Path | None = None,
        embedding_config: EmbeddingConfig | None = None,
        include_tests: bool = False,
    ):
        self.config = config
        self.workspace = resolve_workspace(config.workspace)

        self.cache_path = (
            Path(cache_path).expanduser()
            if cache_path is not None
            else (
                Path.home()
                / ".cache"
                / "developer-toolkit"
                / "workspace-embeddings.sqlite3"
            )
        )

        self.client = OllamaEmbeddingClient(
            embedding_config or EmbeddingConfig(batch_size=16)
        )

        self.include_tests = include_tests
        self._snapshot: IndexSnapshot | None = None
        self._lock = RLock()
        self._refresh_lock = RLock()
        self._generation = 0

    @property
    def ready(self) -> bool:
        with self._lock:
            return self._snapshot is not None

    def refresh(self) -> IndexStatistics:
        """Build a new index and publish it after success."""

        with self._refresh_lock:
            return self._build_snapshot()

    def _build_snapshot(self) -> IndexStatistics:
        start = time.perf_counter()

        collection = collect_documents(self.config)

        if collection.truncated:
            raise RuntimeError("Workspace collection was truncated.")

        documents = [
            document
            for document in collection.documents
            if self.include_tests or not is_test_file(document.file)
        ]

        if not documents:
            raise RuntimeError("No searchable Python symbols found.")

        chunks = prepare_documents(documents)

        identity = resolve_model_identity(self.client.config)

        vectors = []
        cache_hits = 0
        cache_misses = 0
        api_batches = 0

        with EmbeddingCache(self.cache_path, identity) as cache:
            service = CachedEmbeddingService(self.client, cache)

            for offset in range(0, len(chunks), 256):
                batch = chunks[offset : offset + 256]

                result = service.embed_documents([chunk.text for chunk in batch])

                vectors.extend(result.vectors)

                cache_hits += result.cache_hits
                cache_misses += result.cache_misses
                api_batches += result.api_batches

        index = VectorIndex(
            chunks,
            vectors,
            dimensions=identity.dimensions,
        )

        del vectors

        document_map = {document.document_id: document for document in documents}

        if len(document_map) != len(documents):
            raise RuntimeError("Duplicate document IDs.")

        if resolve_model_identity(self.client.config) != identity:
            raise EmbeddingError("Embedding model changed during refresh.")

        statistics = IndexStatistics(
            documents=len(documents),
            chunks=len(chunks),
            scanned_files=collection.scanned_files,
            analyzed_files=collection.analyzed_files,
            skipped_files=collection.skipped_files,
            parse_errors=collection.parse_errors,
            read_errors=collection.read_errors,
            truncated=collection.truncated,
            cache_hits=cache_hits,
            cache_misses=cache_misses,
            api_batches=api_batches,
            matrix_bytes=index.memory_bytes,
            build_seconds=round(time.perf_counter() - start, 6),
        )

        snapshot = IndexSnapshot(
            identity=identity,
            documents=document_map,
            index=index,
            statistics=statistics,
        )

        with self._lock:
            self._snapshot = snapshot
            self._generation += 1

        return statistics

    def _get_snapshot(self) -> IndexSnapshot:
        with self._lock:
            if self._snapshot is None:
                raise RuntimeError("Semantic index is not ready. Call refresh() first.")

            return self._snapshot

    def search(
        self,
        query: str,
        limit: int = 20,
    ) -> list[SemanticSearchResult]:
        """Search the current index without rescanning files."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must be non-empty text.")

        if not 1 <= limit <= 500:
            raise ValueError("Invalid search limit.")

        snapshot = self._get_snapshot()

        if resolve_model_identity(self.client.config) != snapshot.identity:
            raise EmbeddingError("Embedding model changed. Refresh required.")

        query_vector = self.client.embed_query(query)

        if resolve_model_identity(self.client.config) != snapshot.identity:
            raise EmbeddingError("Embedding model changed during search.")

        hits = snapshot.index.search(
            query_vector,
            limit=limit,
            unique_documents=True,
        )

        return [
            SemanticSearchResult(
                document=snapshot.documents[hit.chunk.document_id],
                score=hit.score,
                rank=rank,
            )
            for rank, hit in enumerate(hits, 1)
        ]

    def select_candidates(
        self,
        query: str,
        limit: int = 50,
    ) -> dict:
        """Convert semantic hits to context candidates."""

        hits = self.search(query, limit=limit)

        candidates = []

        for hit in hits:
            document = hit.document

            candidates.append(
                {
                    "file": document.file,
                    "name": document.name,
                    "qualified_name": document.qualified_name,
                    "kind": document.kind,
                    "line": document.start_line,
                    "end_line": document.end_line,
                    "parent": (document.qualified_name.rpartition(".")[0] or None),
                    "is_async": document.signature.startswith("async def "),
                    "score": 1000 - hit.rank,
                    "semantic_score": hit.score,
                    "rank": hit.rank,
                    "reasons": ["semantic_similarity"],
                }
            )

        return {
            "workspace": str(self.workspace),
            "task": query,
            "method": "semantic",
            "returned_candidates": len(candidates),
            "candidates": candidates,
        }

    def status(self) -> dict:
        """Return the current index state."""

        with self._lock:
            snapshot = self._snapshot

            return {
                "workspace": str(self.workspace),
                "ready": snapshot is not None,
                "generation": self._generation,
                "include_tests": self.include_tests,
                "model": self.client.config.model,
                "model_digest": (
                    snapshot.identity.digest if snapshot is not None else None
                ),
                "statistics": (
                    asdict(snapshot.statistics) if snapshot is not None else None
                ),
            }
