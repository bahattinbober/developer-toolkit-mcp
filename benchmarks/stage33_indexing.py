"""Stage 33.6 indexing scenarios on a scratch copy of a corpus.

Measures, with the production SemanticRetrievalEngine and its content-keyed
embedding cache: cold build, warm start (new engine, same cache), unchanged
refresh, single- and multi-file edits, deletion, rename, corrupted cache,
corrupted cached vector, and concurrent search during refresh. After each
change it checks retrieval correctness (new symbol found, deleted symbol
gone). Never touches the real corpus: the workspace must be a scratch copy.

    PYTHONPATH=src:benchmarks uv run python benchmarks/stage33_indexing.py \
        --source ~/AI/corpora/mcp-python-sdk-1.30.0 --scratch DIR --output OUT.json
"""

from __future__ import annotations

import argparse
import json
import resource
import shutil
import sqlite3
import subprocess
import threading
import time
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.embedding import EmbeddingError
from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine

MARKER = "zqx_stage33_marker_function"


def rss_mib() -> float:
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)


def stats_dict(statistics) -> dict:
    data = {}
    for name in dir(statistics):
        if not name.startswith("_"):
            value = getattr(statistics, name)
            if isinstance(value, int | float | str | bool):
                data[name] = value
    return data


def timed_refresh(engine: SemanticRetrievalEngine) -> dict:
    started = time.perf_counter()
    statistics = engine.refresh()
    cpu = resource.getrusage(resource.RUSAGE_SELF)
    return {
        "seconds": round(time.perf_counter() - started, 3),
        "cpu_user_total_s": round(cpu.ru_utime, 1),
        "peak_rss_mib": rss_mib(),
        **stats_dict(statistics),
    }


def found(engine: SemanticRetrievalEngine, name: str) -> bool:
    return any(hit.document.name == name for hit in engine.search(f"function {name}", limit=20))


def python_files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*.py") if ".git" not in p.parts and "tests" not in p.parts)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed-cache", type=Path, help="copy this cache instead of a cold start")
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("refusing to overwrite output")
    source = args.source.expanduser()
    workspace = args.scratch / "workspace"
    cache = args.scratch / "cache.sqlite3"
    if args.scratch.exists():
        shutil.rmtree(args.scratch)
    args.scratch.mkdir(parents=True)
    # git archive copies tracked files only, like the pinned corpora.
    archive = subprocess.run(["git", "-C", str(source), "archive", "HEAD"], capture_output=True, check=True).stdout
    workspace.mkdir()
    subprocess.run(["tar", "-x", "-C", str(workspace)], input=archive, check=True)
    if args.seed_cache:
        shutil.copy(args.seed_cache, cache)
    config = ToolkitConfig(workspace=workspace)
    report: dict = {"source": str(source), "seeded_cache": bool(args.seed_cache), "scenarios": {}}
    S = report["scenarios"]

    engine = SemanticRetrievalEngine(config, cache_path=cache)
    S["1_cold_or_seeded_build"] = timed_refresh(engine)
    S["1_cold_or_seeded_build"]["cache_bytes"] = cache.stat().st_size

    engine2 = SemanticRetrievalEngine(config, cache_path=cache)
    S["2_warm_start_new_engine"] = timed_refresh(engine2)
    S["3_unchanged_refresh"] = timed_refresh(engine2)

    files = python_files(workspace)
    target = files[len(files) // 2]
    original = target.read_text()
    target.write_text(original + f"\n\ndef {MARKER}():\n    '''Stage 33 indexing probe.'''\n    return 42\n")
    S["4_single_file_edit"] = timed_refresh(engine2)
    S["4_single_file_edit"]["new_symbol_found"] = found(engine2, MARKER)

    for index, other in enumerate(files[:5]):
        other.write_text(other.read_text() + f"\n\ndef probe_multi_{index}():\n    return {index}\n")
    S["5_five_file_edit"] = timed_refresh(engine2)

    target.write_text(original)
    S["6_revert_and_delete_symbol"] = timed_refresh(engine2)
    S["6_revert_and_delete_symbol"]["deleted_symbol_returned"] = found(engine2, MARKER)

    victim = files[-1]
    victim.unlink()
    S["7_file_deletion"] = timed_refresh(engine2)

    renamed = files[-2]
    renamed.rename(renamed.with_name("renamed_" + renamed.name))
    S["8_file_rename"] = timed_refresh(engine2)

    # Concurrent search while a refresh runs: searches must keep answering
    # from the previous snapshot (snapshot publish after success).
    errors: list[str] = []
    answers = 0
    stop = threading.Event()

    def searcher() -> None:
        nonlocal answers
        while not stop.is_set():
            try:
                engine2.search("session request timeout", limit=5)
                answers += 1
            except Exception as exc:  # noqa: BLE001 - recorded, not hidden
                errors.append(repr(exc))
                break

    thread = threading.Thread(target=searcher)
    thread.start()
    S["9_refresh_with_concurrent_search"] = timed_refresh(engine2)
    stop.set()
    thread.join()
    S["9_refresh_with_concurrent_search"].update(concurrent_searches=answers, concurrent_errors=errors)

    # Corrupted cached vector: overwrite one stored vector with garbage.
    with sqlite3.connect(cache) as connection:
        tables = [r[0] for r in connection.execute("select name from sqlite_master where type='table'")]
        report["cache_tables"] = tables
        table = next((t for t in tables if "embed" in t or "vector" in t), tables[0])
        columns = [r[1] for r in connection.execute(f"pragma table_info({table})")]
        blob = next((c for c in columns if "vector" in c or "embedding" in c), None)
        if blob:
            connection.execute(f"update {table} set {blob} = x'00' where rowid = (select min(rowid) from {table})")
    engine3 = SemanticRetrievalEngine(config, cache_path=cache)
    try:
        S["10_corrupt_vector"] = timed_refresh(engine3)
        S["10_corrupt_vector"]["outcome"] = "recovered"
    except (EmbeddingError, ValueError, RuntimeError) as exc:
        S["10_corrupt_vector"] = {"outcome": f"failed: {exc!r}"[:300]}

    # Corrupted cache file.
    cache.write_bytes(b"not a database" * 100)
    engine4 = SemanticRetrievalEngine(config, cache_path=cache)
    try:
        S["11_corrupt_cache_file"] = timed_refresh(engine4)
        S["11_corrupt_cache_file"]["outcome"] = "rebuilt"
    except (EmbeddingError, ValueError, RuntimeError) as exc:
        S["11_corrupt_cache_file"] = {"outcome": f"clear error: {type(exc).__name__}: {exc}"[:300]}

    report["recorded_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    args.output.write_text(json.dumps(report, indent=1) + "\n")
    for name, value in S.items():
        print(name, {k: value.get(k) for k in ("seconds", "cache_hits", "cache_misses", "api_batches", "outcome", "new_symbol_found", "deleted_symbol_returned", "concurrent_searches")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
