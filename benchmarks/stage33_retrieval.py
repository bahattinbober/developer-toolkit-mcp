"""Stage 33 experimental retrieval configurations (registered into stage33_lab).

Off by default; nothing here is used by the MCP server. Each configuration is
documented in STAGE33_RETRIEVAL_OPTIMIZATION_TR.md with its hypothesis and
measured outcome.

Cycle 1 (packing breadth): ``P{ranker}_L{lines}_K{chunks}`` packs with a
per-chunk line cap ``lines`` and a chunk limit ``chunks`` instead of the
production 120 lines / 20 chunks. Rankers: ``rrf``, ``sem`` (A0 semantic),
``bm25``, ``win`` (window semantic + matched window).

Cycle 2 (query/ranking): ``Q*`` configurations, see below.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict

from run_grounded_evaluation import RRF_K, PackingOptions
from stage33_lab import CONFIGS, Lab, register

from developer_toolkit.context.budget import pack_context
from developer_toolkit.context.dependency_expansion import expand_dependencies
from developer_toolkit.context.formatter import format_compact_context
from developer_toolkit.context.scope_expansion import expand_scopes
from developer_toolkit.retrieval.fusion import reciprocal_rank_fusion
from developer_toolkit.retrieval.tokenizer import tokenize


def pack(
    lab: Lab,
    query: str,
    ranking: list[str],
    method: str,
    budget: int,
    max_chunks: int,
    *,
    representation: str = "symbol",
    max_lines: int = 120,
    per_file: int | None = None,
    match_windows: bool = False,
    scopes: bool = True,
) -> tuple[dict, str]:
    """The production post-selection pipeline with packing parameters exposed."""

    rankers = lab.rankers[representation]
    primary = rankers.candidates(ranking, method)
    expanded = (
        expand_scopes(lab.config, primary, max_seeds=3, max_parents=2)["candidates"]
        if scopes
        else []
    )
    if lab.graph is None:
        dependencies = {"enabled": True, "status": "source_root_missing", "seed_modules": [], "related_modules": []}
    else:
        dependencies = {
            "enabled": True,
            "status": "completed",
            **expand_dependencies(lab.graph, primary, max_depth=1, max_seeds=3, limit=15),
        }
    package = pack_context(
        lab.config,
        primary + expanded,
        max_chars=budget,
        max_chunks=max_chunks,
        max_lines_per_chunk=max_lines,
        max_chars_per_file=per_file or min(8000, budget),
        match_windows=match_windows,
    )
    result = {
        "task": query,
        "selection": {"method": method, "candidate_limit": 50, "total_candidates": len(primary), "truncated": False, "parse_errors": 0},
        "scope_expansion": {"total_expanded": len(expanded), "extraction_errors": 0},
        "dependencies": dependencies,
        "context": package,
    }
    return result, format_compact_context(result)


def _ranking(lab: Lab, ranker: str, query: str) -> tuple[list[str], str, str]:
    """(ranking, method label, representation)."""

    if ranker == "rrf":
        return lab.rankers["symbol"].rrf(query), "rrf_semantic_bm25", "symbol"
    if ranker == "sem":
        return lab.rankers["symbol"].semantic(query), "semantic", "symbol"
    if ranker == "bm25":
        return lab.rankers["symbol"].bm25_rank(query), "bm25", "symbol"
    if ranker == "win":
        return lab.rankers["window"].semantic(query), "semantic", "window"
    if ranker in RANKERS:
        return RANKERS[ranker](lab, query), "rrf_semantic_bm25", "symbol"
    raise ValueError(ranker)


def register_packing(ranker: str, lines: int, chunks: int) -> str:
    name = f"P{ranker}_L{lines}_K{chunks}"

    def build(lab: Lab, query: str, budget: int, max_chunks: int):
        ranking, method, representation = _ranking(lab, ranker, query)
        result, compact = pack(
            lab,
            query,
            ranking,
            method,
            budget,
            chunks,
            representation=representation,
            max_lines=lines,
            match_windows=representation == "window",
        )
        meta = {"representation": representation, "lines": lines, "chunks": chunks}
        if ranker in ("rrfrw", "rrfrw2"):
            entry = rewrite(query)
            meta["internal_llm"] = {
                "model": entry["model"],
                "prompt_tokens": entry["prompt_tokens"],
                "completion_tokens": entry["completion_tokens"],
                "seconds": entry["seconds"],
            }
        return result, compact, ranking, meta

    CONFIGS[name] = build
    return name


for _ranker in ("rrf", "sem", "bm25", "win"):
    for _lines in (30, 40, 60, 80, 120):
        for _chunks in (20, 30, 40):
            register_packing(_ranker, _lines, _chunks)


# ---------------------------------------------------------------------------
# Cycle 2: query normalisation and ranking.
# ---------------------------------------------------------------------------

SUFFIXES = ("ations", "ation", "ings", "ing", "ers", "er", "ions", "ion", "ed", "ly", "ies", "es", "s")


def light_stem(token: str) -> str:
    """Deterministic, language-generic suffix stripping (no dictionary)."""

    for suffix in SUFFIXES:
        if len(token) - len(suffix) >= 4 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


class StemmedBM25:
    """BM25 over the same documents with light stemming on both sides."""

    def __init__(self, lab: Lab, k1: float = 1.5, b: float = 0.75) -> None:
        rankers = lab.rankers["symbol"]
        self.ids: list[str] = []
        self.tf: list[dict[str, int]] = []
        self.lengths: list[int] = []
        df: dict[str, int] = defaultdict(int)
        for document_id, document in sorted(rankers.documents.items()):
            text = f"{document.file} {document.qualified_name} {document.signature} {document.text}"
            counts: dict[str, int] = defaultdict(int)
            for token in tokenize(text):
                counts[light_stem(token)] += 1
            self.ids.append(document_id)
            self.tf.append(counts)
            self.lengths.append(sum(counts.values()))
            for term in counts:
                df[term] += 1
        self.n = len(self.ids)
        self.avg = sum(self.lengths) / max(1, self.n)
        self.idf = {t: math.log(1 + (self.n - d + 0.5) / (d + 0.5)) for t, d in df.items()}
        self.k1, self.b = k1, b

    def rank(self, query: str, limit: int = 500) -> list[str]:
        terms = {light_stem(t) for t in tokenize(query)}
        scores = []
        for index, counts in enumerate(self.tf):
            score = 0.0
            norm = self.k1 * (1 - self.b + self.b * self.lengths[index] / self.avg)
            for term in terms:
                f = counts.get(term)
                if f:
                    score += self.idf[term] * f * (self.k1 + 1) / (f + norm)
            if score > 0:
                scores.append((-score, self.ids[index]))
        scores.sort()
        return [document_id for _, document_id in scores[:limit]]


_STEMMED: dict[int, StemmedBM25] = {}


def stemmed(lab: Lab) -> StemmedBM25:
    if id(lab) not in _STEMMED:
        _STEMMED[id(lab)] = StemmedBM25(lab)
    return _STEMMED[id(lab)]


def fuse(lab: Lab, rankings: dict[str, list[str]], weights: dict[str, float] | None = None) -> list[str]:
    documents = lab.rankers["symbol"].documents
    if weights is None:
        fused = reciprocal_rank_fusion(
            {name: [(documents[i].file, i) for i in ranking] for name, ranking in rankings.items()},
            k=RRF_K,
            limit=500,
        )
        return [hit.qualified_name for hit in fused]
    scores: dict[str, float] = defaultdict(float)
    for name, ranking in rankings.items():
        for position, document_id in enumerate(ranking, 1):
            scores[document_id] += weights.get(name, 1.0) / (RRF_K + position)
    return [d for d, _ in sorted(scores.items(), key=lambda item: (-item[1], item[0]))][:500]


IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")


def identifier_ranking(lab: Lab, query: str) -> list[str]:
    """Documents whose name equals an identifier-like query token (snake,
    camel or dotted). Generic: uses only the query text and symbol names."""

    tokens = {
        t
        for t in IDENTIFIER.findall(query)
        if "_" in t or re.search(r"[a-z][A-Z]", t) or (t[0].isupper() and len(t) > 3)
    }
    if not tokens:
        return []
    out = []
    for document_id, document in sorted(lab.rankers["symbol"].documents.items()):
        last = document.qualified_name.rsplit(".", 1)[-1]
        if last in tokens or document.qualified_name in tokens:
            out.append(document_id)
    return out


def r_rrf_stem(lab: Lab, query: str) -> list[str]:
    return fuse(lab, {"semantic": lab.rankers["symbol"].semantic(query), "bm25": stemmed(lab).rank(query)})


def r_rrf3(lab: Lab, query: str) -> list[str]:
    """semantic + BM25 + stemmed BM25 (three-way RRF)."""

    rankers = lab.rankers["symbol"]
    return fuse(
        lab,
        {
            "semantic": rankers.semantic(query),
            "bm25": rankers.bm25_rank(query),
            "stem": stemmed(lab).rank(query),
        },
    )


def r_rrf_win(lab: Lab, query: str) -> list[str]:
    """semantic(symbol) + semantic(window) + BM25."""

    return fuse(
        lab,
        {
            "semantic": lab.rankers["symbol"].semantic(query),
            "window": lab.rankers["window"].semantic(query),
            "bm25": lab.rankers["symbol"].bm25_rank(query),
        },
    )


def r_rrf_id(lab: Lab, query: str) -> list[str]:
    """RRF plus an exact-identifier list (only when the query has identifiers)."""

    rankers = lab.rankers["symbol"]
    lists = {"semantic": rankers.semantic(query), "bm25": rankers.bm25_rank(query)}
    identifiers = identifier_ranking(lab, query)
    if identifiers:
        lists["identifier"] = identifiers
    return fuse(lab, lists)


RANKERS = {
    "rrfstem": r_rrf_stem,
    "rrf3": r_rrf3,
    "rrfwin": r_rrf_win,
    "rrfid": r_rrf_id,
}
for _ranker in RANKERS:
    for _lines in (40, 60, 120):
        for _chunks in (20, 30):
            register_packing(_ranker, _lines, _chunks)


__all__ = ["PackingOptions", "pack", "register", "register_packing"]


# ---------------------------------------------------------------------------
# Stage 33.5: bounded deterministic adaptive retrieval.
# ---------------------------------------------------------------------------

CALLED = re.compile(r"(?:\.|\b)([A-Za-z_][A-Za-z0-9_]{2,})\s*\(")


def adaptive_ranking(
    lab: Lab,
    query: str,
    budget: int,
    *,
    base: str = "rrf",
    lines: int = 120,
    chunks: int = 20,
    first_share: float = 0.5,
    relevance_depth: int = 200,
    max_iterations: int = 3,
    max_followups: int = 8,
) -> tuple[list[str], dict]:
    """Reorder a base ranking with up to ``max_iterations`` - 1 follow-ups.

    Iteration 1 packs the base ranking with ``first_share`` of the budget.
    Assessment: (a) names called in the packed code that resolve to repository
    symbols not yet packed; (b) query terms absent from the packed text.
    Follow-up: (a) referenced symbols are admitted only if they rank within
    ``relevance_depth`` of the base ranking (relevance filter; addresses the
    Stage 31 call-expansion failure of adding unrelated helpers); (b) a second
    retrieval on the uncovered terms. Terminates when nothing new is found,
    the iteration limit is reached, or the budget share is spent. Returns the
    final ranking (packed-first, then follow-ups, then the rest) and a trace.
    """

    ranking, _, _ = _ranking(lab, base, query)
    documents = lab.rankers["symbol"].documents
    position = {document_id: index for index, document_id in enumerate(ranking)}
    by_last: dict[str, list[str]] = defaultdict(list)
    for document_id, document in documents.items():
        by_last[document.qualified_name.rsplit(".", 1)[-1]].append(document_id)

    ordered: list[str] = []
    trace: dict = {"iterations": []}
    pending = list(ranking)
    share = int(budget * first_share)
    query_terms = {light_stem(t) for t in tokenize(query)}
    for iteration in range(max_iterations):
        current = ordered + [d for d in pending if d not in ordered]
        result, _ = pack(lab, query, current, "rrf_semantic_bm25", share, chunks, max_lines=lines)
        packed_chunks = result["context"]["chunks"]
        packed_ids = []
        for chunk in packed_chunks:
            rank = chunk.get("candidate_rank")
            if rank and rank <= len(current) and current[rank - 1] not in packed_ids:
                packed_ids.append(current[rank - 1])
        for document_id in packed_ids:
            if document_id not in ordered:
                ordered.append(document_id)
        text = "\n".join(chunk["content"] for chunk in packed_chunks)
        covered_terms = {light_stem(t) for t in tokenize(text)}
        uncovered = sorted(query_terms - covered_terms)
        referenced = []
        for name in dict.fromkeys(CALLED.findall(text)):
            for document_id in by_last.get(name, []):
                if (
                    document_id not in ordered
                    and position.get(document_id, 10**9) < relevance_depth
                    and document_id not in referenced
                ):
                    referenced.append(document_id)
        referenced.sort(key=lambda d: position.get(d, 10**9))
        followups = referenced[:max_followups]
        if len(uncovered) >= 2 and iteration + 1 < max_iterations:
            extra, _, _ = _ranking(lab, base, " ".join(uncovered))
            followups += [d for d in extra[:max_followups] if d not in ordered and d not in followups]
        trace["iterations"].append(
            {"packed": len(packed_ids), "uncovered_terms": len(uncovered), "referenced": len(referenced), "followups": len(followups)}
        )
        if not followups or iteration + 1 == max_iterations:
            break
        ordered.extend(followups)
        pending = [d for d in pending if d not in ordered]
        share = budget if iteration + 1 == max_iterations - 1 else int(budget * min(1.0, first_share * (iteration + 2)))
    final = ordered + [d for d in ranking if d not in ordered]
    return final, trace


def register_adaptive(name: str, **parameters) -> None:
    def build(lab: Lab, query: str, budget: int, max_chunks: int):
        final, trace = adaptive_ranking(lab, query, budget, **parameters)
        result, compact = pack(
            lab, query, final, "rrf_semantic_bm25", budget, parameters.get("chunks", 20),
            max_lines=parameters.get("lines", 120),
        )
        return result, compact, final, {"adaptive": trace}

    CONFIGS[name] = build


register_adaptive("AD_rrf")
register_adaptive("AD_rrf_refs_only", max_iterations=2)
register_adaptive("AD_rrf_share35", first_share=0.35)


# ---------------------------------------------------------------------------
# Cycle 3: bounded local-LLM query expansion (33.4.1).
# ---------------------------------------------------------------------------

import hashlib
import json
import os
import urllib.request
from pathlib import Path

REWRITE_MODEL = os.environ.get("STAGE33_REWRITE_MODEL", "qwen3.5:4b")
REWRITE_CACHE = Path(os.environ.get("STAGE33_REWRITE_CACHE", "benchmarks/results/stage33/rewrite-cache.jsonl"))
REWRITE_PROMPT = (
    "A developer asks a question about a Python code base. Write the words that "
    "are likely to appear in the relevant source code: probable function, class, "
    "method, variable and configuration names (snake_case or CamelCase), error "
    "names and technical synonyms. Output one line of at most 25 space-separated "
    "terms, nothing else.\n\nQuestion: "
)
_REWRITES: dict[str, dict] = {}
REWRITE_STATS = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "seconds": 0.0}


def _load_rewrites() -> None:
    if _REWRITES or not REWRITE_CACHE.exists():
        return
    for line in REWRITE_CACHE.read_text().splitlines():
        entry = json.loads(line)
        _REWRITES[entry["key"]] = entry


def rewrite(query: str) -> dict:
    """Deterministic (temperature 0, seed 0) expansion, cached by query hash.

    Every model call is recorded with its token counts so the cost can be
    charged to the toolkit side of any comparison.
    """

    _load_rewrites()
    key = hashlib.sha256(f"{REWRITE_MODEL}\n{REWRITE_PROMPT}\n{query}".encode()).hexdigest()
    if key in _REWRITES:
        return _REWRITES[key]
    body = {
        "model": REWRITE_MODEL,
        "messages": [{"role": "user", "content": REWRITE_PROMPT + query}],
        "stream": False,
        "think": False,
        "options": {"temperature": 0, "seed": 0, "num_predict": 96, "num_ctx": 2048},
    }
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)
    text = " ".join(data["message"].get("content", "").split())[:600]
    entry = {
        "key": key,
        "model": REWRITE_MODEL,
        "terms": text,
        "prompt_tokens": data.get("prompt_eval_count"),
        "completion_tokens": data.get("eval_count"),
        "seconds": round((data.get("total_duration") or 0) / 1e9, 3),
    }
    _REWRITES[key] = entry
    REWRITE_CACHE.parent.mkdir(parents=True, exist_ok=True)
    with REWRITE_CACHE.open("a") as handle:
        handle.write(json.dumps(entry) + "\n")
    return entry


def r_rrf_rewrite(lab: Lab, query: str) -> list[str]:
    """RRF over (semantic, BM25) of the original query and BM25 of the
    expansion terms."""

    terms = rewrite(query)["terms"]
    rankers = lab.rankers["symbol"]
    return fuse(
        lab,
        {
            "semantic": rankers.semantic(query),
            "bm25": rankers.bm25_rank(query),
            "bm25_expanded": rankers.bm25_rank(terms) if terms else [],
        },
    )


def r_rrf_rewrite_all(lab: Lab, query: str) -> list[str]:
    """As above plus semantic search on query + expansion."""

    terms = rewrite(query)["terms"]
    rankers = lab.rankers["symbol"]
    lists = {"semantic": rankers.semantic(query), "bm25": rankers.bm25_rank(query)}
    if terms:
        lists["bm25_expanded"] = rankers.bm25_rank(terms)
        lists["semantic_expanded"] = rankers.semantic(f"{query} {terms}")
    return fuse(lab, lists)


RANKERS["rrfrw"] = r_rrf_rewrite
RANKERS["rrfrw2"] = r_rrf_rewrite_all
for _ranker in ("rrfrw", "rrfrw2"):
    for _lines in (40, 120):
        register_packing(_ranker, _lines, 20)
