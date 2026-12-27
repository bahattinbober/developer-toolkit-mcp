# Contributing

Thanks for your interest. This is a small, measurement-driven project: a
change is welcome when it keeps the server safe and bounded and, for
retrieval changes, when it improves a benchmark it was not tuned on.

## Setup

```bash
uv sync --frozen
uv run ruff check src tests benchmarks scripts
uv run python -m pytest -q          # no network or Ollama needed
uv run python scripts/validate_mcp_tools.py --output /tmp/mcp-validation.json
```

Python ≥ 3.11 on Linux or WSL2. The test suite uses fake embedding clients;
only `scripts/validate_mcp_tools.py` without `--skip-semantic`, the demo and
the benchmarks need a local Ollama with `nomic-embed-text`.

## Rules

- **Read files only through the shared secure readers**
  (`security/secure_open.py`, `tools/source_scope.read_source_text`). Never
  weaken path, symlink, sensitive-file or size controls to make something work.
- **Every tool output is bounded** and reports truncation. New parameters need
  explicit limits and clear `ValueError` messages.
- **Tool descriptions describe only their own tool** (no cross-tool
  recommendations); `tests/test_mcp.py` checks the registration rules.
- **No new runtime dependencies** without discussion (currently `mcp` and
  `numpy`).
- **Retrieval changes** must be evaluated on development tasks first and
  reported on a held-out set without further tuning. Frozen task sets are
  protected by hash tests; do not edit them. See [docs/BENCHMARKS.md](docs/BENCHMARKS.md).
- Never fabricate or omit benchmark results; failed runs are reported.
- Keep changes focused and formatted (`uv run ruff format <files you changed>`).

## Layout

`src/developer_toolkit/` is the product, `tests/` its tests, `benchmarks/` the
evaluation harnesses and frozen task sets, `scripts/` the launcher, MCP
validator and demo. Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
