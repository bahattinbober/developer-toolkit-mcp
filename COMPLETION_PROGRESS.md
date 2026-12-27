# v1.0 RC completion progress

Branch `release/v1.0-completion` (from `main` @ `f4998f7`; nothing pushed).
Initial state: 111 uncommitted/untracked paths (Stage 30.3.5–30.3.12 work),
ruff clean, 1532 tests passed, 0 skipped.

## Done (verified) — status: COMPLETE for v1.0.0rc1

1. Preserved pre-existing work in 4 commits (`933c64d`..`9a4595c`).
2. Fix: bounded retry for transient Ollama failures (embed + identity).
3. Fix: `structured_output=False` on all tools; `search_code` file scope;
   `scripts/validate_mcp_tools.py`; stale `verify_semantic_mcp.py` fixed.
4. Fix: corrupt embedding cache (clear error / regenerated vector).
5. OJ symbol + W40 cold index cost re-measured: both completed first attempt.
6. `validate_mcp_tools.py`: 80/80 checks (fixture + OpenJarvis, semantic on).
7. Clean clone + `uv sync --frozen` + ruff + tests OK.
8. Claude Code: `claude mcp add/list/remove` verified (reverted);
   A/B/C runs (45 runs, ~2.01 USD list-price estimate): no measured savings.
9. `DEVTOOLKIT_TOOLS` allowlist; README, RELEASE_NOTES, CLAUDE.md, version
   1.0.0rc1; final report `FINAL_COMPLETION_REPORT_TR.md`.

Final checks: `ruff check` clean; `pytest` 1571 passed, 0 skipped, 0 failed.

## Open (needs owner decision)

- Push / merge to `main`, tagging `v1.0.0rc1`.
- Whether to continue investing in Claude Code integration given no measured
  benefit (see report §7–8).
- Optional: dependency vulnerability audit (needs installing `pip-audit`).
