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
| Code execution | No tool executes repository code or shell commands; analysis is AST parsing and text reading. The launcher runs Python with `-P` / `PYTHONSAFEPATH=1`, so modules in the working directory (often the workspace) are never imported | `scripts/run_mcp.sh`, `tests/test_launcher_safe_path.py` |
| Check-then-open races | All file contents are read through component-wise `O_NOFOLLOW`, non-blocking opens (`read_workspace_bytes`), so a file swapped for a symlink or FIFO is refused | `security/secure_open.py` |
| Symlinked `src/` | Not walked for dependency expansion (`dependency_status: source_root_unsupported`); the rest of the context is returned | `context/engine.py` |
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
- **Sensitive data in ordinary `.py` files is readable.** The exclusion list
  is four exact file names (case-insensitive); `secret.py`,
  `credentials_dev.py`, `settings.py` or files in a `secrets/` directory are
  ordinary source. Do not rely on the toolkit to hide secrets.
- **Hard links** inside the workspace that point to files elsewhere are read
  like any regular file (git cannot create them; someone must have prepared
  the tree).
- **Paths and host name reach the model**: `analyze_project` and
  `detect_tech_stack` report the absolute workspace path, `get_system_info`
  the host name. Hide these tools with `DEVTOOLKIT_TOOLS` if that matters.
  Absolute paths in the fallback reason are redacted.
- **Synchronous tools** (`search_code`, `extract_source`, `analyze_project`,
  `detect_tech_stack`) run on the server's event loop; a slow call delays
  others. All are bounded (files, bytes, output).
- **The embedding server sees source text.** Use a local Ollama instance you
  control.
- **Ollama on another host**: the endpoint is fixed to `127.0.0.1`; on WSL2
  with mirrored networking this is the Windows host's Ollama.
- **Dependencies**: `mcp` and `numpy` (and their transitive dependencies)
  are trusted; versions are locked in `uv.lock`.
- An independent AI-agent security review (Stage 35) found one high-severity
  issue (working-directory module import by the launcher) and several
  low-severity ones; the high and four low ones were fixed with regression
  tests (`STAGE35_FINAL_QA_TR.md`). No formal human audit or penetration test
  has been performed.

Report vulnerabilities as described in [SECURITY.md](../SECURITY.md).
