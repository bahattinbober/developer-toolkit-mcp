# Changelog

All notable changes to this project. Versions follow
[semantic versioning](https://semver.org); release candidates are marked `rc`.

## [1.1.0rc1] — 2026-12-28 (release candidate, not tagged)

### Changed
- **`get_task_context` now ranks with Reciprocal Rank Fusion by default.** The
  new `method` values are `"rrf"` (the default), `"semantic"` (the previous
  default, kept for compatibility and rollback) and `"lexical"`.
  - RRF fuses embedding similarity (top 500) and BM25 (top 500) with k = 60
    and breaks ties deterministically.
  - BM25 is built lazily, once per index snapshot.
  - RRF needs no extra model calls.
  - The production RRF is identical to the benchmarked RRF on 20 of 20
    development tasks.
  - Evidence recall at 12 000 characters improved on three of four task sets.
    On the fresh Stage 35 set it was 0.509 against 0.571 for semantic-only
    ranking. That difference is not significant: 95 % CI −0.156 to +0.027,
    n = 30. See `docs/BENCHMARKS.md`.
- **The default method falls back to lexical retrieval** when the embedding
  server or model is unavailable. This covers both index builds and later
  query embeddings. The response then contains a `fallback` object and a
  notice. An explicit `"semantic"` request still fails.

### Added
- Apache License 2.0 (`LICENSE`) and `THIRD_PARTY_NOTICES.md` for the
  third-party excerpts quoted in benchmark files. Package metadata now
  declares the license, the README and classifiers.
- An installable package (hatchling) with a `developer-toolkit-mcp` console
  entry point. `scripts/run_mcp.sh` still works. The sdist contains only the
  source, tests, docs and scripts.
- `scripts/demo.py`, a reproducible end-to-end demo on a synthetic repository
  over the real stdio server. `--model` adds local model answers.
- Documentation in `docs/`: architecture, retrieval, MCP tools,
  configuration, security, benchmarks and troubleshooting.
- `CONTRIBUTING.md`, `SECURITY.md`, a CI workflow, issue templates and a
  pull request template.
- Benchmarks:
  - the Stage 35 fresh evaluation set (httpx, Starlette, Click; 30 tasks,
    frozen);
  - a harness with a stronger native baseline (`find_definition`, history
    compaction, turn budgets) and the production context path;
  - reliability scenarios (`benchmarks/stage35_reliability.py`);
  - a blinded judge wrapper.

### Fixed
- Citation checks in the benchmark hallucination proxy depended on set
  iteration order for ambiguous bare file names, which made them vary with
  `PYTHONHASHSEED`. One Stage 33 value is corrected from 0.13 to 0.10.
- A process-group test could fail intermittently when the killed child was
  still a zombie. It now waits, within a bound, for the child to be
  terminated.

## [1.0.0rc1] — 2026-12-27

First release candidate. See [RELEASE_NOTES.md](RELEASE_NOTES.md).
