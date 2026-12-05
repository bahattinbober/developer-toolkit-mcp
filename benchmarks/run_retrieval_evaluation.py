"""Compare candidate retrieval methods on a shared task set."""

import argparse
import json
import subprocess
import time
from pathlib import Path

from retrieval_metrics import (
    evaluate_retrieval,
    summarize_retrieval,
)

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.candidate_selector import (
    select_candidates,
)
from developer_toolkit.context.ranking import is_test_file
from developer_toolkit.context.task_analyzer import analyze_task
from developer_toolkit.retrieval.bm25 import BM25Index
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
from developer_toolkit.retrieval.embedding_cache import (
    EmbeddingCache,
)
from developer_toolkit.retrieval.model_identity import (
    resolve_model_identity,
)
from developer_toolkit.retrieval.vector_index import VectorIndex
from developer_toolkit.retrieval.workspace import collect_documents


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--workspace", type=Path, required=True)

    parser.add_argument("--output", type=Path, required=True)

    parser.add_argument("--include-tests", action="store_true")

    args = parser.parse_args()

    config = ToolkitConfig(workspace=args.workspace.resolve(strict=True))

    cases = json.loads(
        Path(__file__).with_name("evaluation_cases.json").read_text(encoding="utf-8")
    )

    revision = subprocess.run(
        [
            "git",
            "-C",
            str(config.workspace),
            "rev-parse",
            "HEAD",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    ).stdout.strip()

    preparation_start = time.perf_counter()

    collection = collect_documents(config)

    if collection.truncated:
        raise RuntimeError("Collection truncated.")

    all_documents = collection.documents

    production = [doc for doc in all_documents if not is_test_file(doc.file)]

    available = {(doc.file, doc.qualified_name) for doc in production}

    for case in cases:
        for file, symbol in case["targets"]:
            target = (f"src/openjarvis/{file}", symbol)

            if target not in available:
                raise RuntimeError(f"Target missing from corpus: {target}")

    bm25_all = BM25Index(all_documents)
    bm25_production = BM25Index(production)

    client = OllamaEmbeddingClient(EmbeddingConfig(batch_size=16))

    identity = resolve_model_identity(client.config)

    cache_path = (
        Path.home() / ".cache" / "developer-toolkit" / "workspace-embeddings.sqlite3"
    )

    semantic_indexes = {}
    index_stats = {}

    corpora = {
        "semantic_production": production,
    }

    if args.include_tests:
        corpora["semantic_all"] = all_documents

    with EmbeddingCache(cache_path, identity) as cache:
        service = CachedEmbeddingService(client, cache)

        for method, documents in corpora.items():
            start = time.perf_counter()

            chunks = prepare_documents(documents)

            vectors = []
            hits = 0
            misses = 0
            batches = 0

            for offset in range(0, len(chunks), 256):
                result = service.embed_documents(
                    [chunk.text for chunk in chunks[offset : offset + 256]]
                )

                vectors.extend(result.vectors)

                hits += result.cache_hits
                misses += result.cache_misses
                batches += result.api_batches

                print(
                    method,
                    f"{len(vectors)}/{len(chunks)}",
                    f"hits={hits}",
                    f"misses={misses}",
                    flush=True,
                )

            semantic_indexes[method] = VectorIndex(
                chunks,
                vectors,
                dimensions=identity.dimensions,
            )

            del vectors

            index_stats[method] = {
                "documents": len(documents),
                "chunks": len(chunks),
                "cache_hits": hits,
                "cache_misses": misses,
                "api_batches": batches,
                "build_seconds": (time.perf_counter() - start),
            }

    preparation_seconds = time.perf_counter() - preparation_start

    client.embed_query("Warm up retrieval benchmark")

    methods = [
        "ranked",
        "bm25_all",
        "bm25_production",
        *semantic_indexes,
    ]

    report = {
        "workspace_revision": revision,
        "model": identity.model,
        "model_digest": identity.digest,
        "dimensions": identity.dimensions,
        "limit": 50,
        "preparation_seconds": preparation_seconds,
        "all_documents": len(all_documents),
        "production_documents": len(production),
        "parse_errors": collection.parse_errors,
        "read_errors": collection.read_errors,
        "indexes": index_stats,
        "results": [],
        "summaries": {},
    }

    total = len(cases) * len(methods)

    for case in cases:
        task = case["task"]

        targets = [
            (f"src/openjarvis/{file}", symbol) for file, symbol in case["targets"]
        ]

        for method in methods:
            start = time.perf_counter()

            embedding_ms = None
            search_ms = None

            if method == "ranked":
                selection = select_candidates(
                    config,
                    analyze_task(task),
                    limit=50,
                )

                pairs = [
                    (
                        item["file"],
                        item["qualified_name"],
                    )
                    for item in selection["candidates"]
                ]

            elif method.startswith("bm25"):
                index = bm25_all if method == "bm25_all" else bm25_production

                pairs = [
                    (
                        hit.document.file,
                        hit.document.qualified_name,
                    )
                    for hit in index.search(task, limit=50)
                ]

            else:
                if resolve_model_identity(client.config) != identity:
                    raise RuntimeError("Model changed.")

                embedding_start = time.perf_counter()

                query_vector = client.embed_query(task)

                embedding_ms = (time.perf_counter() - embedding_start) * 1000

                if resolve_model_identity(client.config) != identity:
                    raise RuntimeError("Model changed.")

                search_start = time.perf_counter()

                hits = semantic_indexes[method].search(
                    query_vector,
                    limit=50,
                )

                search_ms = (time.perf_counter() - search_start) * 1000

                pairs = [
                    (
                        hit.chunk.file,
                        hit.chunk.qualified_name,
                    )
                    for hit in hits
                ]

            elapsed = (time.perf_counter() - start) * 1000

            metrics = evaluate_retrieval(pairs, targets)

            row = {
                "id": case["id"],
                "category": case["category"],
                "method": method,
                **metrics,
                "latency_ms": elapsed,
                "embedding_ms": embedding_ms,
                "search_ms": search_ms,
                "top_50": pairs,
            }

            report["results"].append(row)

            print(
                f"[{len(report['results'])}/{total}]",
                case["id"],
                method,
                "ranks:",
                metrics["ranks"],
                "recall:",
                metrics["recall_at_50"],
                "ms:",
                round(elapsed, 2),
                flush=True,
            )

    categories = sorted({case["category"] for case in cases})

    for method in methods:
        rows = [row for row in report["results"] if row["method"] == method]

        report["summaries"][method] = {
            "overall": summarize_retrieval(rows),
            **{
                category: summarize_retrieval(
                    [row for row in rows if row["category"] == category]
                )
                for category in categories
            },
        }

    args.output.parent.mkdir(parents=True, exist_ok=True)

    args.output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nOVERALL SUMMARY")

    for method, summary in report["summaries"].items():
        print(method)
        print(json.dumps(summary["overall"], indent=2))

    print("\nREPORT:", args.output)
    print("RETRIEVAL EVALUATION: PASS")


if __name__ == "__main__":
    main()
