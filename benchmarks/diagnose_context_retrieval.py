"""Retrieval-only diagnosis of pilot run 7 (cross-module MCP tool loading, group C).

Reproduces get_task_context stage by stage with the production modules and
the arguments recorded in the pilot, then measures where the required target
symbols are ranked, kept or dropped. No agent, no LLM generation; the only
model call is the local embedding of queries.

Diagnostic only: target symbols and evidence ranges below come from the
manually verified pilot rubric. They are NOT used by any production code.

Usage:
    PYTHONPATH=src uv run python -m benchmarks.diagnose_context_retrieval \
        --pilot benchmarks/results/agent-pilot-20261206T120521Z.jsonl \
        --output benchmarks/results/diagnosis-run7-<stamp>.json
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import time
from pathlib import Path

import numpy as np

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.budget import pack_context
from developer_toolkit.context.candidate_selector import (
    select_candidates as lexical_candidates,
)
from developer_toolkit.context.dependency_expansion import expand_dependencies
from developer_toolkit.context.engine import build_context
from developer_toolkit.context.formatter import format_compact_context
from developer_toolkit.context.scope_expansion import expand_scopes
from developer_toolkit.context.task_analyzer import analyze_task
from developer_toolkit.retrieval.bm25 import BM25Index
from developer_toolkit.retrieval.embedding import normalize_vector
from developer_toolkit.retrieval.fusion import reciprocal_rank_fusion
from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine
from developer_toolkit.tools.dependency_graph import build_dependency_graph

# Required targets and the full expected path (from agent_pilot_tasks.json).
TARGETS = {
    "ask._run_agent": ("src/openjarvis/cli/ask.py", "_run_agent"),
    "loader.load_mcp_tools_from_config": (
        "src/openjarvis/mcp/loader.py",
        "load_mcp_tools_from_config",
    ),
}
PATH_SYMBOLS = {
    **TARGETS,
    "ask.ask": ("src/openjarvis/cli/ask.py", "ask"),
    "ask._build_tools": ("src/openjarvis/cli/ask.py", "_build_tools"),
    "config.resolve_mcp_servers": (
        "src/openjarvis/core/config.py",
        "resolve_mcp_servers",
    ),
    "config.resolve_json_or_file": (
        "src/openjarvis/core/config.py",
        "resolve_json_or_file",
    ),
    "mcp_adapter.MCPToolProvider.discover": (
        "src/openjarvis/tools/mcp_adapter.py",
        "MCPToolProvider.discover",
    ),
    "tool_names.resolve_tool_names": (
        "src/openjarvis/cli/_tool_names.py",
        "resolve_tool_names",
    ),
}
# Similar but different execution paths observed in run 7.
COMPETITORS = {
    "chat_cmd._load_mcp_tools": ("src/openjarvis/cli/chat_cmd.py", "_load_mcp_tools"),
    "agent_manager_routes._get_mcp_tools_locked": (
        "src/openjarvis/server/agent_manager_routes.py",
        "_get_mcp_tools_locked",
    ),
    "builder.SystemBuilder._discover_external_mcp": (
        "src/openjarvis/system/builder.py",
        "SystemBuilder._discover_external_mcp",
    ),
    "sdk.Jarvis.ask_full": ("src/openjarvis/sdk.py", "Jarvis.ask_full"),
}
EVIDENCE_RANGES = {
    "src/openjarvis/cli/ask.py": [(396, 425)],
    "src/openjarvis/mcp/loader.py": [(34, 164)],
    "src/openjarvis/core/config.py": [(997, 1095)],
    "src/openjarvis/tools/mcp_adapter.py": [(70, 73)],
}
ALTERNATIVE_PATH_FILES = {
    "src/openjarvis/cli/chat_cmd.py",
    "src/openjarvis/server/agent_manager_routes.py",
    "src/openjarvis/system/builder.py",
    "src/openjarvis/sdk.py",
}
TARGET_MODULES = {"openjarvis.cli.ask", "openjarvis.mcp.loader"}

BUDGETS = (4000, 8000, 12000, 24000)


def load_run(pilot: Path, sequence: int) -> dict:
    for line in pilot.open(encoding="utf-8"):
        record = json.loads(line)
        if record.get("phase") == "measured" and record.get("sequence") == sequence:
            return record
    raise SystemExit(f"run {sequence} not found")


def overlap(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(0, min(a[1], b[1]) - max(a[0], b[0]) + 1)


def full_semantic_ranking(engine: SemanticRetrievalEngine, query: str) -> dict:
    """Score every chunk; rank documents by their best chunk (production order)."""
    snapshot = engine._get_snapshot()
    index = snapshot.index
    vector = np.asarray(
        normalize_vector(engine.client.embed_query(query)), dtype=np.float32
    )
    scores = np.clip(index._matrix @ vector, -1.0, 1.0)
    order = sorted(
        range(index.size),
        key=lambda i: (
            -float(scores[i]),
            index.chunks[i].file,
            index.chunks[i].qualified_name,
            index.chunks[i].chunk_index,
            index.chunks[i].chunk_id,
        ),
    )
    ranking: list[dict] = []
    seen: dict[str, int] = {}
    chunk_scores: dict[str, list] = {}

    for i in order:
        chunk = index.chunks[i]
        chunk_scores.setdefault(chunk.document_id, []).append(
            {
                "chunk_index": chunk.chunk_index,
                "total_chunks": chunk.total_chunks,
                "score": float(scores[i]),
                "offsets": [chunk.start_offset, chunk.end_offset],
            }
        )
        if chunk.document_id in seen:
            continue
        seen[chunk.document_id] = len(ranking) + 1
        document = snapshot.documents[chunk.document_id]
        ranking.append(
            {
                "rank": len(ranking) + 1,
                "file": document.file,
                "qualified_name": document.qualified_name,
                "kind": document.kind,
                "lines": [document.start_line, document.end_line],
                "score": float(scores[i]),
                "best_chunk": chunk.chunk_index,
                "total_chunks": chunk.total_chunks,
                "document_id": chunk.document_id,
            }
        )
    return {"ranking": ranking, "chunk_scores": chunk_scores, "vector": vector}


def find(ranking: list[dict], file: str, qualified: str) -> dict | None:
    for item in ranking:
        if item["file"] == file and item["qualified_name"] == qualified:
            return item
    return None


def document_profile(
    engine: SemanticRetrievalEngine, file: str, qualified: str
) -> dict:
    snapshot = engine._get_snapshot()
    for document in snapshot.documents.values():
        if document.file == file and document.qualified_name == qualified:
            root = engine.workspace
            lines = (root / file).read_text(encoding="utf-8").splitlines()
            actual = "\n".join(lines[document.start_line - 1 : document.end_line])
            return {
                "file": file,
                "qualified_name": qualified,
                "signature": document.signature,
                "lines": [document.start_line, document.end_line],
                "line_count": document.end_line - document.start_line + 1,
                "actual_source_chars": len(actual),
                "indexed_source_chars": len(document.source),
                "source_truncated_at_index": len(document.source) < len(actual),
                "document_text_chars": len(document.text),
                "docstring_chars": len(document.docstring),
                "document_id": document.document_id,
                "indexed_source_contains_load_mcp_call": (
                    "load_mcp_tools_from_config(" in document.source
                ),
            }
    return {"file": file, "qualified_name": qualified, "missing": True}


def symbol_ranks(ranking: list[dict], symbols: dict) -> dict:
    out = {}
    for label, (file, qualified) in symbols.items():
        hit = find(ranking, file, qualified)
        out[label] = (
            {"rank": hit["rank"], "score": round(hit["score"], 6)} if hit else None
        )
    return out


_BM25_CACHE: dict[int, BM25Index] = {}


def bm25_ranking(engine: SemanticRetrievalEngine, query: str) -> list[dict]:
    """Full-corpus BM25 ranking using the production index's own statistics.

    BM25Index.search caps results at 500; this applies the same formula and
    tie-breaking to every document so that ranks beyond 500 are exact.
    """
    key = id(engine._get_snapshot())
    if key not in _BM25_CACHE:
        documents = sorted(
            engine._get_snapshot().documents.values(),
            key=lambda d: (d.file, d.start_line, d.document_id),
        )
        _BM25_CACHE[key] = BM25Index(documents)
    index = _BM25_CACHE[key]

    from collections import defaultdict

    from developer_toolkit.retrieval.tokenizer import tokenize

    scores: dict[int, float] = defaultdict(float)
    average = max(index.average_length, 1)

    for term in sorted(set(tokenize(query))):
        for doc_index, frequency in index.postings.get(term, []):
            length = index.lengths[doc_index]
            denominator = frequency + index.k1 * (
                1 - index.b + index.b * length / average
            )
            scores[doc_index] += (
                index.idf[term] * frequency * (index.k1 + 1) / denominator
            )

    ranked = sorted(
        scores,
        key=lambda i: (
            -scores[i],
            index.documents[i].file,
            index.documents[i].start_line,
            index.documents[i].document_id,
        ),
    )
    check = index.search(query, limit=min(500, max(1, len(ranked))))
    assert [h.document.document_id for h in check] == [
        index.documents[i].document_id for i in ranked[: len(check)]
    ], "BM25 replication differs from production search"

    return [
        {
            "rank": rank,
            "file": index.documents[i].file,
            "qualified_name": index.documents[i].qualified_name,
            "score": scores[i],
        }
        for rank, i in enumerate(ranked, 1)
    ]


def lexical_ranking(config: ToolkitConfig, query: str) -> list[dict]:
    result = lexical_candidates(config, analyze_task(query), limit=500)
    return [
        {
            "rank": rank,
            "file": c["file"],
            "qualified_name": c["qualified_name"],
            "score": c["score"],
            "reasons": c["reasons"],
        }
        for rank, c in enumerate(result["candidates"], 1)
    ]


def context_coverage(result: dict) -> dict:
    """Measure what a packed context contains relative to the evidence."""
    chunks = result["context"]["chunks"]
    total = sum(c["character_count"] for c in chunks) or 0
    relevant = alternative = scope = 0
    per_chunk = []

    for chunk in chunks:
        span = (chunk["start_line"], chunk["end_line"])
        covered = sum(overlap(span, r) for r in EVIDENCE_RANGES.get(chunk["file"], []))
        lines = chunk["returned_lines"] or 1
        relevant_chars = int(chunk["character_count"] * min(covered, lines) / lines)
        relevant += relevant_chars
        if chunk["file"] in ALTERNATIVE_PATH_FILES:
            alternative += chunk["character_count"]
        per_chunk.append(
            {
                "file": chunk["file"],
                "symbol": chunk["symbol"],
                "lines": [chunk["start_line"], chunk["end_line"]],
                "chars": chunk["character_count"],
                "score": chunk["score"],
                "truncated": chunk["truncated"],
                "evidence_lines_covered": covered,
                "alternative_execution_path": chunk["file"] in ALTERNATIVE_PATH_FILES,
            }
        )

    scope_keys = {(c["file"], c["line"]) for c in result.get("_scope_candidates", [])}
    for chunk in per_chunk:
        if (chunk["file"], chunk["lines"][0]) in scope_keys:
            chunk["from_scope_expansion"] = True
            scope += chunk["chars"]

    targets_in_context = {
        label: any(
            c["file"] == file
            and (c["symbol"] == qualified or c["symbol"].startswith(qualified + "."))
            for c in chunks
        )
        for label, (file, qualified) in TARGETS.items()
    }
    evidence_files = sorted(
        {c["file"] for c in per_chunk if c["evidence_lines_covered"]}
    )

    return {
        "used_chars": result["context"]["used_chars"],
        "chunks": len(chunks),
        "files": len({c["file"] for c in chunks}),
        "truncated_chunks": sum(c["truncated"] for c in chunks),
        "limited": result["context"]["limited"],
        "relevant_evidence_chars": relevant,
        "relevant_share": round(relevant / total, 4) if total else None,
        "irrelevant_share": round(1 - relevant / total, 4) if total else None,
        "alternative_path_chars": alternative,
        "alternative_path_share": round(alternative / total, 4) if total else None,
        "scope_expansion_chars": scope,
        "targets_in_context": targets_in_context,
        "evidence_files_covered": evidence_files,
        "chunk_details": per_chunk,
    }


def staged_context(
    engine: SemanticRetrievalEngine,
    config: ToolkitConfig,
    graph: dict,
    task: str,
    *,
    max_chars: int,
    candidate_limit: int,
    max_chunks: int,
) -> dict:
    """Mirror build_context, keeping every intermediate stage."""
    selection = engine.select_candidates(task, limit=candidate_limit)
    primary = selection["candidates"]
    scopes = expand_scopes(config, primary, max_seeds=3, max_parents=2)
    dependencies = expand_dependencies(
        graph, primary, max_depth=1, max_seeds=3, limit=15
    )
    package = pack_context(
        config,
        primary + scopes["candidates"],
        max_chars=max_chars,
        max_chunks=max_chunks,
        max_lines_per_chunk=120,
        max_chars_per_file=min(8000, max_chars),
    )
    return {
        "primary": primary,
        "scope_candidates": scopes["candidates"],
        "dependencies": dependencies,
        "package": package,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", type=Path, required=True)
    parser.add_argument(
        "--workspace", type=Path, default=Path.home() / "AI" / "OpenJarvis"
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if args.output.exists():
        raise SystemExit("refusing to overwrite existing output")

    run = load_run(args.pilot, 7)
    tool_result = json.loads(run["result"]["agent"]["tool_results"][0]["content"])
    event = next(
        e for e in run["result"]["tool_events"] if e.get("tool") == "get_task_context"
    )
    task = tool_result["task"]
    arguments = event["arguments"]
    assert arguments["task_chars"] == len(task)
    max_chars = arguments["max_chars"]
    candidate_limit = arguments["candidate_limit"]
    max_chunks = arguments["max_chunks"]

    config = ToolkitConfig(workspace=args.workspace.resolve())
    engine = SemanticRetrievalEngine(config)
    started = time.perf_counter()
    statistics = engine.refresh()
    index_seconds = time.perf_counter() - started
    graph = build_dependency_graph(config, source_root="src")

    output: dict = {
        "reproduction": {
            "method": "exact",
            "source": f"{args.pilot} run 7; task text from the get_task_context "
            "output, arguments from the toolkit event log",
            "task": task,
            "arguments": arguments,
            "model_digest": engine.status()["model_digest"],
            "index_statistics": dataclasses.asdict(statistics),
            "index_build_seconds": round(index_seconds, 3),
        }
    }

    # Stage 1: task analysis
    analysis = analyze_task(task)
    output["task_analysis"] = dataclasses.asdict(analysis)

    # Stages 2-3: query embedding and full vector ranking
    semantic = full_semantic_ranking(engine, task)
    ranking = semantic["ranking"]
    output["semantic"] = {
        "corpus_documents": len(ranking),
        "corpus_chunks": engine._get_snapshot().index.size,
        "query_prefix": "search_query: ",
        "top50": ranking[:50],
        "path_symbol_ranks": symbol_ranks(ranking, PATH_SYMBOLS),
        "competitor_ranks": symbol_ranks(ranking, COMPETITORS),
    }

    # Target and competitor document profiles and chunk-level scores
    profiles = {}
    for label, (file, qualified) in {**PATH_SYMBOLS, **COMPETITORS}.items():
        profile = document_profile(engine, file, qualified)
        if "document_id" in profile:
            profile["chunk_scores"] = semantic["chunk_scores"][profile["document_id"]]
        profiles[label] = profile
    output["document_profiles"] = profiles

    # Embedding separability: cosine between target and competitor chunks
    snapshot = engine._get_snapshot()
    matrix = snapshot.index._matrix
    by_doc: dict[str, list[int]] = {}
    for i, chunk in enumerate(snapshot.index.chunks):
        by_doc.setdefault(chunk.document_id, []).append(i)

    def best_vector(label: str) -> np.ndarray | None:
        profile = profiles[label]
        if "document_id" not in profile:
            return None
        rows = by_doc[profile["document_id"]]
        return matrix[rows]

    pairs = {}
    for target in TARGETS:
        target_rows = best_vector(target)
        for competitor in COMPETITORS:
            rows = best_vector(competitor)
            if target_rows is None or rows is None:
                continue
            pairs[f"{target}~{competitor}"] = round(
                float(np.max(target_rows @ rows.T)), 6
            )
    output["embedding_pairwise_max_cosine"] = pairs

    # Stage 4-8: production pipeline with the recorded arguments
    stages = staged_context(
        engine,
        config,
        graph,
        task,
        max_chars=max_chars,
        candidate_limit=candidate_limit,
        max_chunks=max_chunks,
    )
    primary = stages["primary"]
    output["candidate_ranking"] = {
        "returned": len(primary),
        "score_formula": "1000 - semantic rank (semantic score itself unused)",
        "targets_in_candidates": {
            label: any(c["file"] == f and c["qualified_name"] == q for c in primary)
            for label, (f, q) in TARGETS.items()
        },
    }
    output["scope_expansion"] = [
        {
            "file": c["file"],
            "qualified_name": c["qualified_name"],
            "lines": [c["line"], c["end_line"]],
            "score": c["score"],
            "reasons": c["reasons"],
        }
        for c in stages["scope_candidates"]
    ]
    dependencies = stages["dependencies"]
    related = [m["module"] for m in dependencies["related_modules"]]
    output["dependency_expansion"] = {
        "seed_modules": dependencies["seed_modules"],
        "related_modules": dependencies["related_modules"],
        "target_modules_related": {m: m in related for m in TARGET_MODULES},
        "target_modules_are_seeds": {
            m: any(s["module"] == m for s in dependencies["seed_modules"])
            for m in TARGET_MODULES
        },
        "graph_edge_ask_to_loader": "openjarvis.mcp.loader"
        in graph["adjacency"].get("openjarvis.cli.ask", []),
        "source_included_in_packing": False,
        "formatter_shows": "first 5 related modules, file and module name only",
    }

    # Exact reproduction check against the compact output seen by the agent
    reproduced = build_context(
        config,
        task,
        max_chars=max_chars,
        candidate_limit=candidate_limit,
        max_chunks=max_chunks,
        include_dependencies=arguments["include_dependencies"],
        semantic_engine=engine,
    )
    compact = json.loads(format_compact_context(reproduced))
    original_chunks = [
        (c["file"], c["symbol"], c["lines"]) for c in tool_result["chunks"]
    ]
    new_chunks = [(c["file"], c["symbol"], c["lines"]) for c in compact["chunks"]]
    output["exact_reproduction"] = {
        "chunks_identical": original_chunks == new_chunks,
        "original_chunks": original_chunks,
        "reproduced_chunks": new_chunks,
        "original_related_modules": tool_result["related_modules"],
        "reproduced_related_modules": compact["related_modules"],
    }

    # Packing explanation: why candidates were included or excluded
    packed = stages["package"]["chunks"]
    candidates_sorted = sorted(
        primary + stages["scope_candidates"],
        key=lambda item: (-item["score"], item["file"], item["line"]),
    )
    decisions = []
    for position, c in enumerate(candidates_sorted, 1):
        included = [
            [chunk["start_line"], chunk["end_line"], chunk["character_count"]]
            for chunk in packed
            if chunk["file"] == c["file"] and chunk["symbol"] == c["qualified_name"]
        ]
        decisions.append(
            {
                "pack_order": position,
                "file": c["file"],
                "qualified_name": c["qualified_name"],
                "lines": [c["line"], c.get("end_line")],
                "score": c["score"],
                "semantic_rank": c.get("rank"),
                "semantic_score": c.get("semantic_score"),
                "origin": c["reasons"][0],
                "included": bool(included),
                "packed_ranges": included,
            }
        )
    output["packing"] = {
        "package": {k: v for k, v in stages["package"].items() if k != "chunks"},
        "decisions": decisions,
    }
    reproduced["_scope_candidates"] = stages["scope_candidates"]
    output["context_coverage_recorded_budget"] = context_coverage(reproduced)

    # Budget sweep
    sweep = {}
    for budget in BUDGETS:
        result = build_context(
            config,
            task,
            max_chars=budget,
            candidate_limit=candidate_limit,
            max_chunks=max_chunks,
            include_dependencies=True,
            semantic_engine=engine,
        )
        result["_scope_candidates"] = expand_scopes(
            config,
            engine.select_candidates(task, limit=candidate_limit)["candidates"],
            max_seeds=3,
            max_parents=2,
        )["candidates"]
        coverage = context_coverage(result)
        sweep[str(budget)] = coverage
    output["budget_sweep"] = sweep

    # Alternative rankers for the same query (no tuning)
    bm25 = bm25_ranking(engine, task)
    lexical = lexical_ranking(config, task)
    fused = reciprocal_rank_fusion(
        {
            "semantic": [(r["file"], r["qualified_name"]) for r in ranking[:500]],
            "bm25": [(r["file"], r["qualified_name"]) for r in bm25[:500]],
        },
        limit=500,
    )
    fused_ranking = [
        {
            "rank": i,
            "file": h.file,
            "qualified_name": h.qualified_name,
            "score": h.score,
        }
        for i, h in enumerate(fused, 1)
    ]
    output["ranker_comparison"] = {
        "semantic": symbol_ranks(ranking, PATH_SYMBOLS | COMPETITORS),
        "bm25": symbol_ranks(bm25, PATH_SYMBOLS | COMPETITORS),
        "lexical_symbol_ranker": symbol_ranks(lexical, PATH_SYMBOLS | COMPETITORS),
        "rrf_semantic_bm25_k60_equal": symbol_ranks(
            fused_ranking, PATH_SYMBOLS | COMPETITORS
        ),
        "bm25_top10": bm25[:10],
        "lexical_top10": lexical[:10],
        "notes": "RRF uses the existing fusion function with default k=60 and "
        "equal weights over the top 500 of each list; diagnostic only.",
    }

    # Diagnostic queries. Mechanical decomposition uses only the task text;
    # the identifier query is ORACLE-INFORMED (written knowing the answer).
    parts = [
        (
            "trace how external MCP server tools reach an agent when jarvis ask "
            "is run with explicit tools list"
        ),
        "MCP configuration location/parsing",
        "filters applied to discovered tools in order",
        "handling of name conflicts between MCP and built-in tools",
    ]
    diagnostic = {}
    part_rankings = {}
    for label, query in {
        **{f"decomposed_{i + 1}": q for i, q in enumerate(parts)},
        "command_only": "jarvis ask",
        "oracle_identifiers": "jarvis ask _run_agent load_mcp_tools_from_config",
    }.items():
        result = full_semantic_ranking(engine, query)["ranking"]
        part_rankings[label] = result
        diagnostic[label] = {
            "query": query,
            "oracle_informed": label == "oracle_identifiers",
            "semantic": symbol_ranks(result, PATH_SYMBOLS),
            "bm25": symbol_ranks(bm25_ranking(engine, query), PATH_SYMBOLS),
        }
    multi = reciprocal_rank_fusion(
        {
            label: [
                (r["file"], r["qualified_name"]) for r in part_rankings[label][:500]
            ]
            for label in part_rankings
            if label.startswith("decomposed_")
        },
        limit=500,
    )
    diagnostic["decomposed_multi_query_rrf"] = {
        "query": "RRF over decomposed_1..4 (semantic)",
        "oracle_informed": False,
        "semantic": symbol_ranks(
            [
                {
                    "rank": i,
                    "file": h.file,
                    "qualified_name": h.qualified_name,
                    "score": h.score,
                }
                for i, h in enumerate(multi, 1)
            ],
            PATH_SYMBOLS,
        ),
    }
    output["diagnostic_queries"] = diagnostic

    args.output.write_text(json.dumps(output, indent=2, default=str), encoding="utf-8")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
