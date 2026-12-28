# Release notes

## v1.1.0rc1 (2026-12-28) — release candidate

A local-first MCP server that helps resource-constrained local models
retrieve relevant Python repository context. Full list of changes in
[CHANGELOG.md](CHANGELOG.md).

### Highlights
- `get_task_context` ranks with Reciprocal Rank Fusion (embeddings + BM25) by
  default. `method="semantic"` (the previous default) and `"lexical"` remain
  available. The default falls back to lexical retrieval, with a notice,
  when Ollama is unavailable.
- Installable package with a `developer-toolkit-mcp` entry point. The
  `scripts/run_mcp.sh` launcher still works.
- Security fixes from an independent review:
  - The launcher no longer imports modules from the working directory. A
    workspace `json.py` could previously run when a client started the
    server inside the repository.
  - File reads are race-free.
  - Reads and responses are bounded.
- New documentation (`docs/`), a reproducible demo (`scripts/demo.py`), CI,
  a contributing guide and a security policy.

### Evidence (see `docs/BENCHMARKS.md`)
- `qwen3.5:4b` agent, two frozen 30-task evaluations. *Processed tokens* are
  the prompt and completion tokens of all turns.
  - Median processed tokens per task were 84 % lower with the tool in both
    evaluations.
  - Total processed tokens were 50 % lower on the older set and 45 % lower on
    the newer set.
  - On the newer set, 11 of 30 tasks cost more with the tool.
  - This is not a cost or latency guarantee.
- Answer quality improved on the older set of larger repositories and was
  unchanged on the newer set of smaller, well-known libraries. A
  non-inferiority margin of 0.05 was not established.
- A post-hoc baseline fix: the native `grep` had treated patterns literally.
  With regex enabled by default, on the same 30 tasks, the quality difference
  stayed the same and the token reduction grew (median −89 %, total −51 %).
  This is a sensitivity check, not a new confirmatory evaluation.
- `qwen3:8b` mostly answered without tools, so no benefit could be measured.
- No token savings were measured with Claude Code.
- Retrieval evidence recall at 12k characters is 0.51–0.57, below the 0.75
  target.

### Known limitations
- Python only.
- Manual index refresh.
- Weak lexical fallback.
- Fixed Ollama endpoint.
- Labels written by LLM agents; human review of answers is pending.
- Benefit shown for one 4B model only; not established for other models.
- Licensed under Apache-2.0 (adopted in Stage 37). Third-party excerpts in
  benchmark files are covered in `THIRD_PARTY_NOTICES.md`.


## v1.0.0rc1 (2026-12-27) — release candidate

First release candidate. Consolidates the Stage 30.x work (previously
uncommitted) and fixes defects found while validating it end to end.

### Tools (12, unchanged set)

`search_code`, `extract_source`, `semantic_search`, `get_task_context`,
`get_index_status`, `refresh_semantic_index`, `analyze_project`,
`detect_tech_stack`, `get_system_info`, `get_current_datetime`,
`generate_uuid`, `calculate_hash`.

### Fixes

- **Transient Ollama errors no longer abort index builds.** Embedding requests
  and the model identity check retry up to 3 times with exponential backoff on
  connection errors, timeouts, HTTP 408/429/5xx and the intermittent HTTP 400
  seen after an Ollama restart. Permanent errors and invalid responses are not
  retried. Previously one failed batch failed the whole build (3 of 3 cold
  OpenJarvis builds failed after a restart on 2026-12-06; with the fix the
  same builds completed on 2026-12-27).
- **No double-encoded tool results.** FastMCP sent every string result also as
  `{"result": "..."}` structured content, which Claude Code displays instead,
  re-escaped: 5–14 % more characters per result on OpenJarvis outputs. Tools now
  return plain text content only.
- **`search_code` accepts a single file as `path`.** In a real Claude Code
  session the agent's first call passed a file and failed; files are now
  accepted under the same source-scope rules (no symlinks, sensitive or ignored
  paths, `.py` only, size and binary checks).
- **Corrupt embedding cache.** A corrupt cache file now gives an error naming
  the file and how to rebuild it (was a bare `DatabaseError` on every semantic
  call); a corrupt cached vector is regenerated instead of failing the build.
- `scripts/verify_semantic_mcp.py` expected an outdated tool set.

### Added

- `scripts/validate_mcp_tools.py`: stdio validation of every tool against an
  edge-case fixture (unicode/space names, CRLF, Latin-1, NUL bytes, oversized
  file, outward symlinks, sensitive and ignored files) and an optional large
  repository.
- `benchmarks/run_claude_code_ab.py`: controlled Claude Code comparison without
  vs with the toolkit (`--strict-mcp-config`, identical prompt, read-only
  built-in tools, alternating order, token usage from Claude Code's own
  output, automatic evidence scoring).
- README, this file.

### Measured with Claude Code (honest summary)

15 grounded development tasks, Sonnet 5.5, one run per cell. Adding the
toolkit next to Claude Code's built-in tools: toolkit used in 1/15 runs,
median input tokens 1.27×, no quality gain. Toolkit as the only code tools:
same quality as built-ins, median tokens 0.99×, median cost 1.18×. The
release therefore makes **no context- or token-saving claim for Claude Code**.
New `DEVTOOLKIT_TOOLS` allowlist reduces the schema overhead.

### Experimental (off by default, not exposed via MCP)

Window index + matched-window packing (A2), diversity-aware packing (B) and the
evidence availability report (C) remain experimental: A2 helps large functions
but regresses multi-region evidence; B showed no consistent gain; C adds ~31 %
output. See `benchmarks/results/stage-30.3.10-12-report-20261206.md`.

### Known limitations

See README → Limitations.
