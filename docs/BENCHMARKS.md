# Benchmarks

This project adopts a retrieval change only if it is measured. This page
explains the method, the task sets and the results, and how to reproduce
them. All raw results are in `benchmarks/results/`.

## Task sets

Each task is a question about a pinned repository snapshot. Its labels are:

- **evidence regions**: a file, a line range and anchor strings that must
  occur in that range;
- **required claims**: facts a correct answer states, each with keyword
  groups for automatic scoring;
- **hard negatives**: plausible but wrong locations.

A verifier (`benchmarks/grounded_tasks.py`) checks every label against the
pinned commit, using AST for symbols and anchor strings for line ranges.

| Set | Tasks | Repositories | Use |
|---|---|---|---|
| Stage 33 development / validation | 20 / 10 | OpenJarvis, Celery, MCP Python SDK | tuning / checking |
| Stage 33 held-out | 30 | same | used once (Stage 33); now exposed |
| **Stage 35 evaluation** | 30 | httpx 0.29.0, Starlette 1.10.0, Click 8.5.1 | fresh confirmatory set |

The Stage 35 set (`benchmarks/grounded_tasks_stage35_eval.json`, sha256
`ecb33bf8…f6ad`) was built as follows:

- Three isolated LLM author agents wrote it, one per repository. Each saw
  only its own corpus and the label checker, never model answers.
- Each repository has 10 categories, including `insufficient_evidence`
  (the requested feature does not exist).
- Spares were removed by a rule declared in advance.
- The set was frozen by a hash test before any run.

Limitations: no human wrote or reviewed the labels, and the tasks are not
derived from real issues.

## Retrieval evaluation (no agent)

`benchmarks/stage33_offline.py` runs each ranking through the production
packing pipeline at 4k, 8k, 12k and 24k characters. The primary metric is
**evidence-item recall at 12k**: the share of evidence regions with at least
half of their lines in the package. It is deterministic and needs only the
embedding model.

## Agent evaluation

The harness is `benchmarks/stage35_agent.py`, built on the Stage 33
single-loop harness. All conditions share these settings:

- an Ollama chat model at temperature 0, seed 0, `think=false`;
- 16 384 context tokens and at most 2 048 output tokens;
- tool outputs of at most 12 000 characters;
- history compaction for every condition: once a prompt exceeds 75 % of the
  window, older tool outputs are replaced by a placeholder, keeping the
  latest two;
- an explicit turn budget, after which a final answer is forced.

| Condition | Tools |
|---|---|
| N (native) | `list_dir`, `glob`, `grep` (literal unless `regex=true`; see the sensitivity run), line-range `read_file`, `find_definition` |
| P (product) | N + `get_task_context` through the production `SemanticService.context` (default RRF, 12 000 characters) |
| Stage 33 B / E | B = N without `find_definition` and without compaction; E = B + RRF context (benchmark implementation, shown identical to production on 20/20 development tasks) |

Metrics:

- **Processed tokens**: the sum of prompt and completion tokens over all
  turns, plus any model tokens used inside tools. Prompt tokens are counted
  again every turn, which is how a local model actually processes them.
  This is not an API bill.
- **Claim coverage**: the share of required claims whose keyword groups all
  appear in the answer.
- **Evidence recall** of the files and lines the answer cites.
- **Hallucination proxies**: cited paths, line ranges or identifiers that do
  not exist.
- **Abstention**, turns, tool calls, wall time, forced finals, overflows and
  failures.
- **Secondary judge**: a blinded `qwen3:4b` judge labels each reference fact
  as supported, contradicted or absent. It is an automated proxy, not human
  review.

The unit of analysis is the task. Runs are deterministic, so a repeated run
is not a new sample. Comparisons are paired by task, using a bootstrap 95 %
CI (10 000 resamples), wins/losses/ties, a sign test and Cohen's d_z. The
Stage 35 protocol and its acceptance criteria were committed before the runs
(`STAGE35_EVALUATION_PROTOCOL_TR.md`).

## Results

### Retrieval, evidence-item recall at 12 000 characters

| Ranking | S33 dev (20) | S33 val (10) | S33 held-out (30) | S35 fresh (30) |
|---|---|---|---|---|
| BM25 | 0.579 | 0.558 | 0.458 | 0.434 |
| Semantic | 0.608 | 0.550 | 0.506 | 0.571 |
| RRF (default) | 0.654 | 0.583 | 0.572 | 0.509 |
| RRF + LLM query expansion (experimental) | 0.662 | 0.650 | 0.564 | 0.589 |

On the fresh set, RRF − semantic = −0.062 (95 % CI −0.156 … +0.027, not
significant). RRF does place the first target higher there (MRR 0.561 vs
0.479). No configuration reaches the 0.75 target on any held-out set.
Sources: `benchmarks/results/stage33/offline-*.json` and
`benchmarks/results/stage35/offline-confirm-20261227.json`.

### Agent, Stage 33 held-out (`qwen3.5:4b`, 10 turns)

| | B native | E + RRF context | H + RRF with LLM query rewriting (experimental, not in the product) |
|---|---|---|---|
| Median processed tokens | 36 122 | 5 937 (−84 %) | 5 994 |
| Mean processed tokens | 40 977 | 20 614 (−50 %) | 14 418 |
| Claim coverage | 0.631 | 0.775 (+0.14, CI +0.04 … +0.27) | 0.828 |
| Fabrication proxy | 0.13 | 0.07 | 0.10 |
| Turn limit reached | 17/30 | — | — |

E used the benchmark implementation of RRF. H − E was not significant. The
B baseline had the same literal-`grep` flaw as Stage 35 N and was not re-run.

Source: `benchmarks/results/stage33/agent-holdout-20261227.jsonl`. The
fabrication proxy of the old A0 default was corrected from 0.13 to 0.10
after a scoring fix (see `STAGE35_INITIAL_AUDIT_TR.md`).

### Agent, Stage 35 fresh set (pre-registered)

`qwen3.5:4b`, 30 tasks, one deterministic run per cell. Source:
`benchmarks/results/stage35/agent-confirm-20261227.jsonl` and
`agent-confirm-summary-4b.json`.

| Cell | Claim coverage | All claims | Evidence (lenient) | Fabrication | Median tokens | Mean tokens | p90 tokens | Forced final |
|---|---|---|---|---|---|---|---|---|
| N, 10 turns | 0.833 | 0.533 | 0.539 | 0.33 | 31 143 | 35 159 | 71 446 | 13/30 |
| N, 30 turns | 0.842 | 0.500 | 0.531 | 0.37 | 39 670 | 77 150 | 276 681 | 6/30 |
| P, 30 turns | 0.825 | 0.467 | 0.481 | 0.33 | 6 339 | 42 053 | 188 901 | 3/30 |

Paired comparison of P30 against N30:

- **Claim coverage:** −0.017 (CI −0.100 … +0.067).
- **Judge "supported":** −0.017 (CI −0.075 … +0.042).
- **Tokens:**
  - total −45 %;
  - median per task −84 %;
  - median of per-task ratios 0.66;
  - P30 cost more on 11 of 30 tasks.

Pre-registered criteria:

| Criterion | Met? |
|---|---|
| Efficiency | yes |
| Hallucination | yes |
| Accuracy non-inferiority (margin 0.05) | **no**: CI too wide |
| Transfer to `qwen3:8b` | **no** |

`qwen3:8b` answered without tools on 21 of 30 tasks (N30) and 20 of 30
(P30), and its claim coverage was 0.27–0.28. With thinking enabled
(exploratory): 0.43 coverage, still about half the tasks without tools, and
a fabrication proxy of 0.77–0.87.

Post-hoc sensitivity run: the native `grep` treated patterns literally,
and 123 of 219 grep calls (`a|b` patterns) returned nothing. The same 30
tasks were rerun with regex as the default (`--regex-grep`). The run was
done after the results were known, so it is a sensitivity check, not an
independent confirmation:

| Cell | Claim coverage | Median tokens |
|---|---|---|
| N30 | 0.867 | 61 857 |
| P30 | 0.850 | 6 758 |

- Claim coverage difference: −0.017 (CI −0.10 … +0.07).
- Total tokens: −51 %.
- P30 cost more on 6 of 30 tasks.

Source: `benchmarks/results/stage35/agent-sensitivity-regexgrep-20261228.jsonl`.

Exploratory runs on the Stage 33 development and validation tasks:

| | Claim coverage | Median tokens |
|---|---|---|
| N10 | 0.667 | 35 k |
| N30 | 0.761 | 65 k |
| P10 | 0.772 | 6.2 k |
| P30 | 0.797 | 6.2 k |

On those tasks the native baseline benefits from more turns, but its token
cost grows.

## Reproducing

```bash
# retrieval on the fresh set (needs the pinned corpora; see benchmarks/stage33_tasks.py REPOS)
PYTHONPATH=src:benchmarks uv run python benchmarks/stage33_offline.py --allow-final-holdout \
  --tasks benchmarks/grounded_tasks_stage35_eval.json --configs bm25,A0,rrf \
  --budgets 4000,8000,12000,24000 --cache-path /tmp/emb.sqlite3 --output /tmp/offline.json
# agent runs (resumable) and analysis
benchmarks/stage35_confirm.sh
PYTHONPATH=src:benchmarks:. uv run python benchmarks/stage35_analyze.py \
  --runs benchmarks/results/stage35/agent-confirm-20261227.jsonl \
  --tasks benchmarks/grounded_tasks_stage35_eval.json --model qwen3.5:4b --reference N30 --output /tmp/s.json
```

The corpora are the wheel contents of the locked dependency versions, each
committed once into a local git repository. `benchmarks/stage33_tasks.py`
records their commits. The labels are only valid for those exact snapshots.
