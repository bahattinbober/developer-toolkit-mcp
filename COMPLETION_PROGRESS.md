# v1.0 RC completion progress

Branch `release/v1.0-completion` (created from `main` @ `f4998f7`; no push).
Initial state: 111 uncommitted/untracked paths (Stage 30.3.5–30.3.12 work),
ruff clean, 1532 tests passed, 0 skipped.

## Done (verified)

1. Preserved pre-existing work in 4 commits (`933c64d`..`9a4595c`).
2. Fix: bounded retry for transient Ollama failures (embed + identity),
   +16 tests (`fix: retry transient Ollama failures ...`).
3. Fix: `structured_output=False` on all tools (Claude Code showed
   double-encoded `{"result": "..."}`, +5–14 % chars); `search_code` accepts a
   single `.py` file as `path` (agent failure seen in a real Claude Code run);
   `scripts/validate_mcp_tools.py`; stale `verify_semantic_mcp.py` fixed.
   Tests: 1558 passed.
4. Claude Code nested `claude -p` works with `--strict-mcp-config
   --mcp-config <file>`: 12 tools discovered, tool called, error recovered.

## In progress / next

- OJ symbol + W40 cold index cost re-run with retry fix (background,
  outputs `benchmarks/results/s3010-index-cost-openjarvis-*-retry-20261227.json`).
- Full `validate_mcp_tools.py` run incl. semantic + large workspace.
- Claude Code A/B (without vs with toolkit) on development grounded tasks.
- Security review, clean-install check, README, release notes, final TR report.

## Blockers

None so far.
