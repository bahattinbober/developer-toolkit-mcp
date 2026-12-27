# Configuration

The server is configured with environment variables and is started by
`scripts/run_mcp.sh`, which runs `python -m developer_toolkit.server` from the
project's `.venv` with `PYTHONPATH=src`.

## Environment variables

| Variable | Required | Meaning |
|---|---|---|
| `DEVTOOLKIT_WORKSPACE` | yes | Repository root the server may read. Every tool is confined to it. |
| `DEVTOOLKIT_TOOLS` | no | Comma-separated allow-list of tool names (unknown names are an error at start-up). |
| `DEVTOOLKIT_TOOL_EVENT_LOG` | no | Absolute path of an opt-in benchmark event log (created 0600, `O_NOFOLLOW`; records tool names, timings, sizes and numeric argument summaries, never source or argument text). |

## Fixed limits (`ToolkitConfig` and tool code)

| Limit | Value |
|---|---|
| Files scanned per walk | 20 000 (`max_files`; the semantic index refuses a truncated walk) |
| Largest source file read | 2 MiB (`max_file_size`) |
| Context package | `max_chars` ≤ 32 000, ≤ 30 chunks, ≤ 120 lines per chunk, ≤ 8 000 chars per file |
| `search_code` | ≤ 64 MiB total read per call, bounded results and output |

## Embeddings and Ollama

- Endpoint: `http://127.0.0.1:11434` (fixed in `retrieval/embedding.py`). On
  WSL2 with Ollama on Windows, mirrored networking (`networkingMode=mirrored`
  in `.wslconfig`) makes the Windows instance reachable at this address.
- Model: `nomic-embed-text:latest` (`ollama pull nomic-embed-text`, about
  274 MB). The model's digest is part of the cache key, so changing or
  updating the model never mixes vectors.
- Transient errors are retried (3 attempts, 1 s backoff).
- Not needed for `search_code`, `extract_source` or `get_task_context` with
  `method="lexical"`; the default `rrf` method falls back to lexical
  retrieval (with a notice) if Ollama is unreachable.

## Cache

- Location: `~/.cache/developer-toolkit/workspace-embeddings.sqlite3`
  (directory 0700, file 0600). Shared by all workspaces; entries are keyed by
  content and model identity.
- Size: about 4–5 MB per 1 000 symbols (measured: 4.8 MB for the MCP Python
  SDK, 1 149 symbols).
- A corrupt cache file is reported with a clear error and is **not** deleted
  automatically; delete it yourself to rebuild. A corrupt single vector is
  regenerated.

## First-call latency

The index is built in memory on the first semantic call of a server process.
Measured cold builds (empty cache): about 55 s for the MCP Python SDK (1 149
symbols) and 6–7 minutes for OpenJarvis (about 7 000 symbols); with a warm
cache, about 1 s and 8 s. Call `refresh_semantic_index` once after
installation to pre-warm the cache.
