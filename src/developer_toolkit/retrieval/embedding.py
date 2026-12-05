"""Local embedding client backed by Ollama."""

import json
import math
import urllib.error
import urllib.request
from dataclasses import dataclass


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Prevent embedding requests from following redirects."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(
            req.full_url, code, "Redirect blocked", headers, fp
        )


class EmbeddingError(RuntimeError):
    """Raised when embedding generation fails."""


def normalize_vector(vector: list[float]) -> list[float]:
    """Validate and normalize an embedding vector."""

    if not vector:
        raise EmbeddingError("Empty embedding vector.")

    if any(
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        for value in vector
    ):
        raise EmbeddingError("Invalid embedding values.")

    norm = math.hypot(*vector)

    if not norm or not math.isfinite(norm):
        raise EmbeddingError("Invalid embedding norm.")

    return [value / norm for value in vector]


def cosine_similarity(
    first: list[float],
    second: list[float],
) -> float:
    """Calculate cosine similarity between two vectors."""

    if len(first) != len(second):
        raise ValueError("Embedding dimension mismatch.")

    a = normalize_vector(first)
    b = normalize_vector(second)

    score = math.fsum(x * y for x, y in zip(a, b))

    return max(-1.0, min(1.0, score))


@dataclass(frozen=True)
class EmbeddingConfig:
    model: str = "nomic-embed-text:latest"
    dimensions: int = 768
    batch_size: int = 32
    timeout: float = 120.0
    max_input_chars: int = 12000

    def __post_init__(self):
        if not self.model.strip():
            raise ValueError("Model name is required.")

        if not 1 <= self.dimensions <= 8192:
            raise ValueError("Invalid dimensions.")

        if not 1 <= self.batch_size <= 128:
            raise ValueError("Invalid batch size.")

        if not math.isfinite(self.timeout) or self.timeout <= 0:
            raise ValueError("Invalid timeout.")

        if not 1 <= self.max_input_chars <= 100000:
            raise ValueError("Invalid input character limit.")


class OllamaEmbeddingClient:
    """Generate normalized embeddings through local Ollama."""

    ENDPOINT = "http://127.0.0.1:11434/api/embed"

    def __init__(
        self,
        config: EmbeddingConfig | None = None,
    ):
        self.config = config or EmbeddingConfig()

    def _request(
        self,
        texts: list[str],
    ) -> list[list[float]]:
        payload = json.dumps(
            {
                "model": self.config.model,
                "input": texts,
                "truncate": False,
            }
        ).encode("utf-8")

        request = urllib.request.Request(
            self.ENDPOINT,
            data=payload,
            headers={
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({}), NoRedirectHandler()
            )

            with opener.open(
                request,
                timeout=self.config.timeout,
            ) as response:
                result = json.load(response)

        except urllib.error.HTTPError as exc:
            raise EmbeddingError(f"Ollama HTTP error: {exc.code}") from exc

        except (OSError, ValueError) as exc:
            raise EmbeddingError("Ollama embedding request failed.") from exc

        if not isinstance(result, dict):
            raise EmbeddingError("Invalid Ollama response.")

        vectors = result.get("embeddings")

        if not isinstance(vectors, list):
            raise EmbeddingError("Missing embeddings.")

        if len(vectors) != len(texts):
            raise EmbeddingError("Embedding count mismatch.")

        normalized = []

        for vector in vectors:
            if not isinstance(vector, list):
                raise EmbeddingError("Invalid embedding vector.")

            if len(vector) != self.config.dimensions:
                raise EmbeddingError("Embedding dimension mismatch.")

            normalized.append(normalize_vector(vector))

        return normalized

    def _prepare(
        self,
        text: str,
        prefix: str,
    ) -> str:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Embedding input must be non-empty text.")

        prepared = prefix + text.strip()

        if len(prepared) > self.config.max_input_chars:
            raise ValueError("Embedding input exceeds character limit.")

        return prepared

    def embed_query(self, query: str) -> list[float]:
        prepared = self._prepare(
            query,
            "search_query: ",
        )

        return self._request([prepared])[0]

    def embed_documents(
        self,
        documents: list[str],
    ) -> list[list[float]]:
        prepared = [
            self._prepare(
                document,
                "search_document: ",
            )
            for document in documents
        ]

        vectors = []

        for start in range(
            0,
            len(prepared),
            self.config.batch_size,
        ):
            batch = prepared[start : start + self.config.batch_size]

            vectors.extend(self._request(batch))

        return vectors
