# Stage 30.3.8–30.3.9: evaluation foundation and packing correctness (2026-12-06)

## 1. State and identities

| Item | Value |
|---|---|
| Toolkit HEAD | `f4998f7` plus uncommitted work (41 status entries at the post-fix run); `src` SHA-256 `d03ad770…` (post-fix) |
| OpenJarvis | `70643a080198bac69313ba14b8c02759a6ba1918`, Python sources unchanged |
| Embedding | `nomic-embed-text`, digest `0a109f42…`; warm cache (6679 hits, 0 misses) |
| Index | 6198 documents / 6679 chunks, tests excluded, matrix 20.5 MB, in-memory build 6.27 s |
| BM25 build | 0.69 s over the same 6198 documents |
| Dependency graph | 1.27 s |
| Retrieval configuration | `candidate_limit` 50; `max_chunks` 20 (MCP default); 120 lines per chunk; per-file cap min(8000, budget); scope expansion 3 seeds / 2 parents; dependency expansion depth 1, 3 seeds, limit 15; documents cut at 6000 source chars; embedding chunks 4000 chars with 300 overlap |

## 2. Dataset

Files:
- `benchmarks/grounded_tasks_development.json`: 7 tasks, SHA-256 `5c69098d…`
- `benchmarks/grounded_tasks_validation.json`: 9 tasks, SHA-256 `d42d1d21…`, **frozen**
- `benchmarks/grounded_tasks_manifest.json`: freeze record

Each task records:
- identifier, repository and pinned revision;
- a natural query and its category (plus secondary categories);
- required symbols;
- exact evidence line ranges with **anchor strings**;
- required claims linked to evidence;
- acceptable alternatives, hard negatives and verification notes.

| Category | Development | Validation |
|---|---|---|
| exact_symbol_lookup | 1 | 1 |
| natural_language_discovery | 0 (gap: no development case) | 2 |
| configuration_runtime | 1 (+1 secondary) | 1 (+2) |
| similar_implementations | 1 (+1) | 1 |
| large_function | 1 (+1) | 2 (+1) |
| cross_module_trace | 3 | 0 (+1) |
| error_handling_security | 0 (+3) | 2 (+3) |

Development includes the pilot run-7 task (exact recorded query; rubric copied from
`agent_pilot_tasks.json`, unchanged).

**Verification** (`benchmarks/grounded_tasks.py`):
- Each required symbol and hard negative is resolved with the toolkit's own AST document builder and must exist exactly once.
- Each evidence range must lie inside the file, and every anchor string must occur within it.
- Every claim must reference an existing evidence item.
- Every required symbol must overlap some evidence range.
- The repository HEAD must equal the pinned revision.

Result: both files verify clean.

All labels were written after reading the OpenJarvis source. Absence claims (for
example "no source file passes `loop_guard_config`") were checked with a
repository-wide grep. Rust backends (`check_ssrf`, `is_sensitive_file`,
`RateLimiter`) were not inspected, so claims cover the Python paths and the
dispatch only.

**Independence:**
- The validation split was frozen before any retrieval method ran on it.
- It is held out from tuning, but **not independent or blind**: the author also builds the toolkit, knows its failure modes and saw OpenJarvis source and pilot results.
- The development and validation splits share no task ids or required symbols (enforced by a test). Known file-level overlaps are listed in the manifest.

**Second repository:**
- None is available locally; `~/AI` contains only OpenJarvis and the toolkit.
- The 15 planned tasks are blocked pending owner approval to clone. Candidates are in §6.

## 3. Evaluation driver

File: `benchmarks/run_grounded_evaluation.py`.

**Rankers:**
- Lexical (existing `candidate_selector`; test files and unmapped symbols dropped for the shared scope: 870 test candidates dropped).
- BM25 (existing `BM25Index` over the semantic documents).
- Semantic (existing engine).
- Experimental RRF (existing `reciprocal_rank_fusion`, k = 60, equal weights over the semantic and BM25 top 500).

**Shared pipeline:**
- All rankers feed one post-selection pipeline identical to `build_context`: scope expansion, dependency expansion, `pack_context` and the compact formatter.
- Candidate score is 1000 − rank for every method.
- The semantic path is checked against `build_context` on every task at 12k: identical chunks on 7/7.
- Rankings are keyed by document id. An earlier draft keyed by (file, qualified name), which collapsed property getter/setter pairs and broke parity on one task; it was fixed before any reported run.

**Metrics:**
- Recall@10/@50 and MRR over required symbols.
- Target symbol coverage and per-target line coverage (non-blank lines).
- Evidence line coverage, overall and per evidence item.
- Annotated evidence character ratio.
- Hard-negative character ratio, reported separately; unannotated code is not counted as irrelevant.
- Duplicate character ratio.
- Empty chunks.
- Short chunks (< 40 non-whitespace chars; a reporting threshold only, nothing is filtered by it).
- Unique files, source characters and serialized output characters.
- Retrieval, packing and dependency latency; index, BM25 and graph build time; document and chunk counts; cache hits and misses; matrix size.
- Configuration, revisions and dataset hash.

The validation split requires `--allow-validation` and has not been run.

## 4. Packing defect and fix

**Confirmed defect:**
- `pack_context` subtracts already packed lines from a candidate's range. A parent class packed after its members leaves residual ranges consisting only of blank lines between methods.
- `extract_source` returns these with `returned_lines = 1` and empty content.
- The packer then appended a 0-character chunk, counted it against `max_chunks`, and marked the line as covered.

Examples:
- Run 7 at 24k: `MCPClient` 119–119, `MCPServer` 90–90, `SystemBuilder` 535–535.
- Development baseline: 90 empty chunks over 112 method×budget×task rows.

**Fix** (`src/developer_toolkit/context/budget.py`, +10 lines):
- A whitespace-only extraction is not appended, does not consume characters or a chunk slot, and is not marked covered.
- It is counted in a new `empty_ranges` field.
- Ordering, budgets, per-file caps, line numbers and secure file access are unchanged, and packing continues with other candidates.

**Very short fragments, investigated but not removed:** 95 non-empty chunks under 40 chars.
- 72 are the last chunk near the budget limit: a function signature head cut by the remaining budget, e.g. `    def run(`.
- 23 are residual header lines such as `class LoopVerdict:`.
- These are not empty, and a generic length rule could drop real one-line evidence (a `raise`, a permission check). They are left for experiment B/C.

**Tests:**
- `tests/test_budget_correctness.py` (11 tests + 476 parametrized budget cases) covers:
  - zero remaining file budget;
  - insufficient budget for the next line;
  - empty and whitespace-only residue;
  - meaningful short lines;
  - overlapping candidates;
  - covered-range accounting;
  - chunk limits;
  - determinism;
  - no budget or per-file violations;
  - content matching source lines.
- Against the pre-fix code, 5 targeted tests and 77 parametrized cases failed. The parametrized failures were all empty-chunk assertions; there were no budget violations.
- `tests/test_grounded_tasks.py` covers verifier error detection, split separation, the frozen hash and driver metrics.

## 5. Before/after on development data (same rankings)

Files:
- `grounded-dev-prefix-20261206.json`
- `grounded-dev-postfix-20261206.json`
- `grounded-dev-fix-comparison-20261206.json`

| Metric (112 rows) | Pre-fix | Post-fix |
|---|---|---|
| Empty chunks (total) | 90 | **0** |
| Short chunks (total) | 95 | 95 |
| Chunks (total) | 950 | 861 |
| Truncated chunks (mean) | 3.62 | 2.93 |
| Source chars (mean) | 11,787.9 | 11,796.6 |
| Serialized chars (mean) | 14,282.5 | 14,196.6 |
| Evidence line coverage (mean) | 0.2923 | 0.2923 |
| Target symbol coverage (mean) | 0.4263 | 0.4263 |
| Recall@10 / @50 / MRR | unchanged | unchanged |
| Rows with lower or higher evidence coverage | — | 0 / 0 |
| Packing latency (mean) | 16.1 ms | 16.8 ms |

- The run-7 diagnostic is unchanged at 4k, 8k and 12k. At 24k: 18 → 15 chunks, same 23,998 chars, still 0 evidence characters, exact reproduction still holds.
- The existing context benchmark (`context-benchmark-{pre,post}fix-20261206.json`) shows identical MRR, coverage and budget compliance, with slightly more source chars at 12k and 24k because chunk slots are freed.
- **The fix removes waste; it does not improve retrieval quality.** Evidence coverage is unchanged.

Development observations (development only; descriptive, n = 7):

| Method | R@10 | R@50 | MRR | evid. cov. @4k / 12k / 24k |
|---|---|---|---|---|
| lexical | 0.36 | 0.50 | 0.28 | 0.15 / 0.28 / 0.30 |
| BM25 | 0.43 | 0.64 | 0.25 | 0.04 / 0.26 / 0.37 |
| semantic | 0.57 | 0.86 | 0.77 | 0.31 / 0.39 / 0.46 |
| RRF (experimental) | 0.57 | 0.86 | 0.58 | 0.21 / 0.37 / 0.47 |

- **Large-function failure:** `oj_dev_large_executor_empty_retry` ranks the target method at 14 (semantic) and packs it, but only its first 120 lines; evidence coverage is 0.16 and the retry block is missing.
- **Run 7 is the case where semantic loses:** lexical and BM25 rank the targets higher.
- **Lexical retrieval is slow:** 2.78 s per query (file rescan), compared with 0.12 s for semantic.

## 6. Second-repository candidates (approval required; nothing cloned)

| Repository | License | Approx. size* | Why suitable | Indexing |
|---|---|---|---|---|
| https://github.com/pypa/pip | MIT | ~600–700 .py files incl. `_vendor` (vendored code must be excluded or treated as a separate scope) | Config file precedence (env, user, site), network and trust settings, CLI command entry points sharing resolution logic, large functions, error handling | Index the `src/pip/_internal` scope; a similar order of magnitude to OpenJarvis |
| https://github.com/celery/celery | BSD-3-Clause | ~400 .py files | Worker/beat/CLI entry points, configuration loading, retries and error handling, cross-module task execution path | Close to OpenJarvis scale |
| https://github.com/httpie/cli | BSD-3-Clause | ~100–150 .py files | Sessions, config directory, redirects, SSL/auth, plugins; small enough to label thoroughly | Small |

\* Sizes are from memory, not measured; they must be checked at clone time with the
same `collect_documents` statistics.

- **Matrix size:** about 3 KiB per chunk (768 × float32).
- **Cold embedding cost:** one Ollama embedding per uncached chunk. Its time has not been measured on this machine and must be recorded at the first build.
- **Pinning:** pin a release tag.
- **Contamination:** all three are popular and likely present in model training data.

## 7. Next experiments (designs only; not implemented)

A shared protocol applies to all three:
1. Design and debug on the development split only.
2. Freeze the change and its parameters.
3. Run the frozen validation split once, plus the second-repository split when available.
4. Compare against the current production pipeline with identical rankers, budgets (4k, 8k, 12k, 24k) and scope.

Each change is a separate ablation; no combinations until each is measured alone.

### A. Window-based retrieval

Design:
- Keep one symbol document per function or class for identity.
- Represent its source as overlapping line windows, for example 40 lines with 10 lines of overlap. Windows are built from `ast` line spans, so exact `(file, qualified_name, start_line, end_line)` mapping is preserved.
- Remove the silent 6000-char cut. Very long symbols are covered by windows.
- Rank documents by their best window, as today with chunks. Pack the best-matching window(s) of a selected symbol instead of its first 120 lines.
- Report the window used.

Cost to measure:
- extra chunks, matrix bytes, cold embedding time, cache growth;
- query latency.

Ablations:
- A1: windows for indexing only (packing unchanged).
- A2: windows for packing only (best window chosen by re-scoring the selected symbol).
- A3: both.

Metrics: recall@k, evidence coverage on `large_function` and the other categories, and index cost.

Regression risk: windows of wrong code may also rise. Check the hard-negative ratio.

### B. Diversity-aware packing

Design:
- Select chunks by marginal value: rank-based relevance minus a redundancy penalty for chunks from a file or symbol family already represented (MMR-style).
- No hard per-file quota: a later chunk from the same file is still taken when its rank is high enough that it beats the penalty. This keeps single-file tasks intact.
- Evaluate the effect of signature-only tail fragments on the same data, without filtering them in production.

Ablations:
- B0: current packer.
- B1: redundancy penalty at 2 or 3 strengths.

Metrics: evidence coverage, unique files, hard-negative ratio, and single-file vs multi-file tasks reported separately.

Risk: dropping a second needed chunk from the same file.

### C. Evidence availability reporting

Design:
- Add to the compact output, for each chunk, its candidate rank and the raw similarity or BM25 score, labelled as uncalibrated.
- Add a bounded list (≤ 10 entries, about 100 chars each) of omitted high-ranked candidates with file, symbol, lines and rank.
- Add flags for `budget_exhausted`, `candidates_omitted` and `truncated_symbols`.
- These flags describe retrieval completeness only. The tool never claims the evidence is sufficient or knows the answer.

Ablations:
- C0: current output.
- C1: C0 plus metadata.

Retrieval-only metrics:
- output size increase;
- whether omitted lists contain the missing required symbols (on development run 7 they would include `load_mcp_tools_from_config` at rank 26).

The agent-level effect (follow-up rate) needs a separate, approved agent study. C changes the agent-visible treatment and must be documented as such.

## 8. Blockers and risks

- The second repository needs owner approval. Until then only 16 OpenJarvis tasks exist (7 development, 9 validation).
- Validation is not blind, and 9 tasks give low statistical power.
- Labels are pinned to OpenJarvis `70643a08`. A HEAD change will fail verification and the labels must be re-verified.
- Lexical-scope filtering drops test files, so lexical results here differ from production lexical `get_task_context`.
- RRF keys use document ids through the existing fusion function; the semantic of its `qualified_name` field is overloaded in the driver (documented in code).
- Earlier Stage 30.3.7 supplementary rankings keyed by (file, qualified name) could merge duplicate-name symbols. This did not affect run-7 targets or competitors.
