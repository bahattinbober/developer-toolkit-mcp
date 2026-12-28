# Retrieval

`get_task_context` turns a natural-language question into a bounded package
of source excerpts. This page describes how candidates are found, ranked and
packed, and which alternatives were measured.

## Documents

Every Python function, method and class in the workspace becomes one
*document* (`retrieval/documents.py`): file, qualified name
(`Class.method`), kind, line range, signature, docstring (first 2 000
characters) and source (first 6 000 characters). Test files are excluded from the semantic index by default.
Two documents can share a qualified name (a property getter and setter);
they keep separate document ids.

## Rankers

| Ranker | How it works | Needs Ollama |
|---|---|---|
| Semantic | `nomic-embed-text` embeddings of the document text; cosine similarity to the embedded query (`vector_index.py`). Good at paraphrases, weak on exact rare identifiers. | yes |
| BM25 | Okapi BM25 (k1 = 1.5, b = 0.75) over the same documents; the tokenizer splits snake_case and camelCase. Good at exact names, weak when the question uses different words than the code. | no |
| Lexical (`method="lexical"`) | Older keyword scoring over file and symbol names (`context/candidate_selector.py`); used when no embedding server is available. | no |

## Reciprocal Rank Fusion (default)

RRF combines rankings using only positions, not scores, so semantic
similarities and BM25 scores do not need to be calibrated against each other.
For a document *d* and rankings *R*:

```
RRF(d) = Σ_{r ∈ R, d ∈ r}  w_r / (k + rank_r(d))
```

with `k = 60`, all weights `w_r = 1`, and each ranking truncated to its top
500 hits (`RRFConfig(k=60, depth=500)` in `retrieval/semantic_engine.py`).
Ties are broken by best single rank, then file, then qualified name, so the
result is deterministic.

Example: a document ranked 1st by BM25 and 30th semantically scores
`1/61 + 1/90 = 0.0275`; a document ranked 2nd semantically but absent from
BM25 scores `1/62 = 0.0161`. A symbol that both rankers find moderately good
therefore beats one that only one ranker loves.

Candidates carry `rank`, `score = 1000 - rank` (what the packer sorts by),
`rrf_score`, `semantic_score` (if present in the semantic ranking) and
`reasons` (`semantic_similarity`, `bm25_match`).

## Packing and budget

`context/budget.py:pack_context` walks candidates in score order and adds a
chunk per symbol: at most 120 lines per chunk, 20 chunks, 8 000 characters
per file, and the caller's `max_chars` (default 12 000) for all source text.
Lines already packed for an earlier candidate are not packed again
(covered ranges are subtracted), whitespace-only residue is skipped, and
truncated chunks are flagged. The budget counts **source characters**, not
tokens: as a rough guide, 12 000 characters of Python is about 3 000–4 000
tokens, plus about 1 000–1 500 characters of JSON metadata.

## Why RRF is the default

Evidence item recall is the share of labelled evidence regions with at least
50 % of their lines in the 12 000-character package. Sources:
`benchmarks/results/stage33/offline-*.json` and
`benchmarks/results/stage35/offline-confirm-20261227.json`.

| Ranking | Stage 33 dev (20) | Stage 33 validation (10) | Stage 33 held-out (30) | Stage 35 evaluation (30) |
|---|---|---|---|---|
| BM25 | 0.579 | 0.558 | 0.458 | 0.434 |
| Semantic (previous default) | 0.608 | 0.550 | 0.506 | **0.571** |
| **RRF (current default)** | **0.654** | **0.583** | **0.572** | 0.509 |

RRF was better than semantic-only ranking on the three Stage 33 sets. On the
fresh Stage 35 set it was worse: −0.06, paired 95 % CI −0.16 … +0.03, not
significant. RRF still ranked the first relevant symbol higher there (MRR
0.561 vs 0.479). RRF remains the default because it was better on more sets
and needs no extra model call. It is **not** better on every repository, and
`method="semantic"` remains available.

In absolute terms, retrieval is far from complete. The target was 0.75, and
no configuration reached it: 40–50 % of the labelled evidence does not fit
in a 12 000-character package.

## Measured and rejected alternatives

On the Stage 33 sets unless noted (`STAGE33_RETRIEVAL_OPTIMIZATION_TR.md`):

| Idea | Result |
|---|---|
| Window index + matched-window packing (A2) | Helped large functions on one set, worse overall (held-out 0.442). Off. |
| Smaller chunks / more chunks | +0.02 on development, −0.05 on validation. Rejected. |
| Suffix stemming, identifier list, window fusion | No gain or worse. Rejected. |
| Deterministic multi-step follow-up retrieval | Neutral on development, +0.04 on validation, held-out 0.453. Rejected. |
| Local-LLM query expansion (Stage 33 "H") | +0.07 on validation; on the Stage 33 held-out set equal to RRF at 12k (0.564 vs 0.572), better at 8k, worse at 24k; on the Stage 35 set better (0.589 vs 0.509). Costs one model call per query. Kept only as a benchmark configuration (`benchmarks/stage33_retrieval.py`), not in the product. |

## Limitations

- Python only. Non-Python files are not indexed or searchable.
- Dependency expansion only runs when the workspace has a `src/` directory.
- The index is stale until refreshed after edits.
- Questions whose wording shares nothing with the code and whose meaning is
  far from any docstring remain hard for every ranker tested.
