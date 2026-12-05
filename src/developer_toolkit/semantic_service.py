"""Semantic retrieval service for MCP tools."""

import json
from dataclasses import asdict
from threading import RLock
from typing import Literal

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.context.engine import build_context
from developer_toolkit.context.formatter import (
    format_compact_context,
)
from developer_toolkit.retrieval.semantic_engine import (
    SemanticRetrievalEngine,
)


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
        method: Literal["semantic", "lexical"] = "semantic",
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

        if method not in ("semantic", "lexical"):
            raise ValueError("Invalid retrieval method.")

        with self._operation_lock:
            if method == "semantic":
                self._ensure_ready()

            result = build_context(
                self.config,
                task,
                max_chars=max_chars,
                candidate_limit=candidate_limit,
                max_chunks=max_chunks,
                include_dependencies=include_dependencies,
                semantic_engine=(self.engine if method == "semantic" else None),
            )

            compact = json.loads(format_compact_context(result))

            compact["method"] = method

            compact["index_generation"] = result["selection"].get("index_generation")

            compact["read_errors"] = result["selection"].get("read_errors", 0)

            if method == "semantic":
                compact["notice"] += (
                    " The semantic index may be stale. Refresh after workspace changes."
                )

            return serialize(compact)
