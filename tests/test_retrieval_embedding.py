"""Tests for local embedding generation."""

import io
import json
import math
import urllib.error
from unittest.mock import Mock

import pytest

from developer_toolkit.retrieval.embedding import (
    EmbeddingConfig,
    EmbeddingError,
    OllamaEmbeddingClient,
    TransientEmbeddingError,
    cosine_similarity,
    normalize_vector,
)


@pytest.fixture(autouse=True)
def no_retry_sleep(monkeypatch):
    sleeps = []
    monkeypatch.setattr(
        "developer_toolkit.retrieval.embedding.time.sleep", sleeps.append
    )
    return sleeps


def test_normalize_vector():
    assert normalize_vector([3, 4]) == pytest.approx([0.6, 0.8])


@pytest.mark.parametrize(
    "vector",
    [
        [],
        [0, 0],
        [float("nan"), 1],
        [float("inf"), 1],
        ["invalid", 1],
        [True, 1],
    ],
)
def test_invalid_vector(vector):
    with pytest.raises(EmbeddingError):
        normalize_vector(vector)


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ([1, 0], [1, 0], 1),
        ([1, 0], [0, 1], 0),
        ([1, 0], [-1, 0], -1),
        ([3, 4], [6, 8], 1),
    ],
)
def test_cosine_similarity(first, second, expected):
    assert cosine_similarity(first, second) == pytest.approx(expected)


def test_dimension_mismatch():
    with pytest.raises(ValueError):
        cosine_similarity([1, 2], [1])


@pytest.fixture
def client():
    return OllamaEmbeddingClient(
        EmbeddingConfig(
            dimensions=2,
            batch_size=2,
        )
    )


def test_query_prefix(client, monkeypatch):
    request = Mock(return_value=[[1.0, 0.0]])

    monkeypatch.setattr(client, "_request", request)

    assert client.embed_query("GPU detection") == [1.0, 0.0]

    request.assert_called_once_with(["search_query: GPU detection"])


def test_document_prefix(client, monkeypatch):
    request = Mock(return_value=[[1.0, 0.0]])

    monkeypatch.setattr(client, "_request", request)

    client.embed_documents(["Detect AMD GPU"])

    request.assert_called_once_with(["search_document: Detect AMD GPU"])


def test_batching(client, monkeypatch):
    request = Mock(side_effect=lambda batch: [[1.0, 0.0] for _ in batch])

    monkeypatch.setattr(client, "_request", request)

    result = client.embed_documents(["one", "two", "three", "four", "five"])

    assert len(result) == 5
    assert request.call_count == 3

    sizes = [len(call.args[0]) for call in request.call_args_list]

    assert sizes == [2, 2, 1]


def test_empty_documents(client, monkeypatch):
    request = Mock()

    monkeypatch.setattr(client, "_request", request)

    assert client.embed_documents([]) == []
    request.assert_not_called()


@pytest.mark.parametrize("query", ["", "   "])
def test_empty_query(client, query):
    with pytest.raises(ValueError):
        client.embed_query(query)


def test_input_limit(client):
    with pytest.raises(ValueError):
        client.embed_query("x" * 13000)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"model": ""},
        {"dimensions": 0},
        {"batch_size": 0},
        {"batch_size": 129},
        {"timeout": 0},
        {"timeout": float("nan")},
        {"max_input_chars": 0},
    ],
)
def test_invalid_config(kwargs):
    with pytest.raises(ValueError):
        EmbeddingConfig(**kwargs)


def mock_response(monkeypatch, payload):
    opener = Mock()

    opener.open.return_value = io.BytesIO(json.dumps(payload).encode("utf-8"))

    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    return opener


def test_api_response(client, monkeypatch):
    opener = mock_response(
        monkeypatch,
        {"embeddings": [[3, 4]]},
    )

    vector = client.embed_query("example")

    assert vector == pytest.approx([0.6, 0.8])
    assert math.hypot(*vector) == pytest.approx(1)

    request = opener.open.call_args.args[0]
    payload = json.loads(request.data)

    assert payload["truncate"] is False
    assert payload["model"] == "nomic-embed-text:latest"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        [],
        {"embeddings": []},
        {"embeddings": [[1]]},
        {"embeddings": [[0, 0]]},
        {"embeddings": [[1, 2], [3, 4]]},
        {"embeddings": ["invalid"]},
    ],
)
def test_invalid_api_response(
    client,
    monkeypatch,
    payload,
):
    mock_response(monkeypatch, payload)

    with pytest.raises(EmbeddingError):
        client.embed_query("example")


def test_connection_failure(client, monkeypatch):
    opener = Mock()

    opener.open.side_effect = urllib.error.URLError("Connection refused")

    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    with pytest.raises(EmbeddingError):
        client.embed_query("example")


def test_http_failure(client, monkeypatch):
    opener = Mock()

    opener.open.side_effect = urllib.error.HTTPError(
        client.ENDPOINT,
        400,
        "Bad Request",
        {},
        None,
    )

    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    with pytest.raises(EmbeddingError, match="400"):
        client.embed_query("example")


def test_redirect_blocked():
    from urllib.request import Request

    from developer_toolkit.retrieval.embedding import (
        NoRedirectHandler,
    )

    handler = NoRedirectHandler()

    request = Request("http://127.0.0.1:11434/api/embed")

    with pytest.raises(
        urllib.error.HTTPError,
        match="Redirect blocked",
    ):
        handler.redirect_request(
            request,
            None,
            307,
            "Temporary Redirect",
            {},
            "https://example.com/embed",
        )


def test_transient_failure_is_retried(client, monkeypatch, no_retry_sleep):
    opener = mock_response(monkeypatch, {"embeddings": [[3, 4]]})
    success = opener.open.return_value
    opener.open.side_effect = [
        urllib.error.HTTPError(client.ENDPOINT, 503, "Unavailable", {}, None),
        TimeoutError("timed out"),
        success,
    ]

    assert client.embed_query("example") == pytest.approx([0.6, 0.8])
    assert opener.open.call_count == 3
    assert no_retry_sleep == [1.0, 2.0]


def test_retries_are_bounded(monkeypatch, no_retry_sleep):
    client = OllamaEmbeddingClient(
        EmbeddingConfig(dimensions=2, max_retries=2, retry_backoff=0.5)
    )
    opener = Mock()
    opener.open.side_effect = urllib.error.URLError("Connection refused")
    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    with pytest.raises(TransientEmbeddingError):
        client.embed_query("example")

    assert opener.open.call_count == 3
    assert no_retry_sleep == [0.5, 1.0]


@pytest.mark.parametrize("code", [401, 404, 413])
def test_permanent_http_failure_is_not_retried(
    client, monkeypatch, no_retry_sleep, code
):
    opener = Mock()
    opener.open.side_effect = urllib.error.HTTPError(
        client.ENDPOINT, code, "Error", {}, None
    )
    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    with pytest.raises(EmbeddingError, match=str(code)) as caught:
        client.embed_query("example")

    assert not isinstance(caught.value, TransientEmbeddingError)
    assert opener.open.call_count == 1
    assert no_retry_sleep == []


def test_invalid_response_is_not_retried(client, monkeypatch, no_retry_sleep):
    opener = mock_response(monkeypatch, {"embeddings": [[1]]})

    with pytest.raises(EmbeddingError):
        client.embed_query("example")

    assert opener.open.call_count == 1
    assert no_retry_sleep == []


def test_retry_disabled(monkeypatch, no_retry_sleep):
    client = OllamaEmbeddingClient(EmbeddingConfig(dimensions=2, max_retries=0))
    opener = Mock()
    opener.open.side_effect = urllib.error.URLError("Connection refused")
    monkeypatch.setattr(
        "urllib.request.build_opener",
        Mock(return_value=opener),
    )

    with pytest.raises(TransientEmbeddingError):
        client.embed_query("example")

    assert opener.open.call_count == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_retries": -1},
        {"max_retries": 11},
        {"max_retries": True},
        {"retry_backoff": -1.0},
        {"retry_backoff": float("nan")},
        {"retry_backoff": 61.0},
    ],
)
def test_invalid_retry_config(kwargs):
    with pytest.raises(ValueError):
        EmbeddingConfig(**kwargs)


def test_oversized_response_rejected(client, monkeypatch):
    opener = Mock()
    opener.open.return_value = io.BytesIO(
        b'{"embeddings": [' + b" " * (6 * 1024 * 1024) + b"]}"
    )
    monkeypatch.setattr("urllib.request.build_opener", Mock(return_value=opener))

    with pytest.raises(EmbeddingError, match="size limit"):
        client.embed_query("example")
