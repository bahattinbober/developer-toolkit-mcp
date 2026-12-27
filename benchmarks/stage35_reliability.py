"""Stage 35.4 operational reliability scenarios against the real engine.

Each scenario builds a temporary workspace and a private embedding cache,
runs the production code path (``SemanticService`` / tools) and records the
observed behaviour (result or exact error message). Ollama must be running
for the scenarios that need embeddings; unreachable-Ollama is simulated by
refusing socket connections to port 11434 inside this process only.

    PYTHONPATH=src uv run python benchmarks/stage35_reliability.py \
        --output benchmarks/results/stage35/reliability-<date>.json
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sqlite3
import tempfile
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.retrieval.embedding import EmbeddingConfig
from developer_toolkit.retrieval.semantic_engine import SemanticRetrievalEngine
from developer_toolkit.semantic_service import SemanticService
from developer_toolkit.tools.code_search import search_code
from developer_toolkit.tools.source_extraction import extract_source

FAST = EmbeddingConfig(max_retries=1, retry_backoff=0.1, timeout=30)

MODULE = '''
"""Payment retries."""


def charge_with_retry(gateway, amount):
    """Retry transient gateway failures up to four times."""
    for attempt in range(4):
        try:
            return gateway.charge(amount)
        except TimeoutError:
            continue
    raise RuntimeError("payment failed")


class Ledger:
    def record(self, entry):
        """Append an entry to the ledger."""
        self.entries.append(entry)
'''


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def service(root: Path, cache: Path, config: EmbeddingConfig = FAST) -> SemanticService:
    toolkit = ToolkitConfig(workspace=root)
    result = SemanticService(toolkit)
    result.engine = SemanticRetrievalEngine(
        toolkit, cache_path=cache, embedding_config=config
    )
    return result


@contextmanager
def ollama_unreachable():
    original = socket.create_connection

    def refuse(address, *args, **kwargs):
        if address[1] == 11434:
            raise ConnectionRefusedError(111, "Connection refused (simulated)")
        return original(address, *args, **kwargs)

    socket.create_connection = refuse
    try:
        yield
    finally:
        socket.create_connection = original


def run(name: str, scenario: Callable[[Path], dict]) -> dict:
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="s35rel-") as tmp:
        root = Path(tmp) / "repo"
        root.mkdir()
        try:
            observed = scenario(root)
            status = "ok"
        except Exception as exc:  # noqa: BLE001 - recorded, not hidden
            observed = {"unexpected_error": f"{type(exc).__name__}: {exc}"}
            status = "unexpected_error"
    return {
        "scenario": name,
        "status": status,
        "seconds": round(time.perf_counter() - started, 2),
        **observed,
    }


def error_of(call: Callable[[], object]) -> str | None:
    try:
        call()
    except Exception as exc:  # noqa: BLE001 - recorded, not hidden
        return f"{type(exc).__name__}: {exc}"
    return None


def missing_ollama(root: Path) -> dict:
    write(root, "pay.py", MODULE)
    svc = service(root, root.parent / "cache.sqlite3")
    with ollama_unreachable():
        output = json.loads(svc.context(task="How are payments retried?"))
        explicit = error_of(lambda: svc.context(task="x", method="semantic"))
        search = search_code(svc.config, query="charge_with_retry")
    return {
        "default_method_used": output["method"],
        "fallback": output.get("fallback"),
        "chunks": [c["symbol"] for c in output["chunks"]],
        "explicit_semantic_error": explicit,
        "search_code_works": "pay.py" in search,
    }


def missing_model(root: Path) -> dict:
    write(root, "pay.py", MODULE)
    config = EmbeddingConfig(model="no-such-embedding-model:latest", max_retries=1)
    svc = service(root, root.parent / "cache.sqlite3", config)
    output = json.loads(svc.context(task="How are payments retried?"))
    return {
        "default_method_used": output["method"],
        "fallback_reason": (output.get("fallback") or {}).get("reason"),
        "explicit_semantic_error": error_of(lambda: svc.search(query="retry")),
    }


def invalid_workspace(root: Path) -> dict:
    return {
        "missing_dir": error_of(
            lambda: (
                ToolkitConfig(workspace=root / "nope").workspace
                and SemanticRetrievalEngine(ToolkitConfig(workspace=root / "nope"))
            )
        ),
        "file_as_workspace": (
            write(root, "f.py", "x = 1\n")
            or error_of(
                lambda: SemanticRetrievalEngine(ToolkitConfig(workspace=root / "f.py"))
            )
        ),
        "env_unset": error_of(_from_env_unset),
    }


def _from_env_unset() -> None:
    saved = os.environ.pop("DEVTOOLKIT_WORKSPACE", None)
    try:
        ToolkitConfig.from_env()
    finally:
        if saved is not None:
            os.environ["DEVTOOLKIT_WORKSPACE"] = saved


def empty_repository(root: Path) -> dict:
    write(root, "README.md", "# nothing here\n")
    svc = service(root, root.parent / "cache.sqlite3")
    return {
        "context_error": error_of(lambda: svc.context(task="anything")),
        "lexical": json.loads(svc.context(task="anything", method="lexical"))["chunks"],
    }


def corrupt_cache(root: Path) -> dict:
    write(root, "pay.py", MODULE)
    cache = root.parent / "cache.sqlite3"
    cache.write_bytes(b"this is not sqlite" * 100)
    os.chmod(cache, 0o600)
    svc = service(root, cache)
    error = error_of(
        lambda: svc.context(task="How are payments retried?", method="semantic")
    )
    default = json.loads(svc.context(task="How are payments retried?"))
    return {
        "explicit_semantic_error": error,
        "default_method_used": default["method"],
        "cache_file_preserved": cache.read_bytes().startswith(b"this is not sqlite"),
    }


def changed_deleted_renamed(root: Path) -> dict:
    write(root, "pay.py", MODULE)
    write(root, "old_name.py", "def legacy_refund(order):\n    return order.total\n")
    svc = service(root, root.parent / "cache.sqlite3")
    first = svc.engine.refresh()
    (root / "old_name.py").rename(root / "refunds.py")
    write(
        root, "pay.py", MODULE + "\n\ndef settle_batch(items):\n    return len(items)\n"
    )
    stale = svc.engine.status()
    second = svc.engine.refresh()
    hits = json.loads(svc.search(query="legacy refund of an order"))
    files = sorted({hit["file"] for hit in hits["candidates"]})
    with sqlite3.connect(svc.engine.cache_path) as db:
        rows = db.execute("select count(*) from embeddings").fetchone()[0]
    return {
        "first_build": {"documents": first.documents, "embedded": first.cache_misses},
        "second_build": {
            "documents": second.documents,
            "embedded": second.cache_misses,
            "reused": second.cache_hits,
        },
        "status_before_refresh": {k: stale.get(k) for k in ("ready", "generation")},
        "files_after_refresh": files,
        "cache_rows": rows,
    }


def large_and_unsupported(root: Path) -> dict:
    write(root, "pay.py", MODULE)
    write(root, "big.py", "def huge():\n    return 1\n" + "# pad\n" * 450_000)
    write(root, "notes.txt", "charge_with_retry is described here\n")
    write(root, "secrets.py", "API_KEY = 'charge_with_retry'\n")
    write(root, ".hidden/leak.py", "def charge_with_retry_hidden():\n    pass\n")
    config = ToolkitConfig(workspace=root)
    search = json.loads(search_code(config, query="charge_with_retry"))
    big = error_of(lambda: extract_source(config, file="big.py"))
    txt = error_of(lambda: extract_source(config, file="notes.txt"))
    secret = error_of(lambda: extract_source(config, file="secrets.py"))
    return {
        "big_file_bytes": (root / "big.py").stat().st_size,
        "search_files": sorted({m["file"] for m in search["matches"]}),
        "extract_big": big,
        "extract_txt": txt,
        "extract_secret": secret,
    }


def unicode_paths(root: Path) -> dict:
    write(root, "ödeme/işlem.py", MODULE)
    svc = service(root, root.parent / "cache.sqlite3")
    output = json.loads(svc.context(task="How are payments retried?"))
    config = ToolkitConfig(workspace=root)
    return {
        "chunk_files": sorted({c["file"] for c in output["chunks"]}),
        "extract_ok": "charge_with_retry"
        in extract_source(config, file="ödeme/işlem.py"),
    }


def concurrent_requests(root: Path) -> dict:
    for index in range(30):
        write(root, f"pkg/mod{index}.py", MODULE.replace("Ledger", f"Ledger{index}"))
    svc = service(root, root.parent / "cache.sqlite3")
    svc.engine.refresh()
    errors: list[str] = []
    done = [0]

    def worker(i: int) -> None:
        try:
            if i % 5 == 0:
                svc.refresh()
            else:
                json.loads(svc.context(task=f"ledger entry {i}"))
            done[0] += 1
        except Exception as exc:  # noqa: BLE001 - recorded, not hidden
            errors.append(f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=300)
    return {"requests": 20, "completed": done[0], "errors": errors}


def interrupted_indexing(root: Path) -> dict:
    write(root, "pay.py", MODULE)
    svc = service(root, root.parent / "cache.sqlite3")
    svc.engine.refresh()
    generation = svc.engine.status()["generation"]
    write(root, "more.py", "def reconcile(a, b):\n    return a == b\n")
    with ollama_unreachable():
        failure = error_of(svc.engine.refresh)
    after = svc.engine.status()
    still_serves = json.loads(svc.context(task="How are payments retried?"))
    return {
        "refresh_error": failure,
        "generation_kept": after["generation"] == generation,
        "ready_after_failure": after["ready"],
        "serves_previous_snapshot": [c["symbol"] for c in still_serves["chunks"]][:3],
    }


def ollama_lost_after_index(root: Path) -> dict:
    write(root, "pay.py", MODULE)
    svc = service(root, root.parent / "cache.sqlite3")
    svc.engine.refresh()
    with ollama_unreachable():
        during = json.loads(svc.context(task="payment retry charge"))
    after = json.loads(svc.context(task="payment retry charge"))
    return {
        "method_while_unreachable": during["method"],
        "fallback": during.get("fallback"),
        "chunks_while_unreachable": [c["symbol"] for c in during["chunks"]],
        "method_after_recovery": after["method"],
    }


SCENARIOS = {
    "missing_ollama": missing_ollama,
    "ollama_lost_after_index": ollama_lost_after_index,
    "missing_embedding_model": missing_model,
    "invalid_workspace": invalid_workspace,
    "empty_repository": empty_repository,
    "corrupt_cache": corrupt_cache,
    "changed_deleted_renamed_files": changed_deleted_renamed,
    "large_unsupported_sensitive_files": large_and_unsupported,
    "unicode_paths": unicode_paths,
    "concurrent_requests": concurrent_requests,
    "interrupted_indexing": interrupted_indexing,
}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    results = [
        run(name, fn)
        for name, fn in SCENARIOS.items()
        if not args.only or name in args.only
    ]
    args.output.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n")
    for row in results:
        print(json.dumps(row, ensure_ascii=False)[:400])
    return 0 if all(r["status"] == "ok" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
