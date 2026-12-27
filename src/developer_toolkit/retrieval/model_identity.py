"""Resolve the identity of a local Ollama embedding model."""

import json
import urllib.error
import urllib.request

from developer_toolkit.retrieval.embedding import (
    TRANSIENT_HTTP_CODES,
    EmbeddingConfig,
    EmbeddingError,
    NoRedirectHandler,
    TransientEmbeddingError,
    call_with_retries,
)
from developer_toolkit.retrieval.embedding_cache import CacheIdentity


def resolve_model_identity(
    config: EmbeddingConfig | None = None,
) -> CacheIdentity:
    """Resolve the installed model digest from local Ollama.

    Transient failures are retried within the configured bound.
    """

    config = config or EmbeddingConfig()

    return call_with_retries(
        lambda: _resolve_once(config),
        config.max_retries,
        config.retry_backoff,
    )


def _resolve_once(config: EmbeddingConfig) -> CacheIdentity:
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        NoRedirectHandler(),
    )

    try:
        with opener.open(
            "http://127.0.0.1:11434/api/tags",
            timeout=min(config.timeout, 30),
        ) as response:
            payload = response.read(4 * 1024 * 1024 + 1)

        if len(payload) > 4 * 1024 * 1024:
            raise EmbeddingError("Model metadata exceeds size limit.")

        data = json.loads(payload)

    except urllib.error.HTTPError as exc:
        error = (
            TransientEmbeddingError
            if exc.code in TRANSIENT_HTTP_CODES
            else EmbeddingError
        )
        raise error("Unable to resolve local model identity.") from exc

    except OSError as exc:
        raise TransientEmbeddingError(
            "Unable to resolve local model identity."
        ) from exc

    except ValueError as exc:
        raise EmbeddingError("Unable to resolve local model identity.") from exc

    if not isinstance(data, dict):
        raise EmbeddingError("Invalid model metadata.")

    models = data.get("models")

    if not isinstance(models, list):
        raise EmbeddingError("Missing model list.")

    for model in models:
        if not isinstance(model, dict):
            continue

        if model.get("name") != config.model:
            continue

        details = model.get("details")

        if isinstance(details, dict):
            dimensions = details.get("embedding_length")

            if dimensions is not None and dimensions != config.dimensions:
                raise EmbeddingError("Model dimension mismatch.")

        capabilities = model.get("capabilities")

        if isinstance(capabilities, list) and "embedding" not in capabilities:
            raise EmbeddingError("Model does not support embeddings.")

        digest = model.get("digest")

        if not isinstance(digest, str):
            raise EmbeddingError("Missing model digest.")

        try:
            return CacheIdentity(
                model=config.model,
                digest=digest,
                dimensions=config.dimensions,
            )
        except ValueError as exc:
            raise EmbeddingError("Invalid model identity.") from exc

    raise EmbeddingError(f"Local model not found: {config.model}")
