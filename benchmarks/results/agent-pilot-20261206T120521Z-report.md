# Agent pilot evaluation — 2026-12-06 (Stage 30.3.6)

Raw results: `benchmarks/results/agent-pilot-20261206T120521Z.jsonl` (unmodified)
Evaluation data: `benchmarks/results/agent-pilot-20261206T120521Z-evaluation.json`
Rubric: `benchmarks/agent_pilot_tasks.json` (unchanged; SHA-256 matches the run header)

**Nine runs cannot establish statistical significance or general superiority.
This is a pipeline-validating pilot with one sample per task × group cell.**

## Setup

| Item | Value |
|---|---|
| OpenJarvis | `70643a080198bac69313ba14b8c02759a6ba1918`, working tree: `M frontend/package-lock.json`, `?? agent_test.txt` (non-Python; unchanged during the pilot) |
| Toolkit | `f4998f7` + uncommitted Stage 30.3.5 changes (Python source SHA-256 `dc905685…`, 65 files; unchanged during the pilot) |
| Generation model | `qwen3.5:4b`, digest `d8b0f5e9760c…`, Q4_K_M, 4.2B |
| Embedding model | `nomic-embed-text:latest`, digest `0a109f422b47…` |
| Settings | ollama, orchestrator, temperature 0.0, max tokens 2048, max turns 10, timeout 300 s, `--no-context`, `--persona none`, skills disabled |
| Context window | `JARVIS_NUM_CTX=16384`; Ollama `/api/ps` reported `context_length: 16384` during the pilot |
| OpenJarvis loop guard (default, not configured by us, same for all groups) | max 3 identical calls, per-tool budget 5, ping-pong window 6 |
| Order | task 1: A B C, task 2: B C A, task 3: C A B; one model warm-up run before (excluded) |
| Isolation | probe verified exact tool sets A/B/C and effective config before the pilot (reconstructed loading path, not intercepted model request) |
| Embedding cache | warm: 6679 hits, 0 misses in the warm-up and in every measured index build |

## Per-run results

Outcome per the predefined rubric. Points = required-claim points.

| # | Task | Grp | Answer | Points | Outcome | Citations | Wall s | Adj. wall s* | Infer. | Prompt tok | Compl. tok | Tool calls (ok/blocked/err) | Tools used |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | exact | A | yes | 4.5/5 | fail† | 3/3 | 14.3 | 14.3 | 4 | 6,091 | 683 | 3 (3/0/0) | search, extract×2 |
| 2 | exact | B | yes | 4.5/5 | fail† | 3/3 | 22.7 | 16.3 | 6 | 14,898 | 704 | 5 (5/0/0) | semantic, extract×2, search×2 |
| 3 | exact | C | yes | 5/5 | **full** | 3/3 | 23.4 | 16.9 | 6 | 16,925 | 799 | 5 (5/0/0) | semantic, extract×2, search×2 |
| 4 | natural | B | yes | 3.5/4 | **partial** | 4/4 | 19.0 | 12.5 | 3 | 6,439 | 530 | 2 (2/0/0) | semantic, extract |
| 5 | natural | C | yes | 1.5/4 | fail | 3/3 | 17.6 | 11.1 | 3 | 7,927 | 427 | 2 (2/0/0) | semantic, extract |
| 6 | natural | A | **no (max turns)** | 0/4 | fail | 0/0 | 14.1 | 14.1 | 10 | 26,306 | 551 | 10 (4/4/2) | search×10 |
| 7 | cross | C | yes | 1/5 | fail | 4.5/7 | 29.2 | 22.7 | 2 | 6,565 | 1,167 | 1 (1/0/0) | get_task_context |
| 8 | cross | A | **no (max turns)** | 0/5 | fail | 0/0 | 14.7 | 14.7 | 10 | 43,585 | 513 | 10 (6/3/1) | search×6, extract×4 |
| 9 | cross | B | **no (max turns)** | 0/5 | fail | 0/0 | 27.5 | 21.0 | 10 | 61,409 | 998 | 17 (7/10/0) | semantic, extract×8, search×8 |

\* Adjusted wall = wall minus measured in-memory index build (`build_seconds` from the
tool event log). It is **not** user-observed latency.
† 4.5/5 points, but a claim contradicting the cited code counts as fabricated under the
predefined rubric, and a fabricated claim about a required item rules out "partial".

All nine runs exited normally (`status: completed`); three ended with
"Maximum turns reached without a final answer." No unexpected tools, no missing
telemetry/trace/event artifacts, inference count equalled turns in every run,
and no run exceeded 47% of the reported 16k context.

## Group aggregates

| Metric | A (baseline) | B (+semantic) | C (+context) |
|---|---|---|---|
| Answers produced | 1/3 | 2/3 | 3/3 |
| Outcomes full / partial / fail | 0/0/3 | 0/1/2 | 1/0/2 |
| Claim points | 4.5/14 | 8.0/14 | 7.5/14 |
| Mean claim fraction | 0.30 | 0.59 | 0.53 |
| Citation accuracy (answered runs only) | 3/3 | 7/7 | 10.5/13 (0.81) |
| Fabricated claims | 1 | 2 | 2 |
| Wall time, sum (s) | 43.1 | 69.1 | 70.2 |
| Adjusted wall, sum (s)* | 43.1 | 49.8 | 50.7 |
| Inference time, sum (s) | 28.6 | 35.6 | 36.0 |
| Inferences | 24 | 19 | 11 |
| Prompt tokens (engine-reported) | 75,982 | 82,746 | 31,417 |
| Completion tokens | 1,747 | 2,232 | 2,393 |
| Tool calls requested / successful | 23 / 13 | 24 / 14 | 8 / 8 |
| Calls blocked by loop guard | 7 | 10 | 0 |
| Tool errors (bad arguments) | 3 | 0 | 0 |
| Tool output chars | 28,109 | 33,367 | 28,096 |
| Index build, sum (s) | 0 | 19.3 | 19.5 |

Citation accuracy covers only answered runs; A's 3/3 comes from a single answer.

### Comparisons (descriptive, n = 3 per group)

- **A vs B (semantic search):** B produced one more answer (task 2) and more claim points
  (8.0 vs 4.5), with more prompt tokens (+6,764), more total wall time (+26.1 s, of which
  19.3 s was index build) and no reduction in blocked calls. On task 3 both A and B
  exhausted 10 turns; B used the most tokens of any run (61,409).
- **B vs C (Context Engine):** on tasks 1 and 2 the C agent never called
  `get_task_context`; it made the same tool calls as B (identical sequence on task 1,
  identical semantic candidates on task 2). The B/C differences on those tasks (task 1:
  C full vs B fail; task 2: B partial vs C fail) therefore come from generation variance
  under different tool lists, not from the Context Engine. On task 3, `get_task_context`
  was the only call; it avoided turn exhaustion and used 6,565 prompt tokens instead of
  61,409, but returned the wrong code path (see below) and the answer failed.
- **A vs C (complete toolkit):** C answered all three tasks and had one full outcome; A
  answered one. C used 59% fewer prompt tokens in total (31,417 vs 75,982) and 8 vs 23 tool
  calls, but took more wall time (+27.2 s; +7.7 s adjusted) and its claim points (7.5 vs 4.5)
  come mostly from the B-equivalent behaviour on tasks 1 and 2.

### Per task

- **Exact lookup:** all three groups found the right code quickly; A was fastest (14.3 s,
  6,091 tokens). Scores differ only on the "other types" normalization detail, which two
  answers misstated. Semantic tools gave no advantage on this task.
- **Natural language:** A never located `num_ctx`. It searched multi-word literals
  ("context window ollama", 0 matches), then used `path` values without `src/`
  ("Search path not found."), then was blocked by the loop guard. B and C:
  `semantic_search` ranked `_default_num_ctx` first and `_ollama_request_options` third;
  B answered well (3.5/4), C read the same code but answered incompletely (1.5/4).
- **Cross-module:** no group produced a correct answer. A and B exhausted 10 turns
  (B made 17 tool requests, 10 blocked). C's `get_task_context` filled its 12,000-char
  budget with `server/agent_manager_routes.py`, `system/builder.py`, `cli/chat_cmd.py` and
  `sdk.py`, but not `cli/ask.py::_run_agent` or `mcp/loader.py::load_mcp_tools_from_config`.
  The model summarized that code (the `jarvis chat` and server paths) as the `jarvis ask`
  path and invented a YAML config location.

## Autonomous tool selection

- `semantic_search` was chosen first in all 5 runs where it was available (B×3, C×2 of 3).
- `get_task_context` was chosen in 1 of 3 C runs (task 3, as the only call).
  On tasks 1 and 2 the agent preferred `semantic_search` + `extract_source`.
- `search_code` was used in every A run and in the B/C runs of tasks 1 and 3.

## Index initialization overhead

Every B and C run built the in-memory index in its first semantic call: 6.41–6.54 s
(`build_seconds`), 6.56–8.04 s for that first tool call in total, with 6679/6679 embedding
cache hits and 0 misses. This is 19.3–19.5 s across three runs per group, i.e. 28–37% of
those runs' wall time. It is paid per agent process because each run starts a new MCP
server.

## Unexpected findings

1. OpenJarvis's default loop guard capped calls per tool at 5 and blocked 17 calls in
   A/B runs; it was not configured or recorded in the pilot design. It applied equally
   to all groups but penalizes strategies that need many calls (mainly the baseline).
2. `search_code` usability problems seen in the baseline: multi-word literal queries
   return nothing, `path` without the `src/` prefix fails with "Search path not found.",
   and a file passed as `path` fails. These are baseline weaknesses, not tuned here.
3. OpenJarvis traces misattribute arguments when the agent issues parallel tool calls
   (run 9: `extract_source` steps listed with `search_code` arguments), and blocked calls
   are absent from traces. The toolkit event log (executed calls only) is consistent.
4. Identical tool outputs led to different answers under different tool lists (runs 2/3),
   showing generation variance even at temperature 0.
5. `prompt_tokens` equalled `prompt_tokens_evaluated` in every inference. In OpenJarvis
   `prompt_tokens = max(Ollama prompt_eval_count, estimate)` and `evaluated =
   prompt_eval_count`, so these are engine-reported counts, not independent tokenizer
   measurements. No inference reported a prompt larger than the context window.

## Limitations

- One sample per cell; order is balanced but not randomized; results are not significant.
- The tasks, rubric and toolkit were written by the same assistant that scored the
  answers. Blinding was partial: six answers were shuffled and scored without group or
  metrics, but the scorer had seen run-level status summaries, and the three max-turn
  failures are self-identifying.
- Single repository (OpenJarvis) and a 4B model; behaviour may differ for larger models.
- Searchable scope differs: `search_code` and `extract_source` cover all eligible Python
  files including tests (1448 files); the semantic index excludes tests (6679 chunks
  from non-test files). No pilot task required test files.
- The isolation probe reconstructs OpenJarvis's tool loading path; it does not
  intercept the request sent to the model.
- The predefined outcome rule is strict: one contradicting sub-claim turns a 4.5/5
  answer into "fail". Points are reported for that reason; the rule was not changed.
- Wall time includes OpenJarvis start-up and MCP server start-up; adjusted wall time
  only removes the measured index build.

## Does the Context Engine show incremental value in this pilot?

No. It was selected once, it retrieved the wrong code path for the only task where it
was used, and that answer failed. Its token and turn savings on task 3 are real, but
they came with an incorrect answer. The answer-rate advantage of C over A comes mostly
from `semantic_search` on task 2, which B shows as well.
