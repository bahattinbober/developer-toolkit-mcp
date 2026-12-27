# Architecture

Developer Intelligence Toolkit is a single-process MCP server (stdio
transport) that gives an AI agent bounded, read-only access to one Python
repository (the *workspace*). Everything runs locally; the only network
destination is a local Ollama instance used for embeddings.

```mermaid
flowchart LR
    Client["MCP client<br/>(agent)"] -- stdio JSON-RPC --> Server["server.py<br/>FastMCP"]
    Server --> Lexical["search_code / extract_source<br/>tools/"]
    Server --> Service["SemanticService<br/>semantic_service.py"]
    Service --> Engine["SemanticRetrievalEngine<br/>retrieval/semantic_engine.py"]
    Engine --> Walk["workspace walk + AST symbols<br/>retrieval/workspace.py"]
    Engine --> Cache[("SQLite embedding cache<br/>~/.cache/developer-toolkit")]
    Engine -- embed --> Ollama["Ollama<br/>nomic-embed-text"]
    Service --> Context["build_context<br/>context/engine.py"]
    Context --> Pack["scope + dependency expansion,<br/>budgeted packing"]
    Lexical & Walk & Pack --> Secure["security/secure_open.py<br/>tools/source_scope.py"]
```

## Components

| Path | Responsibility |
|---|---|
| `src/developer_toolkit/server.py` | `create_server(config)`: registers the 12 MCP tools (all with `structured_output=False`), optional tool allow-list (`DEVTOOLKIT_TOOLS`), optional event log. |
| `config.py` | `ToolkitConfig` (workspace, `max_file_size` 2 MiB, `max_files` 20 000), `from_env()` reads `DEVTOOLKIT_WORKSPACE`. |
| `security/paths.py`, `security/secure_open.py` | Workspace resolution; component-wise `O_NOFOLLOW` opening of regular files below the workspace. |
| `tools/source_scope.py`, `tools/project.py` | The one definition of what source may be read: relative `.py` paths, no hidden or ignored directories, no sensitive names; size-bounded, NUL-rejecting reads. |
| `tools/code_search.py`, `tools/source_extraction.py` | `search_code` (literal search) and `extract_source` (bounded line ranges). |
| `retrieval/workspace.py`, `retrieval/documents.py` | Walk the workspace and extract one *document* per function, method and class (AST). |
| `retrieval/document_preparation.py`, `embedding.py`, `cached_embedding.py`, `embedding_cache.py`, `model_identity.py` | Embedding text, Ollama client (retries transient errors), content-addressed SQLite cache keyed by model identity. |
| `retrieval/vector_index.py` | In-memory NumPy cosine index. |
| `retrieval/bm25.py`, `retrieval/tokenizer.py` | BM25 over the same documents (identifier-aware tokenizer: camelCase / snake_case split). |
| `retrieval/fusion.py` | Weighted reciprocal rank fusion with deterministic tie-breaking. |
| `retrieval/semantic_engine.py` | `SemanticRetrievalEngine`: builds and atomically publishes index snapshots; `search`, `rrf_search`, `select_candidates(ranking="semantic" or "rrf")`. |
| `context/` | Task analysis, scope expansion (enclosing class), static import dependency expansion, budgeted packing (`budget.py`), compact formatter. Experimental modules (`focus.py`, `call_expansion.py`, `availability.py`, diversity packing) are off by default. |
| `semantic_service.py` | One engine per server process; `context(method=...)` implements the `get_task_context` contract including the lexical fallback. |
| `benchmark_events.py` | Opt-in, privacy-preserving tool event log (no source, no arguments' text). |

## Request lifecycle: `get_task_context`

1. The MCP client calls `get_task_context(task, max_chars=12000, method="rrf", ...)`.
2. `SemanticService.context` validates arguments (task ≤ 10 000 characters,
   `max_chars` ≤ 32 000, `candidate_limit` ≤ 100, `max_chunks` ≤ 30).
3. If the index is not built yet, the engine builds it (first call can take
   minutes on a large repository; see [Configuration](CONFIGURATION.md)). If
   the embedding server is unreachable and the method is the default `rrf`,
   the service falls back to lexical retrieval and says so in the response.
4. Candidate ranking (`rrf`): the query is embedded once; the top 500
   semantic hits and the top 500 BM25 hits are fused with RRF (k = 60); the
   first `candidate_limit` (50) become candidates. See [Retrieval](RETRIEVAL.md).
5. Scope expansion adds enclosing classes of the top 3 candidates; if the
   workspace has `src/`, a static import graph adds related modules.
6. Packing reads each candidate's lines through the secure reader and adds
   chunks in rank order until the character budget, the chunk limit (20) or
   the per-file limit (8 000 characters) is reached. Chunks are at most 120
   lines; whitespace-only residue is skipped.
7. The compact formatter returns JSON: chunks (`file`, `symbol`, `lines`,
   `code`, `truncated`), budget usage, error counters, related modules and a
   notice that source is untrusted data.

## Index lifecycle

- **Build**: walk (bounded by `max_files`), parse, prepare one embedding text
  per symbol, embed cache misses in batches, build the vector index, publish
  the snapshot atomically. A failed build leaves the previous snapshot in use.
- **Refresh**: `refresh_semantic_index` rebuilds from scratch; unchanged
  symbol texts are served from the cache, so only changed symbols are
  embedded. The index is **not** refreshed automatically when files change.
- **BM25**: built lazily once per snapshot, so it always matches the
  semantic index it is fused with.

## Concurrency

One `RLock` serializes service operations; snapshot publication is atomic,
so searches during a refresh use the previous snapshot. Measured: 58
concurrent searches during a refresh, 0 errors (`STAGE33_INDEXING_REPORT_TR.md`).

## What is not in the architecture

No background file watcher, no persistent vector index (vectors are cached,
the index is rebuilt in memory), no languages other than Python, no code
execution, no remote services.
