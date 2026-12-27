# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `DEVTOOLKIT_WORKSPACE must be configured.` on start | The variable is unset or empty | Set it in the MCP client's server `env` block to the repository root |
| Server exits immediately; client shows no tools | `.venv` missing (`scripts/run_mcp.sh` runs `.venv/bin/python`) | Run `uv sync --frozen` in the project directory |
| `get_task_context` response has `"method": "lexical"` and a `fallback` object | Ollama not reachable or the embedding model missing | Start Ollama; `ollama pull nomic-embed-text`; check `curl http://127.0.0.1:11434/api/tags` |
| `semantic_search` or `method="semantic"` fails with an embedding error | Same as above (no fallback for explicit semantic requests) | Same as above, or use `method="lexical"` |
| First semantic call takes minutes | Cold index build (all symbols embedded once) | Expected; later calls and restarts reuse the cache. Pre-warm with `refresh_semantic_index` |
| Results do not include code you just wrote | The index is a snapshot | Call `refresh_semantic_index` (only changed symbols are re-embedded) |
| `Embedding cache is not a valid SQLite database … Delete the file to rebuild the cache.` | Corrupt cache file | Delete `~/.cache/developer-toolkit/workspace-embeddings.sqlite3`; the next call rebuilds (slow once) |
| `No searchable Python symbols found.` | Workspace has no parseable Python functions or classes (wrong path, or not a Python project) | Point `DEVTOOLKIT_WORKSPACE` at the Python repository root |
| `Workspace collection was truncated.` | More than 20 000 files under the workspace | Use a narrower workspace (for example the package directory) |
| A file is never returned | It is hidden, in an ignored directory, has a sensitive name, is not `.py`, is a symlink or is larger than 2 MiB | Intended; see [Security](SECURITY.md) |
| `Unknown tool names in DEVTOOLKIT_TOOLS` | Typo in the allow-list | Use names from [MCP tools](MCP_TOOLS.md) |
| WSL2: Ollama on Windows not reachable | Default NAT networking | Enable `networkingMode=mirrored` in `%UserProfile%\.wslconfig`, then `wsl --shutdown` |

Check the server by hand:

```bash
uv run python scripts/validate_mcp_tools.py --output /tmp/mcp-validation.json
```

It starts the server over stdio against a temporary fixture and calls every
tool (about 72 checks; add `--large-workspace PATH` for a real repository).
