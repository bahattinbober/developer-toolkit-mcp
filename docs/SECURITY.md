# Security model

The server gives an AI agent read access to one repository. It is designed
so that a confused or manipulated agent cannot read outside that repository,
cannot read files marked sensitive, cannot execute code and cannot exhaust
the machine. It is not a sandbox for untrusted *servers*: it assumes the
person who starts it chose the workspace.

## Boundaries

| Threat | Control | Where |
|---|---|---|
| Path traversal (`..`, absolute paths) | Paths must be relative and resolve below the workspace | `security/paths.py`, `tools/source_scope.py` |
| Symlink escape | Every path component opened with `O_NOFOLLOW`; symlinked files and directories are skipped by walks | `security/secure_open.py`, `retrieval/workspace.py` |
| Hidden / tool directories | Dot-directories and `IGNORED_DIRS` (`.git`, `.venv`, `node_modules`, `__pycache__`, `dist`, `build`, …) are never read | `tools/project.py` |
| Sensitive files | `SENSITIVE_NAMES` (`secrets.py`, `credentials.py`, `private_key.py`, `local_settings.py`, case-insensitive) and dot-files such as `.env` are excluded from every reader | `tools/source_scope.py` |
| Non-source files | Source tools read `.py` files only; NUL bytes are rejected | `tools/source_scope.py` |
| Resource exhaustion | Bounded file count, file size, total bytes per search, results, output size, context budget and chunk counts | `config.py`, tool modules |
| Code execution | No tool executes repository code or shell commands; analysis is AST parsing and text reading | — |
| Prompt injection via repository text | Responses label source as untrusted data; the server never interprets repository text as instructions | formatter, tool descriptions |
| Data exfiltration | No network access except the local Ollama endpoint; source is sent only to Ollama for embeddings | `retrieval/embedding.py` |
| Logging | The opt-in event log records counts and sizes only, never source, outputs, argument text or environment | `benchmark_events.py` |
| Cache | 0700 directory, 0600 file, `O_NOFOLLOW`; corrupt files produce an error instead of silent deletion | `retrieval/embedding_cache.py` |

These controls are covered by the test suite (path, symlink, sensitive-name,
size and NUL tests) and by `scripts/validate_mcp_tools.py`, which exercises
every tool over stdio against an edge-case fixture.

## Residual risks

- **Prompt injection is mitigated, not prevented.** A malicious comment in
  the repository is returned to the agent like any other source. The agent
  and its client decide what to do with it.
- **Sensitive data in ordinary `.py` files** (hard-coded keys in
  `settings.py`, for example) is readable: the exclusion list is by file
  name, not by content.
- **The embedding server sees source text.** Use a local Ollama instance you
  control.
- **Ollama on another host**: the endpoint is fixed to `127.0.0.1`; on WSL2
  with mirrored networking this is the Windows host's Ollama.
- **Dependencies**: `mcp` and `numpy` (and their transitive dependencies)
  are trusted; versions are locked in `uv.lock`.
- No formal audit or penetration test has been performed.

Report vulnerabilities as described in [SECURITY.md](../SECURITY.md).
