# Stage 37 — Release Checklist (v1.1.0rc1)

Status legend: [x] done and verified · [ ] open · (owner) needs the owner.

## Release gate

| # | Category | Status | Evidence |
|---|---|---|---|
| 1 | Functional correctness | PASS | 1 673 tests; MCP validation 72/72; clean-wheel smoke test 8/8 |
| 2 | Regression tests | PASS | `pytest` exit 0 (main env); clean clone 1 668 passed / 5 skipped (corpus-only) |
| 3 | MCP integration | PASS | `benchmarks/results/stage37/mcp-validation-20261228.json` |
| 4 | Clean installation | PASS | Wheel into a fresh venv with an empty HOME; `--version` / `--help`; clear config errors |
| 5 | Package integrity | PASS | Wheel 60 files (package + licenses); sdist 141 files; no caches, results or secrets |
| 6 | Dependency security | PASS | pip-audit 2.10.1: 0 known vulnerabilities (30 runtime / 37 all) |
| 7 | Workspace security | PASS | Stage 35 fixes present; 173 targeted tests; traversal and `.env` rejected in the smoke test |
| 8 | Secret scanning | PASS | detect-secrets 1.5.0 over all 619 historical blobs: no genuine secrets |
| 9 | Licensing | PASS | Apache-2.0 (canonical text); `THIRD_PARTY_NOTICES.md`; all dependencies compatible |
| 10 | Documentation accuracy | PASS | Every public number checked against raw artifacts; 10+ corrections (`STAGE37_DOCUMENTATION_REVIEW_TR.md`) |
| 11 | Benchmark claim integrity | CONDITIONAL PASS | Claims are accurate and scoped. Underlying evidence: one 4B model, LLM-written labels, non-inferiority not met |
| 12 | Demo reproducibility | PASS | Deterministic retrieval reproduced exactly; ground truth verified by execution; model answers shown as wrong |
| 13 | Repository hygiene | CONDITIONAL PASS | Personal paths in 138 result files and the commit e-mail (owner decision); 10 unformatted pre-existing files |
| 14 | CI configuration | CONDITIONAL PASS | Workflow valid (actionlint); all steps pass locally; **hosted CI not run**; Python 3.11 untested |
| 15 | Known limitations | PASS | Disclosed in README (status box, Results, Limitations) and in `docs/BENCHMARKS.md` |
| 16 | Human review | NOT VERIFIED | Packet ready, not scored (`HUMAN_REVIEW_INSTRUCTIONS_TR.md`); disclosed as pending |

## Before publishing (owner)

- [ ] (owner) Accept or change the public commit e-mail. Rewriting history is not authorized here.
- [ ] (owner) Optional copyright line.
- [ ] (owner) Create the GitHub repository and push (`GITHUB_PUBLICATION_GUIDE_TR.md`).
- [ ] (owner) Confirm that hosted CI passes on 3.11 and 3.12 before tagging.
- [ ] (owner) Tag `v1.1.0rc1` and create a **pre-release**.
- [ ] (owner) Enable private vulnerability reporting.

## After publishing (non-blocking)

- [ ] (owner) Score the human review packet and update the README.
- [ ] One formatting-only commit (`ruff format`).
- [ ] Optionally move the Turkish research reports into a subdirectory.
