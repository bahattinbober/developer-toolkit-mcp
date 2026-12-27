"""Retrieval and context-packing evaluation on source-grounded tasks.

Compares candidate rankers (lexical, BM25, semantic, experimental RRF) under
one shared post-selection pipeline: the same scope expansion, dependency
expansion, packer and compact formatter that build_context uses. Measures
candidate recall, evidence coverage of the packed context and output size at
several character budgets. Retrieval only: no agent, no generation.

Usage (development split only by default):
    PYTHONPATH=src:benchmarks uv run python benchmarks/run_grounded_evaluation.py \
        --workspace ~/AI/OpenJarvis \
        --tasks benchmarks/grounded_tasks_development.json \
        --output benchmarks/results/grounded-dev-<label>-<stamp>.json

Validation tasks require --allow-validation. Do not use validation results to
tune retrieval or packing.

Stage 30.3.10-12 experimental options (defaults reproduce the baseline):
--representation window (window-based semantic index), --match-windows
(pack the matched window), --packing diverse [--diversity F FAM RES]
(redundancy-aware packing) and --availability (evidence availability report;
measured for size and metadata correctness, never shown to an agent here).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import resource
import subprocess
import sys
import time
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from statistics import mean

from grounded_tasks import (
    _SourceCache,
    git_revision,
    load_task_file,
    verify_task_file,
)

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.availability import build_availability_report
from developer_toolkit.context.budget import DiversityConfig, pack_context
from developer_toolkit.context.call_expansion import (
    CallExpansionConfig,
    SymbolTable,
    expand_callees,
)
from developer_toolkit.context.candidate_selector import (
    select_candidates as lexical_select,
)
from developer_toolkit.context.dependency_expansion import expand_dependencies
from developer_toolkit.context.engine import build_context
from developer_toolkit.context.focus import FocusConfig, query_terms
from developer_toolkit.context.formatter import format_compact_context
from developer_toolkit.context.ranking import is_test_file
from developer_toolkit.context.scope_expansion import expand_scopes
from developer_toolkit.context.task_analyzer import analyze_task
from developer_toolkit.retrieval.bm25 import BM25Index
from developer_toolkit.retrieval.document_preparation import PreparationConfig
from developer_toolkit.retrieval.fusion import reciprocal_rank_fusion
from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine
from developer_toolkit.retrieval.windows import WindowConfig
from developer_toolkit.tools.dependency_graph import build_dependency_graph

METHODS = ("lexical", "bm25", "semantic", "rrf_semantic_bm25")
DEFAULT_BUDGETS = (4000, 8000, 12000, 24000)
CANDIDATE_LIMIT = 50
DIAGNOSTIC_DEPTH = 500
MAX_CHUNKS = 20  # get_task_context default
SHORT_CHUNK_CHARS = 40  # reporting threshold only; nothing is filtered by it
RRF_K = 60
MAX_OMITTED = 10  # availability report bound


# ---------------------------------------------------------------------------
# Rankers. Each returns an ordered list of documents (file, qualified_name).
# ---------------------------------------------------------------------------


class Rankers:
    """Rankings are lists of semantic document ids (unique even when two
    symbols share a file and qualified name, e.g. property getter/setter)."""

    def __init__(self, config: ToolkitConfig, engine: SemanticRetrievalEngine) -> None:
        self.config = config
        self.engine = engine
        snapshot = engine._get_snapshot()
        self.documents = dict(snapshot.documents)
        self.by_position = {
            (document.file, document.start_line): document.document_id
            for document in self.documents.values()
        }
        self.by_name: dict[tuple[str, str], list[str]] = defaultdict(list)
        for document in self.documents.values():
            self.by_name[(document.file, document.qualified_name)].append(
                document.document_id
            )
        started = time.perf_counter()
        self.bm25 = BM25Index(
            sorted(
                self.documents.values(),
                key=lambda d: (d.file, d.start_line, d.document_id),
            )
        )
        self.bm25_build_seconds = time.perf_counter() - started
        self.lexical_out_of_scope = 0
        self.lexical_unmapped = 0
        # Best-match metadata of the most recent semantic ranking.
        self.matches: dict[str, dict] = {}

    def lexical(self, query: str) -> list[str]:
        result = lexical_select(
            self.config, analyze_task(query), limit=DIAGNOSTIC_DEPTH
        )
        ranking: list[str] = []
        for candidate in result["candidates"]:
            if is_test_file(candidate["file"]):
                self.lexical_out_of_scope += 1
                continue
            document_id = self.by_position.get((candidate["file"], candidate["line"]))
            if document_id is None:
                self.lexical_unmapped += 1
                continue
            if document_id not in ranking:
                ranking.append(document_id)
        return ranking

    def bm25_rank(self, query: str) -> list[str]:
        return [
            hit.document.document_id
            for hit in self.bm25.search(query, limit=DIAGNOSTIC_DEPTH)
        ]

    def semantic(self, query: str) -> list[str]:
        hits = self.engine.search(query, limit=DIAGNOSTIC_DEPTH)
        self.matches = {
            hit.document.document_id: {
                "semantic_score": hit.score,
                "match_start_line": hit.match_start_line,
                "match_end_line": hit.match_end_line,
                "match_window": [hit.match_index + 1, hit.match_count],
                "match_partial_line": hit.match_partial_line,
            }
            for hit in hits
        }
        return [hit.document.document_id for hit in hits]

    def rrf(self, query: str) -> list[str]:
        def keys(ranking: list[str]) -> list[tuple[str, str]]:
            return [(self.documents[i].file, i) for i in ranking]

        fused = reciprocal_rank_fusion(
            {
                "semantic": keys(self.semantic(query)),
                "bm25": keys(self.bm25_rank(query)),
            },
            k=RRF_K,
            limit=DIAGNOSTIC_DEPTH,
        )
        # The fusion key's second element carries the document id.
        return [hit.qualified_name for hit in fused]

    def rank(self, method: str, query: str) -> list[str]:
        if method == "lexical":
            return self.lexical(query)
        if method == "bm25":
            return self.bm25_rank(query)
        if method == "semantic":
            return self.semantic(query)
        if method == "rrf_semantic_bm25":
            return self.rrf(query)
        raise ValueError(method)

    def candidates(self, ranking: list[str], method: str) -> list[dict]:
        """Production candidate shape with score = 1000 - rank for every method.

        Semantic candidates also carry the similarity and, in window mode, the
        matched window, exactly as SemanticRetrievalEngine.select_candidates.
        """
        out = []
        windowed = self.engine.representation == "window"
        for rank, document_id in enumerate(ranking[:CANDIDATE_LIMIT], 1):
            document = self.documents[document_id]
            extra = {}
            if method == "semantic":
                match = self.matches[document_id]
                extra["semantic_score"] = match["semantic_score"]
                if windowed:
                    extra.update(
                        {k: v for k, v in match.items() if k != "semantic_score"}
                    )
            out.append(
                {
                    "file": document.file,
                    "name": document.name,
                    "qualified_name": document.qualified_name,
                    "kind": document.kind,
                    "line": document.start_line,
                    "end_line": document.end_line,
                    "parent": document.qualified_name.rpartition(".")[0] or None,
                    "is_async": document.signature.startswith("async def "),
                    "score": 1000 - rank,
                    "rank": rank,
                    "reasons": ["ranked"],
                    **extra,
                }
            )
        return out


# ---------------------------------------------------------------------------
# Shared post-selection pipeline (mirrors context.engine.build_context).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PackingOptions:
    match_windows: bool = False
    strategy: str = "rank"
    diversity: DiversityConfig | None = None
    availability: bool = False
    focus: FocusConfig | None = None
    callees: CallExpansionConfig | None = None


def build_package(
    config: ToolkitConfig,
    task: str,
    primary: list[dict],
    graph: dict | None,
    budget: int,
    max_chunks: int,
    selection_meta: dict,
    options: PackingOptions = PackingOptions(),
    index_info: dict | None = None,
    symbol_table: SymbolTable | None = None,
    callee_priority: dict | None = None,
) -> tuple[dict, str, dict]:
    timings = {}
    started = time.perf_counter()
    scopes = expand_scopes(config, primary, max_seeds=3, max_parents=2)
    timings["scope_seconds"] = time.perf_counter() - started

    started = time.perf_counter()
    if graph is None:
        # Mirrors build_context when the "src" source root does not exist.
        dependencies = {
            "enabled": True,
            "status": "source_root_missing",
            "seed_modules": [],
            "related_modules": [],
        }
    else:
        expanded = expand_dependencies(
            graph, primary, max_depth=1, max_seeds=3, limit=15
        )
        dependencies = {"enabled": True, "status": "completed", **expanded}
    timings["dependency_seconds"] = time.perf_counter() - started

    callee_candidates: list[dict] = []
    if options.callees is not None:
        if symbol_table is None:
            raise ValueError("callee expansion needs a symbol table")
        started = time.perf_counter()
        expanded_calls = expand_callees(
            config, primary, symbol_table, options.callees, priority=callee_priority
        )
        callee_candidates = expanded_calls["candidates"]
        timings["callee_seconds"] = time.perf_counter() - started
        timings["callee_edges"] = [c["call_edge"] for c in callee_candidates]

    started = time.perf_counter()
    package = pack_context(
        config,
        primary + scopes["candidates"] + callee_candidates,
        max_chars=budget,
        max_chunks=max_chunks,
        max_lines_per_chunk=120,
        max_chars_per_file=min(8000, budget),
        match_windows=options.match_windows,
        strategy=options.strategy,
        diversity=options.diversity,
        focus=options.focus,
        focus_terms=query_terms(task) if options.focus else frozenset(),
    )
    timings["packing_seconds"] = time.perf_counter() - started

    result = {
        "task": task,
        "selection": selection_meta,
        "scope_expansion": {
            "total_expanded": scopes["total_expanded"],
            "extraction_errors": scopes["extraction_errors"],
        },
        "dependencies": dependencies,
        "context": package,
    }
    started = time.perf_counter()
    compact = format_compact_context(result)
    timings["format_seconds"] = time.perf_counter() - started
    if options.availability:
        started = time.perf_counter()
        result["availability"] = build_availability_report(
            package,
            primary,
            method=selection_meta.get("method", ""),
            max_chunks=max_chunks,
            index_info=index_info,
            max_omitted=MAX_OMITTED,
        )
        timings["report_seconds"] = time.perf_counter() - started
        timings["report_compact"] = format_compact_context(result)
    return result, compact, timings


def check_availability(report: dict, package: dict, primary: list[dict]) -> list[str]:
    """Verify the availability report against the package it describes."""
    problems = []
    chunks = package["chunks"]
    by_rank = {c["rank"]: c for c in primary}
    if len(report["selected"]) != len(chunks):
        problems.append("selected count != chunks")
    for entry, chunk in zip(report["selected"], chunks, strict=False):
        if entry["lines"] != [chunk["start_line"], chunk["end_line"]]:
            problems.append("selected lines differ from chunk")
        if entry["rank"] != chunk.get("candidate_rank"):
            problems.append("selected rank differs from chunk")
        source = by_rank.get(entry["rank"])
        expected = (
            round(source["semantic_score"], 4)
            if source and source.get("semantic_score") is not None
            else None
        )
        if entry["similarity"] != expected:
            problems.append("selected similarity differs from candidate")
    packed = {c.get("candidate_rank") for c in chunks}
    ranks = [o["rank"] for o in report["omitted"]]
    if len(ranks) > MAX_OMITTED:
        problems.append("omitted list exceeds bound")
    if ranks != sorted(ranks):
        problems.append("omitted not in rank order")
    if packed & set(ranks):
        problems.append("packed candidate listed as omitted")
    if report["omitted_total"] < len(ranks):
        problems.append("omitted_total below listed count")
    for omitted in report["omitted"]:
        source = by_rank[omitted["rank"]]
        if omitted["file"] != source["file"] or omitted["lines"][0] != source["line"]:
            problems.append("omitted entry does not match candidate")
    limits = report["limits"]
    if (
        limits["limited"] != package["limited"]
        or limits["remaining_chars"] != package["remaining_chars"]
    ):
        problems.append("limits differ from package")
    return problems


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------


def _nonblank(lines: list[str], start: int, end: int) -> set[int]:
    return {n for n in range(start, end + 1) if lines[n - 1].strip()}


def ranking_metrics(task: dict, ranking: list[str], rankers: Rankers) -> dict:
    position: dict[str, int] = {}
    for rank, document_id in enumerate(ranking, 1):
        position.setdefault(document_id, rank)

    def best(file: str, qualified_name: str) -> int | None:
        ranks = [
            position[i]
            for i in rankers.by_name.get((file, qualified_name), [])
            if i in position
        ]
        return min(ranks, default=None)

    targets = [(s["file"], s["qualified_name"]) for s in task["required_symbols"]]
    ranks = [best(*target) for target in targets]
    top = [r for r in ranks if r is not None and r <= CANDIDATE_LIMIT]
    negatives = [
        best(n["file"], n["qualified_name"]) for n in task.get("hard_negatives", [])
    ]
    return {
        "target_ranks": {
            f"{f}::{q}": r for (f, q), r in zip(targets, ranks, strict=True)
        },
        "recall_at_10": sum(r is not None and r <= 10 for r in ranks) / len(ranks),
        "recall_at_50": sum(r is not None and r <= 50 for r in ranks) / len(ranks),
        "reciprocal_rank": 1 / min(top) if top else 0.0,
        "hard_negative_ranks": negatives,
        "hard_negatives_above_first_target": sum(
            1 for n in negatives if n is not None and (not top or n < min(top))
        ),
    }


def context_metrics(
    task: dict, package: dict, cache: _SourceCache, symbols: dict
) -> dict:
    chunks = package["chunks"]
    packed_lines: dict[tuple[str, int], int] = defaultdict(int)
    line_chars: dict[tuple[str, int], int] = {}
    empty = short = 0

    for chunk in chunks:
        content = chunk["content"]
        if not content.strip():
            empty += 1
        elif len(content.strip()) < SHORT_CHUNK_CHARS:
            short += 1
        for offset, text in enumerate(content.split("\n")):
            key = (chunk["file"], chunk["start_line"] + offset)
            packed_lines[key] += 1
            line_chars[key] = len(text) + 1

    total_chars = sum(line_chars[k] * c for k, c in packed_lines.items())
    duplicate_chars = sum(
        line_chars[k] * (c - 1) for k, c in packed_lines.items() if c > 1
    )

    evidence_lines: set[tuple[str, int]] = set()
    per_evidence = {}
    for evidence in task["evidence"]:
        lines = cache.lines(evidence["file"])
        wanted = {(evidence["file"], n) for n in _nonblank(lines, *evidence["lines"])}
        evidence_lines |= wanted
        per_evidence[evidence["id"]] = (
            round(len(wanted & packed_lines.keys()) / len(wanted), 4)
            if wanted
            else None
        )

    evidence_chars = sum(
        line_chars[k] * packed_lines[k] for k in evidence_lines & packed_lines.keys()
    )

    per_target = {}
    covered_targets = 0
    for symbol in task["required_symbols"]:
        file, first, last = symbols[(symbol["file"], symbol["qualified_name"])]
        lines = cache.lines(file)
        wanted = {(file, n) for n in _nonblank(lines, first, last)}
        hit = wanted & packed_lines.keys()
        per_target[f"{file}::{symbol['qualified_name']}"] = round(
            len(hit) / len(wanted), 4
        )
        covered_targets += bool(hit)

    negative_lines: set[tuple[str, int]] = set()
    for negative in task.get("hard_negatives", []):
        key = (negative["file"], negative["qualified_name"])
        if key in symbols:
            file, first, last = symbols[key]
            negative_lines |= {(file, n) for n in range(first, last + 1)}
    negative_chars = sum(
        line_chars[k] * packed_lines[k] for k in negative_lines & packed_lines.keys()
    )

    return {
        "used_chars": package["used_chars"],
        "chunks": package["total_chunks"],
        "unique_files": package["total_files"],
        "limited": package["limited"],
        "skipped_ranges": package["skipped_ranges"],
        "extraction_errors": package["extraction_errors"],
        "empty_chunks": empty,
        "short_chunks": short,
        "truncated_chunks": sum(c["truncated"] for c in chunks),
        "partial_symbol_chunks": sum(bool(c.get("partial_symbol")) for c in chunks),
        "target_symbol_coverage": covered_targets / len(task["required_symbols"]),
        "target_line_coverage": per_target,
        "evidence_line_coverage": (
            round(len(evidence_lines & packed_lines.keys()) / len(evidence_lines), 4)
            if evidence_lines
            else None
        ),
        "evidence_coverage_per_item": per_evidence,
        "annotated_evidence_char_ratio": round(evidence_chars / total_chars, 4)
        if total_chars
        else 0.0,
        "hard_negative_char_ratio": round(negative_chars / total_chars, 4)
        if total_chars
        else 0.0,
        "duplicate_char_ratio": round(duplicate_chars / total_chars, 4)
        if total_chars
        else 0.0,
        "budget_respected": package["used_chars"] <= package["max_chars"],
        "chunk_list": [
            [
                c["file"],
                c["symbol"],
                c["start_line"],
                c["end_line"],
                c["character_count"],
            ]
            for c in chunks
        ],
    }


SUMMARY_FIELDS = (
    "recall_at_10",
    "recall_at_50",
    "reciprocal_rank",
    "target_symbol_coverage",
    "evidence_line_coverage",
    "annotated_evidence_char_ratio",
    "hard_negative_char_ratio",
    "duplicate_char_ratio",
    "used_chars",
    "serialized_chars",
    "chunks",
    "unique_files",
    "empty_chunks",
    "short_chunks",
    "truncated_chunks",
    "retrieval_seconds",
    "packing_seconds",
    "report_chars",
)


def summarize(rows: list[dict]) -> dict:
    summary = {"cases": len(rows)}
    for field in SUMMARY_FIELDS:
        values = [row[field] for row in rows if row.get(field) is not None]
        summary[field] = round(mean(values), 4) if values else None
    summary["empty_chunks_total"] = sum(row["empty_chunks"] for row in rows)
    summary["short_chunks_total"] = sum(row["short_chunks"] for row in rows)
    summary["budget_violations"] = sum(not row["budget_respected"] for row in rows)
    return summary


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------


def toolkit_state() -> dict:
    root = Path(__file__).resolve().parents[1]

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", "--no-optional-locks", "-C", str(root), *args],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        ).stdout

    source = hashlib.sha256()
    for path in sorted((root / "src").rglob("*.py")):
        source.update(path.relative_to(root).as_posix().encode() + b"\0")
        source.update(hashlib.sha256(path.read_bytes()).digest())

    return {
        "head": git("rev-parse", "HEAD").strip(),
        "dirty_entries": len(git("status", "--porcelain").splitlines()),
        "src_sha256": source.hexdigest(),
    }


def _rss_kib() -> int | None:
    try:
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except OSError:
        return None
    return None


def window_diagnostics(task: dict, rankers: Rankers) -> dict:
    """Does each required symbol's best-matching input overlap its evidence?"""
    out = {}
    for symbol in task["required_symbols"]:
        key = f"{symbol['file']}::{symbol['qualified_name']}"
        ids = rankers.by_name.get((symbol["file"], symbol["qualified_name"]), [])
        match = next((rankers.matches[i] for i in ids if i in rankers.matches), None)
        if match is None:
            out[key] = None
            continue
        first, last = match["match_start_line"], match["match_end_line"]
        overlaps = any(
            e["file"] == symbol["file"]
            and not (last < e["lines"][0] or first > e["lines"][1])
            for e in task["evidence"]
        )
        out[key] = {
            "match_lines": [first, last],
            "match_window": match["match_window"],
            "overlaps_evidence": overlaps,
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--budgets", type=int, nargs="+", default=list(DEFAULT_BUDGETS))
    parser.add_argument("--methods", nargs="+", default=list(METHODS), choices=METHODS)
    parser.add_argument("--label", default="")
    parser.add_argument("--allow-validation", action="store_true")
    parser.add_argument("--allow-final-holdout", action="store_true")
    parser.add_argument(
        "--repository", help="evaluate one repository of a multi-repository file"
    )
    parser.add_argument(
        "--representation", choices=("symbol", "window"), default="symbol"
    )
    parser.add_argument("--window-lines", type=int, default=WindowConfig().lines)
    parser.add_argument("--window-overlap", type=int, default=WindowConfig().overlap)
    parser.add_argument("--match-windows", action="store_true")
    parser.add_argument("--packing", choices=("rank", "diverse"), default="rank")
    parser.add_argument(
        "--diversity", type=float, nargs=3, metavar=("FILE", "FAMILY", "RESIDUE")
    )
    parser.add_argument("--availability", action="store_true")
    parser.add_argument(
        "--focus",
        type=int,
        nargs=3,
        metavar=("FULL_LINES", "WINDOW_LINES", "MAX_WINDOWS"),
        help="experimental query-focused packing of large symbols",
    )
    parser.add_argument("--cache-path", type=Path)
    parser.add_argument("--focus-match-first", action="store_true")
    parser.add_argument(
        "--callees",
        type=int,
        nargs=4,
        metavar=("SEEDS", "PER_SEED", "DEPTH", "TOTAL"),
        help="experimental bounded callee expansion",
    )
    parser.add_argument("--certain-callees-only", action="store_true")
    parser.add_argument("--callee-priority", action="store_true")
    parser.add_argument("--latency-repeats", type=int, default=3)
    args = parser.parse_args()

    if args.output.exists():
        raise SystemExit(f"refusing to overwrite {args.output}")
    if args.match_windows and args.representation != "window":
        raise SystemExit("--match-windows requires --representation window")
    if args.diversity and args.packing != "diverse":
        raise SystemExit("--diversity requires --packing diverse")

    task_file = load_task_file(args.tasks)
    if task_file.data["split"] == "validation" and not args.allow_validation:
        raise SystemExit("validation split requires --allow-validation")
    if task_file.data["split"] == "final_holdout" and not args.allow_final_holdout:
        raise SystemExit("final held-out split requires --allow-final-holdout")

    if args.repository:
        # Multi-repository file (Stage 31 held-out): evaluate one repository's
        # tasks; the recorded sha256 is still that of the whole file.
        if args.repository not in task_file.data["repositories"]:
            raise SystemExit(f"unknown repository {args.repository}")
        filtered = {
            **task_file.data,
            "repositories": {
                args.repository: task_file.data["repositories"][args.repository]
            },
            "tasks": [t for t in task_file.tasks if t["repository"] == args.repository],
        }
        task_file = replace(task_file, data=filtered)
    (repository,) = task_file.data["repositories"]
    workspace = args.workspace.expanduser().resolve(strict=True)
    problems = verify_task_file(task_file, {repository: workspace})
    if problems:
        raise SystemExit("task verification failed:\n" + "\n".join(problems))

    window_config = (
        WindowConfig(lines=args.window_lines, overlap=args.window_overlap)
        if args.representation == "window"
        else None
    )
    options = PackingOptions(
        match_windows=args.match_windows,
        strategy=args.packing,
        diversity=DiversityConfig(*args.diversity) if args.diversity else None,
        availability=args.availability,
        focus=(
            FocusConfig(*args.focus, match_first=args.focus_match_first)
            if args.focus
            else None
        ),
        callees=(
            CallExpansionConfig(
                *args.callees, include_uncertain=not args.certain_callees_only
            )
            if args.callees
            else None
        ),
    )

    config = ToolkitConfig(workspace=workspace)
    rss_before = _rss_kib()
    engine = SemanticRetrievalEngine(
        config,
        cache_path=args.cache_path,
        representation=args.representation,
        window_config=window_config,
    )
    statistics = engine.refresh()
    status = engine.status()
    index_info = engine.snapshot_info()
    rss_after_index = _rss_kib()

    graph = None
    started = time.perf_counter()
    if (workspace / "src").is_dir():
        graph = build_dependency_graph(config, source_root="src")
    graph_seconds = time.perf_counter() - started

    rankers = Rankers(config, engine)
    symbol_table = SymbolTable.from_documents(rankers.documents.values())
    cache = _SourceCache(workspace)
    engine.client.embed_query("warm up")

    symbols = {}
    for task in task_file.tasks:
        for entry in [*task["required_symbols"], *task.get("hard_negatives", [])]:
            key = (entry["file"], entry["qualified_name"])
            ranges = cache.symbols(entry["file"]).get(entry["qualified_name"])
            if ranges:
                symbols[key] = (entry["file"], *ranges[0])

    preparation = PreparationConfig()
    report = {
        "schema": "grounded-evaluation/2",
        "label": args.label,
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "dataset": {
            "path": str(args.tasks),
            "split": task_file.data["split"],
            "sha256": task_file.sha256,
            "tasks": len(task_file.tasks),
            "repository_filter": args.repository,
        },
        "repositories": {
            repository: {"path": str(workspace), "head": git_revision(workspace)},
            "toolkit": toolkit_state(),
        },
        "configuration": {
            "methods": args.methods,
            "budgets": args.budgets,
            "candidate_limit": CANDIDATE_LIMIT,
            "diagnostic_depth": DIAGNOSTIC_DEPTH,
            "max_chunks": MAX_CHUNKS,
            "max_lines_per_chunk": 120,
            "max_chars_per_file": "min(8000, budget)",
            "scope_expansion": {"max_seeds": 3, "max_parents": 2},
            "dependency_expansion": {
                "max_depth": 1,
                "max_seeds": 3,
                "limit": 15,
                "source_root": "src",
                "status": "completed" if graph is not None else "source_root_missing",
            },
            "candidate_score": "1000 - rank for every method",
            "document_max_source_chars": 6000,
            "chunk_max_chars": preparation.max_chars,
            "chunk_overlap_chars": preparation.overlap_chars,
            "include_tests_in_index": engine.include_tests,
            "representation": args.representation,
            "window": asdict(window_config) if window_config else None,
            "packing": {
                "strategy": options.strategy,
                "match_windows": options.match_windows,
                "diversity": (
                    asdict(options.diversity or DiversityConfig())
                    if options.strategy == "diverse"
                    else None
                ),
                "focus": asdict(options.focus) if options.focus else None,
                "callees": asdict(options.callees) if options.callees else None,
                "callee_priority": "method ranking" if args.callee_priority else None,
            },
            "availability_report": (
                {"max_omitted": MAX_OMITTED} if options.availability else None
            ),
            "rrf": {
                "k": RRF_K,
                "weights": "equal",
                "inputs": ["semantic top 500", "bm25 top 500"],
            },
            "short_chunk_reporting_threshold_chars": SHORT_CHUNK_CHARS,
            "embedding_model": status["model"],
            "embedding_model_digest": status["model_digest"],
            "latency_repeats": args.latency_repeats,
        },
        "index": {
            **asdict(statistics),
            "bm25_build_seconds": round(rankers.bm25_build_seconds, 4),
            "dependency_graph_seconds": round(graph_seconds, 4),
            "rss_kib_before_index": rss_before,
            "rss_kib_after_index": rss_after_index,
        },
        "scope_notes": [
            "Semantic, BM25 and RRF rank the same non-test semantic documents.",
            (
                "Lexical ranks symbols from a separate file scan; test-file candidates "
                "and symbols without a semantic document are dropped so all methods "
                "share one scope."
            ),
        ],
        "parity_checks": [],
        "availability_problems": [],
        "results": [],
        "summaries": {},
        "category_summaries": {},
    }

    for task in task_file.tasks:
        query = task["query"]
        for method in args.methods:
            durations = []
            repeats = args.latency_repeats if method == "semantic" else 1
            for _ in range(max(1, repeats)):
                started = time.perf_counter()
                ranking = rankers.rank(method, query)
                durations.append(time.perf_counter() - started)
            retrieval_seconds = sorted(durations)[len(durations) // 2]
            primary = rankers.candidates(ranking, method)
            ranked = ranking_metrics(task, ranking, rankers)
            callee_priority = None
            if args.callee_priority:
                callee_priority = {}
                for position, document_id in enumerate(ranking, 1):
                    document = rankers.documents[document_id]
                    callee_priority.setdefault(
                        (document.file, document.qualified_name), position
                    )
            windows = (
                window_diagnostics(task, rankers)
                if method == "semantic" and args.representation == "window"
                else None
            )

            for budget in args.budgets:
                result, compact, timings = build_package(
                    config,
                    query,
                    primary,
                    graph,
                    budget,
                    MAX_CHUNKS,
                    {
                        "method": method,
                        "truncated": statistics.truncated,
                        "parse_errors": statistics.parse_errors,
                    },
                    options,
                    index_info if method == "semantic" else None,
                    symbol_table,
                    callee_priority,
                )
                metrics = context_metrics(task, result["context"], cache, symbols)
                row = {
                    "task_id": task["id"],
                    "category": task["category"],
                    "secondary_categories": task.get("secondary_categories", []),
                    "single_file_task": len({e["file"] for e in task["evidence"]}) == 1,
                    "method": method,
                    "budget": budget,
                    **ranked,
                    **metrics,
                    "serialized_chars": len(compact),
                    "retrieval_seconds": round(retrieval_seconds, 4),
                    "packing_seconds": round(
                        timings["scope_seconds"]
                        + timings["packing_seconds"]
                        + timings["format_seconds"],
                        4,
                    ),
                    "dependency_seconds": round(timings["dependency_seconds"], 4),
                }
                if windows is not None:
                    row["target_match_windows"] = windows
                if options.callees is not None:
                    row["packing_seconds"] = round(
                        row["packing_seconds"] + timings["callee_seconds"], 4
                    )
                    row["callee_edges"] = timings["callee_edges"]
                if options.availability:
                    availability = result["availability"]
                    row["report_chars"] = len(timings["report_compact"]) - len(compact)
                    row["report_seconds"] = round(timings["report_seconds"], 5)
                    row["omitted_total"] = availability["omitted_total"]
                    listed = {
                        (o["file"], o["lines"][0]) for o in availability["omitted"]
                    }
                    missing = [
                        key
                        for key, coverage in metrics["target_line_coverage"].items()
                        if coverage == 0
                    ]
                    row["unpacked_targets"] = len(missing)
                    row["unpacked_targets_listed_as_omitted"] = sum(
                        (
                            symbols[tuple(k.split("::", 1))][0],
                            symbols[tuple(k.split("::", 1))][1],
                        )
                        in listed
                        for k in missing
                    )
                    for problem in check_availability(
                        availability, result["context"], primary
                    ):
                        report["availability_problems"].append(
                            {
                                "task_id": task["id"],
                                "budget": budget,
                                "problem": problem,
                            }
                        )
                report["results"].append(row)

                if method == "semantic" and budget == 12000:
                    production = build_context(
                        config,
                        query,
                        max_chars=budget,
                        candidate_limit=CANDIDATE_LIMIT,
                        max_chunks=MAX_CHUNKS,
                        semantic_engine=engine,
                        match_windows=options.match_windows,
                        packing_strategy=options.strategy,
                        diversity=options.diversity,
                    )
                    same = [
                        (c["file"], c["start_line"], c["end_line"])
                        for c in production["context"]["chunks"]
                    ] == [
                        (c["file"], c["start_line"], c["end_line"])
                        for c in result["context"]["chunks"]
                    ]
                    report["parity_checks"].append(
                        {"task_id": task["id"], "chunks_identical": same}
                    )

            print(
                task["id"],
                method,
                "ranks",
                list(ranked["target_ranks"].values()),
                flush=True,
            )

    report["lexical_scope_filtered"] = {
        "test_file_candidates_dropped": rankers.lexical_out_of_scope,
        "unmapped_symbols_dropped": rankers.lexical_unmapped,
    }
    report["process"] = {
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "rss_kib_end": _rss_kib(),
    }

    for method in args.methods:
        for budget in args.budgets:
            rows = [
                r
                for r in report["results"]
                if r["method"] == method and r["budget"] == budget
            ]
            report["summaries"][f"{method}@{budget}"] = summarize(rows)
            by_category = defaultdict(list)
            for row in rows:
                by_category[row["category"]].append(row)
            report["category_summaries"][f"{method}@{budget}"] = {
                category: summarize(items)
                for category, items in sorted(by_category.items())
            }

    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(
        "\nmethod@budget  R@10  R@50  MRR  sym_cov  evid_cov  evid_ratio  empty  short  chars"
    )
    for key, s in report["summaries"].items():
        print(
            f"{key:24} {s['recall_at_10']:.2f} {s['recall_at_50']:.2f} {s['reciprocal_rank']:.2f}"
            f"  {s['target_symbol_coverage']:.2f}  {s['evidence_line_coverage']:.2f}"
            f"  {s['annotated_evidence_char_ratio']:.2f}  {s['empty_chunks_total']}"
            f"  {s['short_chunks_total']}  {s['used_chars']:.0f}"
        )
    print("parity:", all(p["chunks_identical"] for p in report["parity_checks"]))
    print("availability problems:", len(report["availability_problems"]))
    print("wrote", args.output)


if __name__ == "__main__":
    main()
