# Developer Intelligence Toolkit (MCP)

A local-first [Model Context Protocol](https://modelcontextprotocol.io) server
that helps AI coding agents find and read the relevant code in a large Python
repository: literal search, bounded source extraction, local semantic search
over functions/classes/methods, and a one-call "task context" that returns
bounded source excerpts for a natural-language question.

Everything runs on your machine. Source code is never sent anywhere except to a
local [Ollama](https://ollama.com) instance for embeddings (semantic tools only).

> Status: **v1.0.0rc1**. With Claude Code no token or tool-call savings were
> measured (see below); benefits elsewhere are modest and task-dependent; read
> [Verified results](#verified-results) and [Limitations](#limitations) before
> relying on it.

## Requirements

- Linux or WSL2 (developed and tested on Ubuntu 24.04 / WSL2; macOS untested,
  Windows-native unsupported: the server relies on `O_NOFOLLOW` and a bash
  launcher).
- Python ≥ 3.11 and [`uv`](https://docs.astral.sh/uv/).
- Optional, for `semantic_search`, `get_task_context` (default mode) and
  `refresh_semantic_index`: Ollama on `http://127.0.0.1:11434` with
  `nomic-embed-text:latest` (`ollama pull nomic-embed-text`, ~274 MB). All
  other tools, and `get_task_context` with `method: "lexical"`, work without
  Ollama.

## Install

```bash
git clone <this repository> developer-toolkit-mcp
cd developer-toolkit-mcp
uv sync --frozen          # creates .venv with the locked dependencies
uv run python -m pytest -q   # optional: ~1570 tests, ~20 s, no network/Ollama needed
```

The server is started by `scripts/run_mcp.sh`, which needs one environment
variable: `DEVTOOLKIT_WORKSPACE`, the repository the agent may read. Every
tool is confined to that directory.

## Use with Claude Code

Add the server for one repository (stored in that project's local Claude Code
config; nothing else is changed):

```bash
cd /path/to/your/repo
claude mcp add devtoolkit --scope local \
  --env DEVTOOLKIT_WORKSPACE="$PWD" \
  -- /bin/bash /absolute/path/to/developer-toolkit-mcp/scripts/run_mcp.sh
claude mcp list           # should show: devtoolkit: ... - ✔ Connected
```

Remove it again with `claude mcp remove devtoolkit --scope local`.

Alternatively, without touching any Claude Code configuration, pass a config
file per session:

```json
{"mcpServers": {"devtoolkit": {"type": "stdio", "command": "/bin/bash",
  "args": ["/absolute/path/to/developer-toolkit-mcp/scripts/run_mcp.sh"],
  "env": {"DEVTOOLKIT_WORKSPACE": "/path/to/your/repo"}}}}
```

```bash
claude --mcp-config devtoolkit.json
```

Optional: expose only some tools with `DEVTOOLKIT_TOOLS` (comma-separated
names; unknown names stop the server). Every exposed tool's schema is sent with
each model request, so fewer tools means less context, e.g.
`--env DEVTOOLKIT_TOOLS=search_code,extract_source,semantic_search,get_task_context`
(≈3.8k instead of ≈5.6k schema characters).

Any other MCP client that can launch a stdio server works the same way:
command `/bin/bash`, argument `scripts/run_mcp.sh`, environment
`DEVTOOLKIT_WORKSPACE`.

## Tools

All outputs are bounded and say when they were truncated. Paths are
workspace-relative. Code tools read only `.py` files and never follow
symlinks, read dot-files/dot-directories (e.g. `.env`, `.git`), the sensitive
names `secrets.py`, `credentials.py`, `private_key.py`, `local_settings.py`
(case-insensitive), or ignored directories (`.venv`, `venv`, `node_modules`,
`build`, `dist`, caches, …).

| Tool | Purpose | Needs Ollama |
|---|---|---|
| `search_code` | Literal (not regex) substring search, case-insensitive by default; optional `path` = directory or single `.py` file; deterministic order; ≤ 200 results, ≤ 32 000 output chars. | no |
| `extract_source` | Read a line range of a `.py` file (default ≤ 200 lines / 16 000 chars; max 500 / 32 000). | no |
| `semantic_search` | Natural-language search over functions, classes and methods; returns ranked names, files and line ranges (no code). | yes |
| `get_task_context` | One call: semantic (or `method: "lexical"`) retrieval + ranking + scope/dependency expansion, returns source excerpts within `max_chars` (≤ 32 000; default 12 000). | semantic mode |
| `get_index_status` | Semantic index readiness and statistics. | no |
| `refresh_semantic_index` | Rebuild the semantic index after the workspace changed. | yes |
| `analyze_project` | File, line and byte counts per language. | no |
| `detect_tech_stack` | Technologies with configuration evidence. | no |
| `get_system_info`, `get_current_datetime`, `generate_uuid`, `calculate_hash` | Small utilities. | no |

### Semantic index and cache

- The index is built in memory on the first semantic call of a server process
  (so the first call is slow) and reused until `refresh_semantic_index`.
  Tests (`tests/`, `test_*.py`) are not indexed.
- Embeddings are cached in `~/.cache/developer-toolkit/workspace-embeddings.sqlite3`
  (directory 0700, file 0600), keyed by model digest and content. Measured on
  OpenJarvis (1 448 Python files, 6 679 chunks): first build 4–6.5 min, later
  builds ~6.5 s, ~27 MB cache, ~0.2 GB RSS after build (peak ~0.5 GB),
  query ~0.1–0.15 s.
- Transient Ollama errors are retried (3 retries, exponential backoff). A
  corrupt cache file produces an error naming the file; delete it to rebuild.

### Example workflow (agent)

1. `search_code {"query": "LoopGuard"}` → files and lines.
2. `extract_source {"file": "src/pkg/guard.py", "start_line": 40, "end_line": 90}`.
3. For vague questions: `semantic_search {"query": "where are tool calls rate limited"}`
   or `get_task_context {"task": "...", "max_chars": 8000}`.

## Verified results

All numbers come from files in `benchmarks/results/`; task sets are small and
written by the toolkit's author, so treat them as indicative, not statistical.

- **Retrieval (no agent)**, grounded tasks with line-level evidence on
  OpenJarvis and Celery (`stage-30.3.10-12-report-20261206.md`): the default
  pipeline's evidence-line coverage at a 12k-char budget is 0.39 (OpenJarvis
  dev), 0.69 (Celery dev), 0.18 / 0.58 (held-out validation). An experimental
  window index (A2) improves large-function tasks but regresses others, so it
  is **not** the default.
- **Small local agent** (`qwen3.5:4b` in OpenJarvis, 9 runs,
  `agent-pilot-20261206T120521Z-report.md`): pipeline validated; with toolkit
  tools the agent answered more often, but n=9 supports no general claim.
- **Claude Code** (Sonnet 5.5, Claude Code 2.1.358, 15 development tasks,
  one run per cell, `claude-code-{ab,c}-sonnet-20261227*`), token counts as
  reported by Claude Code:
  - *Built-ins (Read/Grep/Glob) + toolkit* vs *built-ins only*: the agent
    called a toolkit tool in 1 of 15 runs; median input tokens were **1.27×**
    (the tool schemas are resent every turn), evidence recall 0.92 vs 0.95.
    **Adding the toolkit to Claude Code gave no measured benefit and cost
    tokens.** Use `DEVTOOLKIT_TOOLS` to limit the overhead if you add it.
  - *Toolkit only* vs *built-ins only*: same answer quality (evidence recall
    0.94 vs 0.95, required symbols 0.88 vs 0.82), median input tokens 0.99×,
    mean 1.13×, median cost 1.18×. The toolkit is a working substitute for
    grep/read-style tools (useful for clients that lack them), not a token
    saver for Claude Code.
  - No claim is made about Claude plan usage limits.
- **Small local agent vs strong native tools** (Stage 33, `qwen3.5:4b`, own
  single-loop harness, 10 turns, 30 frozen held-out tasks on OpenJarvis,
  Celery and the MCP Python SDK; `STAGE33_FINAL_BENCHMARK_TR.md`,
  `benchmarks/results/stage33/`). Baseline *B* = list_dir/glob/regex grep/
  line-range read. Adding a task-context tool cut median processed tokens by
  ~83 % (36k → 6k) without a measured drop in answer quality:
  - with RRF ranking (semantic + BM25, not yet the MCP default) the
    keyword-based claim coverage rose from 0.63 to 0.78 (paired 95 % CI
    +0.04…+0.27); with an extra local-LLM query expansion to 0.83;
  - with the **current default** ranking (A0) the change was +0.04 (not
    significant);
  - a secondary local judge (`qwen3:4b`) agrees in direction but its CI
    touches zero; hallucination proxies did not increase;
  - the baseline hit the 10-turn limit on 17 of 30 tasks, so part of the gap
    may close with longer turn budgets or larger models (not measured).
  - Retrieval-only evidence recall at 12k chars stays at 0.51–0.57, below the
    pre-registered 0.75 target.

## Reproducing

```bash
uv run ruff check src tests benchmarks scripts && uv run python -m pytest -q
# stdio validation of all 12 tools (edge-case fixture; add a large repo):
uv run python scripts/validate_mcp_tools.py --output /tmp/validation.json \
  [--large-workspace /path/to/repo] [--skip-semantic]
# grounded retrieval evaluation (needs the pinned OpenJarvis checkout):
PYTHONPATH=src:benchmarks uv run python benchmarks/run_grounded_evaluation.py \
  --workspace ~/AI/OpenJarvis --tasks benchmarks/grounded_tasks_development.json \
  --label mylabel --output /tmp/grounded.json --cache-path /tmp/emb.sqlite3
# index cost (cold/warm build, RSS, latency):
PYTHONPATH=src:benchmarks uv run python benchmarks/measure_index_cost.py \
  --workspace ~/AI/celery --tasks benchmarks/grounded_tasks_celery_development.json \
  --representation symbol --cache-path /tmp/cost.sqlite3 --output /tmp/cost.json
# Claude Code A/B (uses your Claude plan; development tasks only):
PYTHONPATH=src:benchmarks uv run python benchmarks/run_claude_code_ab.py \
  --tasks benchmarks/grounded_tasks_celery_development.json \
  --server-home /tmp/cc-home --model sonnet --output /tmp/ab.jsonl
```

Benchmarks expect OpenJarvis at `70643a08` and Celery at `v5.6.3`
(`3f4d8d79`); see `CLAUDE.md` for the full protocol and the frozen
validation splits.

## Limitations

- Python only for code tools and the semantic index; other files count only in
  `analyze_project` / `detect_tech_stack`.
- Semantic tools depend on local Ollama; the first semantic call of each server
  process builds the in-memory index (seconds with a warm cache, minutes cold).
  The index is not updated automatically when files change.
- `get_task_context` budgets are characters, not tokens.
- Evaluation is on two repositories with small author-written task sets; agent
  effects are measured on few runs and are task-dependent.
- No packaging to PyPI yet (`uv` project, `package = false`); run from a checkout.
- `get_system_info` reveals the hostname to the agent.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `DEVTOOLKIT_WORKSPACE must be configured.` | Set it in the MCP server's `env`. |
| `.venv/bin/python: No such file` | Run `uv sync --frozen` in the toolkit checkout. |
| Semantic tool: `Unable to resolve local model identity` / `Local model not found` | Start Ollama; `ollama pull nomic-embed-text`. Use `method: "lexical"` meanwhile. |
| First semantic call times out in the client | Raise the client's MCP tool timeout or call `refresh_semantic_index` once; later builds use the cache. |
| `Embedding cache is not a valid SQLite database` | Delete the named file; it is rebuilt. |
| Results look stale | Call `refresh_semantic_index`. |

## Development

See `CLAUDE.md` (architecture, engineering rules, benchmark protocol) and
`RELEASE_NOTES.md`.
