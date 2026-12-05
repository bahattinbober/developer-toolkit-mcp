"""Build and inspect a real workspace semantic index."""

import argparse
import time
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.ranking import is_test_file
from developer_toolkit.retrieval.cached_embedding import (
    CachedEmbeddingService,
)
from developer_toolkit.retrieval.document_preparation import (
    prepare_documents,
)
from developer_toolkit.retrieval.embedding import (
    EmbeddingConfig,
    OllamaEmbeddingClient,
)
from developer_toolkit.retrieval.embedding_cache import EmbeddingCache
from developer_toolkit.retrieval.model_identity import (
    resolve_model_identity,
)
from developer_toolkit.retrieval.vector_index import VectorIndex
from developer_toolkit.retrieval.workspace import collect_documents

QUERIES = [
    "Recognize Radeon graphics hardware on the local machine",
    "Calculate how many tokens a conversation will consume before inference",
    "Periodically receive incoming messages from an IMAP mailbox",
    "Find scheduled jobs whose execution time has arrived",
    "Learn reusable capabilities from previous agent execution traces",
]


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--workspace",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--include-tests",
        action="store_true",
    )

    args = parser.parse_args()

    total_start = time.perf_counter()

    config = ToolkitConfig(
        workspace=args.workspace.resolve(),
    )

    start = time.perf_counter()

    collection = collect_documents(config)

    documents = collection.documents

    if not args.include_tests:
        documents = [doc for doc in documents if not is_test_file(doc.file)]

    chunks = prepare_documents(documents)

    preparation_time = time.perf_counter() - start

    print("WORKSPACE:", config.workspace)
    print("DOCUMENTS:", len(documents))
    print("CHUNKS:", len(chunks))
    print("PARSE ERRORS:", collection.parse_errors)
    print("READ ERRORS:", collection.read_errors)
    print("COLLECTION TRUNCATED:", collection.truncated)
    print("PREPARATION SECONDS:", round(preparation_time, 3))

    if collection.truncated or not chunks:
        raise RuntimeError("Incomplete or empty collection.")

    client = OllamaEmbeddingClient(EmbeddingConfig(batch_size=16))

    identity = resolve_model_identity(client.config)

    print("MODEL:", identity.model)
    print("DIGEST:", identity.digest)

    cache_path = (
        Path.home() / ".cache" / "developer-toolkit" / "workspace-embeddings.sqlite3"
    )

    vectors = []
    total_hits = 0
    total_misses = 0
    total_batches = 0

    start = time.perf_counter()

    with EmbeddingCache(cache_path, identity) as cache:
        service = CachedEmbeddingService(client, cache)

        for offset in range(0, len(chunks), 256):
            batch = chunks[offset : offset + 256]

            result = service.embed_documents([chunk.text for chunk in batch])

            vectors.extend(result.vectors)

            total_hits += result.cache_hits
            total_misses += result.cache_misses
            total_batches += result.api_batches

            completed = len(vectors)
            elapsed = time.perf_counter() - start
            rate = completed / elapsed
            remaining = (len(chunks) - completed) / rate

            print(
                f"PROGRESS: {completed}/{len(chunks)} "
                f"({completed / len(chunks) * 100:.1f}%) | "
                f"hits={total_hits} | "
                f"misses={total_misses} | "
                f"ETA={remaining:.1f}s",
                flush=True,
            )

        stored_vectors = cache.count()

    embedding_time = time.perf_counter() - start

    start = time.perf_counter()

    index = VectorIndex(
        chunks,
        vectors,
        dimensions=identity.dimensions,
    )

    index_time = time.perf_counter() - start

    del vectors

    print("\n" + "=" * 65)
    print("INDEX SUMMARY")
    print("INDEX SIZE:", index.size)
    print("CACHE HITS:", total_hits)
    print("CACHE MISSES:", total_misses)
    print("API BATCHES:", total_batches)
    print("STORED VECTORS:", stored_vectors)
    print("EMBEDDING SECONDS:", round(embedding_time, 3))
    print("INDEX BUILD SECONDS:", round(index_time, 3))
    print("MATRIX MiB:", round(index.memory_bytes / 1024**2, 2))
    print("CACHE MiB:", round(cache_path.stat().st_size / 1024**2, 2))

    for query in QUERIES:
        if resolve_model_identity(client.config) != identity:
            raise RuntimeError("Embedding model changed.")

        start = time.perf_counter()

        query_vector = client.embed_query(query)

        query_time = time.perf_counter() - start

        if resolve_model_identity(client.config) != identity:
            raise RuntimeError("Embedding model changed.")

        start = time.perf_counter()

        hits = index.search(query_vector, limit=10)

        search_time = time.perf_counter() - start

        print("\n" + "=" * 65)
        print("QUERY:", query)
        print("QUERY EMBEDDING MS:", round(query_time * 1000, 3))
        print("VECTOR SEARCH MS:", round(search_time * 1000, 3))

        for rank, hit in enumerate(hits, 1):
            print(
                f"{rank:2}. {hit.score:.6f} | "
                f"{hit.chunk.qualified_name} | "
                f"{hit.chunk.file}"
            )

    print("\nTOTAL SECONDS:", round(time.perf_counter() - total_start, 3))

    print("SEMANTIC INDEX: PASS")


if __name__ == "__main__":
    main()
