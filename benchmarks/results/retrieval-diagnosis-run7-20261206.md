# Retrieval failure diagnosis: pilot run 7 (Stage 30.3.7)

Data: `benchmarks/results/retrieval-diagnosis-run7-20261206.json` (consolidated),
`benchmarks/results/diagnosis-run7-20261206.json` (raw stage dump).
Script: `benchmarks/diagnose_context_retrieval.py` (diagnostic only; production code unchanged).

**Status:** this is a development diagnostic. It uses one task on the same
repository the toolkit was developed against. It is not held-out validation, and
its findings are hypotheses to test on independent data.

## 1. Reproduction

| Item | Value |
|---|---|
| Source | `agent-pilot-20261206T120521Z.jsonl`, run 7 (task `cross_mcp_tool_loading`, group C) |
| Task (exact, 253 chars, from tool output) | "trace how external MCP server tools reach an agent when jarvis ask is run with explicit tools list, including MCP configuration location/parsing, filters applied to discovered tools in order, and handling of name conflicts between MCP and built-in tools" |
| Arguments (from toolkit event log) | `max_chars=12000`, `candidate_limit=50`, `max_chunks=30`, `include_dependencies=true`, method semantic |
| Fixed internals | scope `max_seeds=3, max_parents=2`; deps `max_depth=1, max_seeds=3, limit=15`; `max_lines_per_chunk=120`; `max_chars_per_file=min(8000, max_chars)`; tests excluded from the index |
| Corpus | 6198 documents / 6679 chunks; embedding `nomic-embed-text` digest `0a109f42…`; 6679 cache hits, cache file not modified |
| OpenJarvis | HEAD `70643a08`, same as the pilot |
| Result | **Exact reproduction:** same 10 chunks, same ranges, same `related_modules` as the pilot |

What the agent saw: the full 14,945-char output. OpenJarvis truncates tool results
to 10,240 chars only in its `TOOL_CALL_END` event (`tools/_stubs.py:538`), which is
why the trace shows `result_chars=10240`. The model input was not truncated.

Ground truth, verified at OpenJarvis HEAD:

```
cli/__init__.py:103,138    jarvis ask -> cli/ask.py::ask (804-1251)
cli/ask.py:1098            ask -> _run_agent (367-582)
cli/ask.py:404             _build_tools(tool_names, …)          registry tools
cli/ask.py:411-415         load_mcp_tools_from_config(config.tools.mcp, allowed_names=set(tool_names), config_dir)
cli/ask.py:416-425         dedupe: registry tool wins on name conflict
mcp/loader.py:34-164       resolve servers (62-85) -> per-server discover (97-141) -> include/exclude/allowed filters (143-150)
core/config.py:997,1065    resolve_json_or_file, resolve_mcp_servers
tools/mcp_adapter.py:70-73 MCPToolProvider.discover
```

## 2. Stages, one at a time

| Stage | `ask._run_agent` | `loader.load_mcp_tools_from_config` | Finding |
|---|---|---|---|
| Task analysis | — | — | Only `MCP` was detected as an identifier; "jarvis ask" was split into two generic keywords. The semantic path does not use the analysis at all: the raw task is embedded. |
| Query embedding | — | — | One vector for a four-part question. |
| Vector search (full corpus, 6198 docs) | rank **43**, cos 0.6956 | rank **26**, cos 0.7093 | Rank 1 = 0.7580, rank 10 = 0.7254, rank 50 = 0.6910. The top 50 lie within 0.067 cosine. |
| Candidate ranking (top 50) | present | present | `score = 1000 − rank`, so the similarity gap is thrown away. |
| Scope expansion | not involved | not involved | Added one parent, `SystemBuilder` (lines 18–753, score 897), at pack position 51. Never packed. |
| Dependency expansion | module not related | module not related | Seeds were `agent_manager_routes`, `system.builder` and `cli.chat_cmd` (the top 3 files). The 15 related modules are their imports (`agents.*`, `channels.*`, `core.*`, `mcp.client`). The `cli.ask → mcp.loader` edge exists in the graph but was never reached. Output is metadata only. |
| Budget allocation | excluded | excluded | Packing follows rank order. The 12,000 chars were used up by rank 10. Reaching rank 26 takes ≈55,170 unique source chars; reaching rank 43 takes ≈135,469. |
| Source extraction | — | — | 4 of 10 chunks truncated. `_get_mcp_tools_locked` hit the 120-line cap. Three tail fragments: `_resolve_tools` 233 chars, `MCPServer.__init__` 31 chars, `Jarvis.ask` 26 chars. |
| Compact formatting | — | — | No score, rank, omitted-candidate list or coverage signal. The 5 related modules are names only. |

Packed context at 12,000 chars:

| Pack | Symbol | Lines | Chars | Category |
|---|---|---|---|---|
| 1 | `server/agent_manager_routes.py::_get_mcp_tools` | 660–668 | 408 | alternative entry path (server) |
| 2 | `…::_get_mcp_tools_locked` | 671–790 (of 823) | 4360 | alternative entry path (server) |
| 3 | `system/builder.py::SystemBuilder._discover_external_mcp` | 681–753 | 2852 | alternative entry path (SDK/system) |
| 4 | `…::_LightweightSystem.get_managed_agent_mcp_tools` | 261–276 | 689 | alternative entry path |
| 5 | `cli/chat_cmd.py::_load_mcp_tools` | 32–60 | 1151 | alternative entry path (`jarvis chat`) |
| 6 | `sdk.py::Jarvis.ask_full` | 271–336 | 2107 | alternative entry path (SDK) |
| 7 | `connectors/_stubs.py::BaseConnector.mcp_tools` | 113–115 | 136 | MCP infrastructure, off-path |
| 8 | `system/builder.py::SystemBuilder._resolve_tools` | 464–475 | 233 (fragment) | alternative |
| 9 | `mcp/server.py::MCPServer.__init__` | 57–58 | 31 (fragment) | MCP server side, off-path |
| 10 | `sdk.py::Jarvis.ask` | 246–247 | 26 (fragment) | alternative |

Evidence lines covered: **0**. Alternative-entry-path share: 98.6%.

## 3. Top 50 semantic candidates: summary

The per-candidate table is in the JSON (`top50_semantic_candidates`). It gives
file, symbol, signature, similarity, rank, actual and indexed source length,
whether the indexed source was truncated, embedding chunks, category, packed range
and the reason for inclusion or exclusion.

- **Categories:** 20 alternative entry paths, 18 MCP infrastructure off the `ask` path, 8 other, 4 on the target path.
- **Top 10:** 8 alternative entry paths and 2 MCP infrastructure.
- **Target-path candidates in the top 50:** `load_mcp_tools_from_config` (26), `resolve_mcp_servers` (32), `MCPToolProvider.discover` (41) and `_run_agent` (43). All four were excluded because the budget ran out after rank 10.
- **Outside the top 50:** `ask.ask` 93, `_build_tools` 192, `resolve_tool_names` 956, `resolve_json_or_file` 3027.
- **Truncated at indexing:** 8 of the top 50 documents had their source cut at 6000 chars, including `_run_agent` (8159 → 6000).

## 4. Ranker comparison (same query, full corpus, no tuning)

| Symbol | Semantic | BM25 | Lexical symbol ranker | RRF(sem+BM25, k=60, equal) |
|---|---|---|---|---|
| `ask._run_agent` | 43 | 15 | 13 | 16 |
| `loader.load_mcp_tools_from_config` | 26 | **4** | **4** | 8 |
| `config.resolve_mcp_servers` | 32 | 10 | 213 | 12 |
| `ask.ask` | 93 | 103 | 398 | 73 |
| `chat_cmd._load_mcp_tools` (competitor) | 5 | 5 | 60 | 2 |
| `_get_mcp_tools_locked` (competitor) | 2 | 9 | 7 | 3 |
| `_discover_external_mcp` (competitor) | 3 | 1 | 102 | 1 |

Same packer, same arguments, different ranking. Each cell gives targets packed and evidence files covered:

| Ranker | 4,000 | 8,000 | 12,000 | 24,000 |
|---|---|---|---|---|
| Semantic (production) | 0/2, none | 0/2, none | 0/2, none | 0/2, none |
| BM25 | 0/2 | loader | loader | loader + config |
| Lexical | loader | loader | loader | **both** (ask + loader) |
| RRF semantic+BM25 | 0/2 | 0/2 | loader | loader |

Lexical and BM25 rank the targets higher on this query. That is one data point: the
existing hybrid evaluations (`results/*.json`) are the place to judge these rankers
in general.

## 5. Budget sweep (production pipeline)

| Budget | Used | Chunks | Files | Truncated | Evidence chars | Irrelevant share | Alt-path share | Targets |
|---|---|---|---|---|---|---|---|---|
| 4,000 | 3,991 | 3 | 2 | 2 | 0 | 1.00 | 1.00 | 0/2 |
| 8,000 | 7,997 | 5 | 3 | 3 | 0 | 1.00 | 1.00 | 0/2 |
| 12,000 | 11,993 | 10 | 6 | 4 | 0 | 1.00 | 0.99 | 0/2 |
| 24,000 | 23,998 | 18 | 10 | 7 | 0 | 1.00 | 0.62 | 0/2 |

- **No relevant evidence at any budget.** Doubling the budget to 24,000 adds `MCPToolAdapter`, `MCPClient`, `JarvisAgentBackend` and three **0-char chunks** (`MCPClient` 119–119, `MCPServer` 90–90, `SystemBuilder` 535–535).
- **Why the alternative-path share falls at 24k:** off-path infrastructure takes up the extra budget. It is not because target evidence appears.
- **Redundancy:** at 12k, `agent_manager_routes.py` takes 5,457 chars (45%) across 3 symbols.
- **Irrelevant share definition:** the share of packed characters outside the rubric evidence ranges, computed by line overlap.

## 6. Hypotheses

| # | Hypothesis | Verdict | Evidence |
|---|---|---|---|
| H1 | The embedding cannot distinguish similar execution paths | **Partly supported, not primary** | Max cosine: loader ~ `chat_cmd._load_mcp_tools` 0.910, loader ~ `_discover_external_mcp` 0.903, `_run_agent` ~ `_get_mcp_tools_locked` 0.827. The top 50 sit in a 0.067 band. Yet a focused `_run_agent` window scores 0.743 (mechanical) and 0.767 (oracle), above the competitors, so the model *can* score the right code high when the representation is focused. |
| H2 | The query loses identifiers such as "jarvis ask" | **Partly supported** | The analyzer keeps only `MCP` as an identifier, but the semantic path ignores the analysis anyway. The query "jarvis ask" alone puts `ask.ask` at 8 and `_run_agent` at 1071, so the command name maps to the click wrapper, not to the implementation. The oracle query with identifiers gives `_run_agent` 12 and loader 4, but this task gives the system no identifiers to keep. The real gap is that nothing resolves command → function structurally. |
| H3 | Large functions are poorly represented | **Supported (strongest new evidence)** | `_run_agent` is 216 lines and 8159 chars. Indexed source is cut at 6000 and split into 2 chunks of ~3.9k (best 0.696, rank 43). Mechanical 40-line windows give lines 407–446 cosine 0.743, about rank 4. The oracle window 396–431 gives 0.767, which would be rank 1. `ask.ask` (17,119 chars) only gets indexed for its first 6000 chars, which do not include the `_run_agent` call. Caveat: windowing every document would also move competitors (their windows did not exceed their whole-document scores: 0.734 and 0.740 vs 0.750 and 0.746). |
| H4 | Similarity favours related but wrong entry points | **Supported** | 8 of the top 10 are alternative entry paths (server, SDK, `jarvis chat`). They take 98.6% of the 12k context. |
| H5 | Packing spends budget on redundant candidates | **Supported as an amplifier, not the root cause** | 45% of the budget goes to one file. There are 3 tail fragments of ≤233 chars, and 0-char chunks at 24k. But even perfect de-duplication cannot reach rank 26 within 12k (≈55k chars needed). |
| H6 | Dependency expansion finds the modules but includes only metadata | **True as a design fact; not the cause here** | The seeds were the wrong modules, so neither target module appeared, even as metadata. With seeds from the correct files, the `cli.ask → mcp.loader` edge exists. |
| H7 | Import relationships are insufficient to reconstruct calls | **Not tested causally (no correct seed)** | The graph captures the function-local import (edge present) but is module-level: it cannot say that `_run_agent` (not `ask`, not `_build_tools`) calls the loader. A call graph would be needed to rank `_run_agent` from the loader. |
| H8 | Scope expansion wastes budget | **Refuted at 12k; minor at 24k** | One parent, pack position 51, 0 chars at 12k. At 24k it produced a 0-char chunk. |
| H9 | The agent does not recognise insufficient evidence | **Supported** | The answer says `load_mcp_tools_from_config` is "not shown in context, but imported", yet it made **0 follow-up calls** although `semantic_search`, `search_code` and `extract_source` were available. It presented `chat_cmd._load_mcp_tools` as the `jarvis ask` entry point, plausibly misreading that function's docstring ("the same way ``ask``/``serve`` do"), and invented a YAML config path. The tool output carries no signal of low coverage. |

### Error classes

1. **Retrieval error (primary):** the ranking puts the targets at 26 and 43 behind 20 alternative-path symbols. The causes with evidence are dilution of large functions (H3) and the near-duplicate structure of several MCP-loading paths (H1, H4). There is no structural step from "jarvis ask" to `_run_agent` (H2 and H7).
2. **Packing error (secondary):** rank-ordered whole-symbol packing with a 1000−rank score lets only the top ~10 into 12k.
   - There is no per-file diversity.
   - The 120-line cap truncates the second chunk.
   - Tail fragments and 0-char chunks are emitted; this is a defect independent of the task.
   - Even a perfect packer could not have included rank 26 or 43 in full. A packer that reported omitted candidates could have pointed to them.
3. **Model reasoning error (tertiary but independent):** the agent noticed the missing loader, did not follow up and misattributed the code path. With zero relevant characters in context, a correct answer was impossible without a follow-up call. The model error therefore turned an incomplete retrieval into a wrong answer, not a correct retrieval into a wrong answer.

### Alternative explanations and uncertainties

- **One query, one repository, one labeller.** The rubric was written by the same assistant that built the toolkit.
- **The windowing experiment is partial.** Rank estimates compare new windows against an unchanged corpus. Re-indexing all documents could change the result either way.
- **The oracle query and the 396–431 window are oracle-informed** and only show an upper bound.
- **"Irrelevant share" depends on the evidence ranges.** Some alternative-path code (for example the `chat_cmd` dedup comment) is informative about the mechanism even though it is the wrong path.
- **No repeated embedding runs.** The Ollama embedding of the same query was assumed deterministic; the exact reproduction supports this for this query.

## 7. Alternatives A–G (assessment only; nothing implemented)

| | Alternative | Addresses | Evidence in this case | Cost / complexity | Regression risk | How to evaluate independently |
|---|---|---|---|---|---|---|
| A | Identifier-aware semantic retrieval (boost exact identifier or path hits) | H2 | The task contains no code identifiers; gain appears only with oracle identifiers (`_run_agent` 43→12) | Low; reuse `task_analyzer` + `ranking.score_candidate` | Low for NL tasks (no identifiers → no-op); risk of over-boosting common names | Identifier tasks vs NL tasks separately |
| B | Query decomposition / multi-query + RRF | H1/H4 (multi-part task) | Mechanical split + RRF: loader 26→12, `_run_agent` 43→91 (worse) | Medium: N query embeddings per call (latency not measured) | Medium: noisy sub-queries dilute | Multi-part tasks only; recall@k per sub-question |
| C | Lexical + semantic hybrid (existing `fusion.reciprocal_rank_fusion`) | H1/H4 | loader 26→8, `_run_agent` 43→16; packs the loader at 12k; competitors still at 1–3 | Low: BM25 index from existing documents (build time not measured) | Medium: earlier hybrid evaluations exist; re-check them, do not tune on this case | Existing `run_hybrid_evaluation.py` + new held-out cases |
| D | Static call-graph expansion (callers/callees of top hits) | H7, H2 | If the loader is a seed (BM25/lexical rank 4), callers include `ask._run_agent` and `chat_cmd._load_mcp_tools`: one step to the target | High: new AST call resolution (names, imports, methods); dynamic dispatch unresolved | Medium: fan-out on utility functions; budget pressure | Tasks whose answer spans ≥2 call levels; measure added-evidence chars vs added irrelevant chars |
| E | Dependency-aware source inclusion (include source of related modules) | H6 | Not useful here: related modules came from wrong seeds | Medium | High: whole modules are large; would add irrelevant code | Only after seeds are reliable; evaluate per-chunk relevance |
| F | Diversity-aware selection + sub-symbol windows (MMR / per-file cap; pack the best-matching window of a large symbol, not its head) | H3, H5 | 45% of budget in one file; `_run_agent`'s relevant window (407–446) lies past the 120-line head; windows raise `_run_agent` to ≈rank 4 | Medium: index windows → more chunks (count not measured), cache re-embedding once | Medium: windows may also lift wrong code; fragmentation | Recall@k + evidence coverage at fixed budgets on held-out tasks |
| G | Relevance / evidence-sufficiency reporting (similarity, rank, an "omitted high-ranked candidates" list with file:line, score-gap / low-confidence flag) | H9, H5 | Would have listed `load_mcp_tools_from_config` (26) and `_run_agent` (43) by name at ~100 chars each | Low; formatter + engine | Low for retrieval; changes the experimental treatment (agent-visible output), so pilots must be re-baselined | Agent runs where the first context is insufficient: follow-up rate, answer correctness |

Packing defect (independent of A–G): `pack_context` keeps extracting while
`used_chars < max_chars`. This produces tail fragments of a few dozen chars and
0-char chunks. A minimum useful chunk size or a stop rule would fix it. Risk: low.

## 8. Experimental validity issues

1. **Loop guard.** OpenJarvis's defaults (per-tool budget 5, 3 identical calls, ping-pong window 6) blocked 17 calls in A/B runs. They cap strategies that need many calls (baseline A, group B on task 3) and must be recorded as a fixed control or set explicitly.
2. **Baseline usability.** `search_code` returns nothing for multi-word literals and rejects a `path` without `src/` or a file path. These are A-group weaknesses. They are not tuned, but they make A's failure on tasks 2 and 3 partly a tool-usability effect.
3. **Searchable scope differs.** `search_code` and `extract_source` cover all 1448 eligible files including tests. The semantic index and Context Engine exclude tests (6198 documents). The lexical ranker in §4 also covers tests, so its non-test ranks were mapped to semantic documents.
4. **Traces under parallel calls.** OpenJarvis `traces.db` misattributes arguments when tool calls are parallel (run 9) and omits blocked calls; result text in events is cut at 10,240 chars. Use the toolkit event log (executed calls only) plus `jarvis ask --json` results (attempted, blocked, executed) and report all three counts.
5. **Temperature-0 variance.** Identical tool outputs gave different answers under different tool lists (runs 2 and 3). One sample per cell is not enough; at least 3 repeats per cell, or seeds, are needed.
6. **Same repository for development and evaluation.** The toolkit, the rubric and this diagnosis all use OpenJarvis. Any fix derived from run 7 will look better on run 7. The three pilot tasks are development diagnostics only.

## 9. Recommended minimal changes (not implemented)

Ordered by evidence and risk. Each change needs the independent evaluation in §10 *before* any agent pilot.

1. **Evaluation first:** a held-out retrieval set (see §10), so later changes are measured, not fitted to run 7.
2. **Packing defects:** stop on tiny remainders and never emit 0-char chunks. Correctness fix, measurable with existing tests.
3. **G, sufficiency reporting:** in the compact output, add rank and similarity per chunk plus a bounded list of omitted high-ranked candidates (file, symbol, lines). Cheap, and targets the H9 failure. It changes the treatment, so it must be documented.
4. **F (windows) and H3:** represent large symbols by line windows (index and packing) instead of the 6000-char head. Pack the best-matching window. Measure index size and build time.
5. **C, hybrid RRF,** using the existing fusion module and BM25 over the same documents. Decide only on the held-out set and the existing hybrid evaluation.
6. **D, call-graph expansion:** only if 1–5 leave multi-hop tasks unsolved. Highest cost.

Not recommended on this evidence: E (dependency source inclusion), B (multi-query, worse for `_run_agent` here), a larger default budget (24k added 0 relevant chars).

## 10. Proposed tests and independent validation

- **Unit tests:**
  - `pack_context` never emits chunks below a minimum size or with 0 chars;
  - windows of a large function cover its full range, with no 6000-char cut;
  - formatter output includes omitted candidates within a bounded size;
  - RRF determinism (existing).
- **Retrieval evaluation, no agent:**
  - At least 30 tasks: about 15 on a second Python repository not used in development, plus OpenJarvis tasks written by someone other than the toolkit developer. Labels are symbol + line evidence, fixed before running.
  - Report per budget (4k, 8k, 12k, 24k):
    - target recall@10/@50 for candidates;
    - target coverage in packed context;
    - relevant and irrelevant chars;
    - per-file concentration;
    - fragment count.
  - Split results by task type (identifier, NL single-hop, multi-hop).
- **Agent evaluation, only after retrieval gains are shown:**
  - Repeat cells (≥3).
  - Record loop-guard settings.
  - Count attempted, blocked and executed calls.
  - Measure the follow-up rate when context is insufficient.
