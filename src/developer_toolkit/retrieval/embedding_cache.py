"""Persistent SQLite cache for local embeddings."""

import hashlib
import json
import math
import os
import re
import sqlite3
import struct
from dataclasses import dataclass
from pathlib import Path

from developer_toolkit.retrieval.embedding import (
    EmbeddingError,
    normalize_vector,
)

CACHE_SCHEMA_VERSION = "1"


@dataclass(frozen=True)
class CacheIdentity:
    model: str
    digest: str
    dimensions: int = 768
    schema_version: str = CACHE_SCHEMA_VERSION

    def __post_init__(self):
        if not self.model.strip():
            raise ValueError("Model name is required.")

        if not re.fullmatch(r"[a-fA-F0-9]{64}", self.digest):
            raise ValueError("Invalid model digest.")

        if not 1 <= self.dimensions <= 8192:
            raise ValueError("Invalid embedding dimensions.")

        if not self.schema_version.strip():
            raise ValueError("Schema version is required.")


def make_cache_key(
    identity: CacheIdentity,
    text: str,
) -> str:
    """Generate a deterministic embedding cache key."""

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Cache input must be non-empty text.")

    payload = json.dumps(
        {
            "model": identity.model,
            "digest": identity.digest.lower(),
            "dimensions": identity.dimensions,
            "schema_version": identity.schema_version,
            "text_hash": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        },
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class EmbeddingCache:
    """Store normalized embeddings as float32 BLOBs."""

    def __init__(
        self,
        path: Path,
        identity: CacheIdentity,
    ):
        self.path = Path(path).expanduser()
        self.identity = identity

        self.path.parent.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700,
        )

        fd = os.open(
            self.path,
            os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
            0o600,
        )

        os.close(fd)

        self._connection = sqlite3.connect(
            self.path,
            timeout=30,
        )

        try:
            self._create_schema()
        except sqlite3.DatabaseError as exc:
            self._connection.close()
            raise EmbeddingError(
                f"Embedding cache is not a valid SQLite database: {self.path}. "
                "Delete the file to rebuild the cache."
            ) from exc

    def _create_schema(self) -> None:
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS embeddings (
                cache_key TEXT PRIMARY KEY,
                model TEXT NOT NULL,
                model_digest TEXT NOT NULL,
                dimensions INTEGER NOT NULL,
                schema_version TEXT NOT NULL,
                vector BLOB NOT NULL,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        self._connection.commit()

    def _encode(self, vector: list[float]) -> bytes:
        if len(vector) != self.identity.dimensions:
            raise ValueError("Embedding dimension mismatch.")

        normalized = normalize_vector(vector)

        return struct.pack(
            f"<{self.identity.dimensions}f",
            *normalized,
        )

    def _decode(self, blob: bytes) -> list[float]:
        expected = self.identity.dimensions * 4

        if len(blob) != expected:
            raise ValueError("Invalid cached vector size.")

        vector = list(
            struct.unpack(
                f"<{self.identity.dimensions}f",
                blob,
            )
        )

        if not all(math.isfinite(v) for v in vector):
            raise ValueError("Invalid cached vector values.")

        return normalize_vector(vector)

    def get(self, text: str) -> list[float] | None:
        key = make_cache_key(self.identity, text)

        row = self._connection.execute(
            """
            SELECT vector
            FROM embeddings
            WHERE cache_key = ?
            """,
            (key,),
        ).fetchone()

        if row is None:
            return None

        return self._decode(row[0])

    def put(
        self,
        text: str,
        vector: list[float],
    ) -> None:
        self.put_many([(text, vector)])

    def put_many(
        self,
        entries: list[tuple[str, list[float]]],
    ) -> None:
        rows = []

        for text, vector in entries:
            rows.append(
                (
                    make_cache_key(self.identity, text),
                    self.identity.model,
                    self.identity.digest.lower(),
                    self.identity.dimensions,
                    self.identity.schema_version,
                    self._encode(vector),
                )
            )

        with self._connection:
            self._connection.executemany(
                """
                INSERT OR REPLACE INTO embeddings (
                    cache_key,
                    model,
                    model_digest,
                    dimensions,
                    schema_version,
                    vector
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

    def count(self) -> int:
        row = self._connection.execute(
            """
            SELECT COUNT(*)
            FROM embeddings
            WHERE model = ?
              AND model_digest = ?
              AND dimensions = ?
              AND schema_version = ?
            """,
            (
                self.identity.model,
                self.identity.digest.lower(),
                self.identity.dimensions,
                self.identity.schema_version,
            ),
        ).fetchone()

        return row[0]

    def close(self) -> None:
        self._connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.close()
