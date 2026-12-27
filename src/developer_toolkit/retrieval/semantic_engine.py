"""Reusable semantic retrieval engine for local workspaces."""

import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from threading import RLock

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.ranking import is_test_file
from developer_toolkit.retrieval.bm25 import BM25Index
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
from developer_toolkit.retrieval.fusion import reciprocal_rank_fusion
from developer_toolkit.retrieval.model_identity import (
    resolve_model_identity,
)
from developer_toolkit.retrieval.vector_index import VectorIndex
from developer_toolkit.retrieval.windows import WindowConfig, build_windows
from developer_toolkit.retrieval.workspace import collect_documents
from developer_toolkit.security.paths import resolve_workspace

REPRESENTATIONS = ("symbol", "window")

RANKINGS = ("semantic", "rrf")
"""Candidate rankings: ``semantic`` (embedding similarity only) and ``rrf``
(reciprocal rank fusion of embedding similarity and BM25 over the same
symbol documents)."""


@dataclass(frozen=True)
class RRFConfig:
    """Reciprocal rank fusion parameters (Stage 33 validated values).

    ``k`` is the RRF damping constant; ``depth`` is how many hits of each
    ranking take part in the fusion.
    """

    k: int = 60
    depth: int = 500

    def __post_init__(self) -> None:
        if not 1 <= self.k <= 10000:
            raise ValueError("RRF k must be between 1 and 10000.")

        if not 1 <= self.depth <= 500:
            raise ValueError("RRF depth must be between 1 and 500.")


@dataclass(frozen=True)
class SemanticSearchResult:
    document: SemanticDocument
    score: float
    rank: int
    # Line range of the best-matching embedding input (the whole symbol span
    # in symbol mode, the matched window in window mode).
    match_start_line: int = 0
    match_end_line: int = 0
    match_index: int = 0
    match_count: int = 1
    match_partial_line: bool = False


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
    built_at: float = 0.0
    bm25: list[BM25Index] = field(default_factory=list, repr=False, compare=False)


class SemanticRetrievalEngine:
    """Maintain a reusable semantic index for one workspace."""

    def __init__(
        self,
        config: ToolkitConfig,
        cache_path: Path | None = None,
        embedding_config: EmbeddingConfig | None = None,
        include_tests: bool = False,
        representation: str = "symbol",
        window_config: WindowConfig | None = None,
        rrf_config: RRFConfig | None = None,
    ):
        if representation not in REPRESENTATIONS:
            raise ValueError("Unknown document representation.")

        if window_config is not None and representation != "window":
            raise ValueError("window_config requires window representation.")

        self.representation = representation
        self.rrf_config = rrf_config or RRFConfig()
        self.window_config = (
            (window_config or WindowConfig()) if representation == "window" else None
        )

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

        windowed = self.representation == "window"
        collection = collect_documents(self.config, keep_source_lines=windowed)

        if collection.truncated:
            raise RuntimeError("Workspace collection was truncated.")

        documents = [
            document
            for document in collection.documents
            if self.include_tests or not is_test_file(document.file)
        ]

        if not documents:
            raise RuntimeError("No searchable Python symbols found.")

        if windowed:
            chunks = build_windows(
                documents,
                collection.source_lines,
                self.window_config,
            )
        else:
            chunks = prepare_documents(documents)

        collection.source_lines.clear()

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
            built_at=time.time(),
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
                match_start_line=hit.chunk.start_line,
                match_end_line=hit.chunk.end_line,
                match_index=hit.chunk.chunk_index,
                match_count=hit.chunk.total_chunks,
                match_partial_line=hit.chunk.partial_line,
            )
            for rank, hit in enumerate(hits, 1)
        ]

    def _bm25(self, snapshot: IndexSnapshot) -> BM25Index:
        """BM25 over the snapshot's documents, built once per snapshot.

        Documents are ordered by (file, start line, id) so ties break the
        same way on every build.
        """

        with self._lock:
            if not snapshot.bm25:
                snapshot.bm25.append(
                    BM25Index(
                        sorted(
                            snapshot.documents.values(),
                            key=lambda d: (d.file, d.start_line, d.document_id),
                        )
                    )
                )

            return snapshot.bm25[0]

    def rrf_search(
        self, query: str, limit: int = 50
    ) -> list[tuple[SemanticDocument, dict]]:
        """Fuse embedding and BM25 rankings of the current snapshot.

        Returns (document, details) pairs in fused order; details carry the
        fused score, per-method ranks and the semantic similarity when the
        document was in the semantic ranking.
        """

        if not 1 <= limit <= 500:
            raise ValueError("Invalid search limit.")

        snapshot = self._get_snapshot()
        depth = self.rrf_config.depth

        semantic_hits = self.search(query, limit=depth)
        lexical_hits = self._bm25(snapshot).search(query, limit=depth)

        similarity = {hit.document.document_id: hit.score for hit in semantic_hits}

        # Fusion keys are (file, document id): unique even when two symbols
        # share a qualified name (property getter/setter).
        fused = reciprocal_rank_fusion(
            {
                "semantic": [
                    (h.document.file, h.document.document_id) for h in semantic_hits
                ],
                "bm25": [
                    (h.document.file, h.document.document_id) for h in lexical_hits
                ],
            },
            k=self.rrf_config.k,
            limit=limit,
        )

        return [
            (
                snapshot.documents[hit.qualified_name],
                {
                    "rrf_score": hit.score,
                    "ranks": hit.ranks,
                    "semantic_score": similarity.get(hit.qualified_name),
                },
            )
            for hit in fused
        ]

    def select_candidates(
        self,
        query: str,
        limit: int = 50,
        ranking: str = "semantic",
    ) -> dict:
        """Convert ranked hits to context candidates.

        ``ranking`` is ``semantic`` (embedding similarity) or ``rrf``
        (embedding similarity fused with BM25; symbol representation only).
        """

        if ranking not in RANKINGS:
            raise ValueError("Unknown candidate ranking.")

        if ranking == "rrf":
            return self._select_rrf(query, limit)

        hits = self.search(query, limit=limit)

        candidates = []

        for hit in hits:
            document = hit.document
            match = {}

            if self.representation == "window":
                match = {
                    "match_start_line": hit.match_start_line,
                    "match_end_line": hit.match_end_line,
                    "match_window": [hit.match_index + 1, hit.match_count],
                    "match_partial_line": hit.match_partial_line,
                }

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
                    **match,
                }
            )

        return {
            "workspace": str(self.workspace),
            "task": query,
            "method": "semantic",
            "returned_candidates": len(candidates),
            "candidates": candidates,
        }

    def _select_rrf(self, query: str, limit: int) -> dict:
        if self.representation != "symbol":
            raise ValueError("RRF ranking requires the symbol representation.")

        candidates = []

        for rank, (document, details) in enumerate(
            self.rrf_search(query, limit=limit), 1
        ):
            reasons = [
                "semantic_similarity" if method == "semantic" else "bm25_match"
                for method in details["ranks"]
            ]

            candidate = {
                "file": document.file,
                "name": document.name,
                "qualified_name": document.qualified_name,
                "kind": document.kind,
                "line": document.start_line,
                "end_line": document.end_line,
                "parent": (document.qualified_name.rpartition(".")[0] or None),
                "is_async": document.signature.startswith("async def "),
                "score": 1000 - rank,
                "rrf_score": details["rrf_score"],
                "rank": rank,
                "reasons": reasons,
            }

            if details["semantic_score"] is not None:
                candidate["semantic_score"] = details["semantic_score"]

            candidates.append(candidate)

        return {
            "workspace": str(self.workspace),
            "task": query,
            "method": "rrf",
            "returned_candidates": len(candidates),
            "candidates": candidates,
        }

    def snapshot_info(self) -> dict:
        """Representation and build time of the published index."""

        with self._lock:
            snapshot = self._snapshot

        return {
            "representation": self.representation,
            "window_config": (
                asdict(self.window_config) if self.window_config else None
            ),
            "generation": self._generation,
            "built_at": snapshot.built_at if snapshot is not None else None,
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
