"""Semantic retrieval service for MCP tools."""

import json
import re
from dataclasses import asdict
from threading import RLock
from typing import Literal

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.engine import build_context
from developer_toolkit.context.formatter import (
    format_compact_context,
)
from developer_toolkit.retrieval.embedding import EmbeddingError
from developer_toolkit.retrieval.semantic_engine import (
    SemanticRetrievalEngine,
)

CONTEXT_METHODS = ("rrf", "semantic", "lexical")
"""``rrf`` (default): embedding similarity fused with BM25. ``semantic``:
embedding similarity only (the pre-Stage 35 default, kept for compatibility).
``lexical``: keyword scoring without an embedding server."""


_ABSOLUTE_PATH = re.compile(r"/[^\s'\"]*[^\s'\".,:;]")


def redact_paths(message: str) -> str:
    """Hide absolute paths (e.g. the cache location in the home directory)."""
    return _ABSOLUTE_PATH.sub("<path>", message)


def serialize(data: dict) -> str:
    return json.dumps(
        data,
        ensure_ascii=False,
        separators=(",", ":"),
    )


class SemanticService:
    """Manage one semantic engine per MCP server."""

    def __init__(self, config: ToolkitConfig):
        self.config = config
        self.engine = SemanticRetrievalEngine(config)
        self._operation_lock = RLock()

    def _ensure_ready(self) -> None:
        if not self.engine.ready:
            self.engine.refresh()

    def status(self) -> str:
        return serialize(self.engine.status())

    def refresh(self) -> str:
        with self._operation_lock:
            statistics = self.engine.refresh()

            return serialize(
                {
                    "status": "completed",
                    "generation": self.engine.status()["generation"],
                    "statistics": asdict(statistics),
                }
            )

    def search(
        self,
        query: str,
        limit: int = 20,
    ) -> str:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query must be non-empty text.")

        if len(query) > 10000:
            raise ValueError("Query is too long.")

        if not 1 <= limit <= 50:
            raise ValueError("Limit must be between 1 and 50.")

        with self._operation_lock:
            self._ensure_ready()

            result = self.engine.select_candidates(
                query,
                limit=limit,
            )

            result["index_generation"] = self.engine.status()["generation"]

            result["notice"] = (
                "Search results are relevance estimates. "
                "The index may be stale until refreshed."
            )

            return serialize(result)

    def context(
        self,
        task: str,
        max_chars: int = 12000,
        candidate_limit: int = 50,
        max_chunks: int = 20,
        include_dependencies: bool = True,
        method: Literal["rrf", "semantic", "lexical"] = "rrf",
    ) -> str:
        if not isinstance(task, str) or not task.strip():
            raise ValueError("Task must be non-empty text.")

        if len(task) > 10000:
            raise ValueError("Task is too long.")

        if not 1 <= max_chars <= 32000:
            raise ValueError("Invalid character budget.")

        if not 1 <= candidate_limit <= 100:
            raise ValueError("Invalid candidate limit.")

        if not 1 <= max_chunks <= 30:
            raise ValueError("Invalid chunk limit.")

        if method not in CONTEXT_METHODS:
            raise ValueError("Invalid retrieval method.")

        with self._operation_lock:
            requested = method
            fallback_reason = None

            def run(selected: str) -> dict:
                return build_context(
                    self.config,
                    task,
                    max_chars=max_chars,
                    candidate_limit=candidate_limit,
                    max_chunks=max_chunks,
                    include_dependencies=include_dependencies,
                    semantic_engine=(self.engine if selected != "lexical" else None),
                    ranking="rrf" if selected == "rrf" else "semantic",
                )

            try:
                if method != "lexical":
                    self._ensure_ready()
                result = run(method)
            except EmbeddingError as error:
                # The embedding server can fail while building the index or
                # while embedding the query of a later call. The default
                # method degrades to lexical retrieval with a visible notice;
                # an explicit "semantic" request fails.
                if method != "rrf":
                    raise

                method = "lexical"
                fallback_reason = redact_paths(str(error))[:300]
                result = run(method)

            compact = json.loads(format_compact_context(result))

            compact["method"] = method

            if fallback_reason is not None:
                compact["fallback"] = {
                    "requested_method": requested,
                    "used_method": method,
                    "reason": fallback_reason,
                }
                compact["notice"] += (
                    " The embedding server was unavailable, so lexical"
                    " retrieval was used; results may be less relevant."
                )

            compact["index_generation"] = result["selection"].get("index_generation")

            compact["read_errors"] = result["selection"].get("read_errors", 0)

            if method != "lexical":
                compact["notice"] += (
                    " The semantic index may be stale. Refresh after workspace changes."
                )

            return serialize(compact)
