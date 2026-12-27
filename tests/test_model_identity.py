"""Tests for local embedding model identity resolution."""

import io
import json
import urllib.error
from unittest.mock import Mock

import pytest

from developer_toolkit.retrieval.embedding import (
    EmbeddingConfig,
    EmbeddingError,
)
from developer_toolkit.retrieval.model_identity import (
    resolve_model_identity,
)


@pytest.fixture
def model():
    return {
        "name": "nomic-embed-text:latest",
        "digest": "a" * 64,
        "details": {
            "embedding_length": 768,
        },
        "capabilities": ["embedding"],
    }


def mock_response(monkeypatch, payload):
    opener = Mock()

    opener.open.return_value = io.BytesIO(json.dumps(payload).encode("utf-8"))

    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    return opener


@pytest.fixture(autouse=True)
def no_retry_sleep(monkeypatch):
    sleeps = []
    monkeypatch.setattr(
        "developer_toolkit.retrieval.embedding.time.sleep", sleeps.append
    )
    return sleeps


def test_valid_identity(monkeypatch, model):
    mock_response(monkeypatch, {"models": [model]})

    identity = resolve_model_identity()

    assert identity.model == "nomic-embed-text:latest"
    assert identity.digest == "a" * 64
    assert identity.dimensions == 768


def test_missing_model(monkeypatch):
    mock_response(monkeypatch, {"models": []})

    with pytest.raises(EmbeddingError, match="not found"):
        resolve_model_identity()


def test_wrong_model(monkeypatch, model):
    model["name"] = "another-model"

    mock_response(monkeypatch, {"models": [model]})

    with pytest.raises(EmbeddingError, match="not found"):
        resolve_model_identity()


def test_dimension_mismatch(monkeypatch, model):
    model["details"]["embedding_length"] = 1024

    mock_response(monkeypatch, {"models": [model]})

    with pytest.raises(EmbeddingError, match="dimension mismatch"):
        resolve_model_identity()


def test_missing_embedding_capability(monkeypatch, model):
    model["capabilities"] = ["completion"]

    mock_response(monkeypatch, {"models": [model]})

    with pytest.raises(EmbeddingError, match="does not support"):
        resolve_model_identity()


def test_missing_digest(monkeypatch, model):
    del model["digest"]

    mock_response(monkeypatch, {"models": [model]})

    with pytest.raises(EmbeddingError, match="Missing model digest"):
        resolve_model_identity()


def test_invalid_digest(monkeypatch, model):
    model["digest"] = "invalid"

    mock_response(monkeypatch, {"models": [model]})

    with pytest.raises(EmbeddingError, match="Invalid model identity"):
        resolve_model_identity()


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"models": None},
        {"models": "invalid"},
    ],
)
def test_invalid_metadata(monkeypatch, payload):
    mock_response(monkeypatch, payload)

    with pytest.raises(EmbeddingError):
        resolve_model_identity()


def test_connection_failure(monkeypatch):
    opener = Mock()

    opener.open.side_effect = urllib.error.URLError("Connection refused")

    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    with pytest.raises(EmbeddingError, match="Unable to resolve"):
        resolve_model_identity()


def test_invalid_json(monkeypatch):
    opener = Mock()
    opener.open.return_value = io.BytesIO(b"invalid json")

    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    with pytest.raises(EmbeddingError):
        resolve_model_identity()


def test_metadata_size_limit(monkeypatch):
    opener = Mock()

    opener.open.return_value = io.BytesIO(b"x" * (4 * 1024 * 1024 + 1))

    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    with pytest.raises(EmbeddingError, match="size limit"):
        resolve_model_identity()


def test_custom_model(monkeypatch, model):
    model["name"] = "custom:latest"
    model["details"]["embedding_length"] = 384

    mock_response(monkeypatch, {"models": [model]})

    identity = resolve_model_identity(
        EmbeddingConfig(
            model="custom:latest",
            dimensions=384,
        )
    )

    assert identity.model == "custom:latest"
    assert identity.dimensions == 384


def test_transient_identity_failure_is_retried(monkeypatch, model, no_retry_sleep):
    opener = mock_response(monkeypatch, {"models": [model]})
    success = opener.open.return_value
    opener.open.side_effect = [TimeoutError("timed out"), success]

    identity = resolve_model_identity()

    assert identity.digest == model["digest"]
    assert opener.open.call_count == 2
    assert no_retry_sleep == [1.0]


def test_identity_retries_are_bounded(monkeypatch, no_retry_sleep):
    opener = Mock()
    opener.open.side_effect = urllib.error.URLError("Connection refused")
    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    with pytest.raises(EmbeddingError):
        resolve_model_identity(EmbeddingConfig(max_retries=1))

    assert opener.open.call_count == 2


def test_invalid_identity_metadata_is_not_retried(monkeypatch, no_retry_sleep):
    opener = mock_response(monkeypatch, {"models": "invalid"})

    with pytest.raises(EmbeddingError):
        resolve_model_identity()

    assert opener.open.call_count == 1
