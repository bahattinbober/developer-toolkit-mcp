"""Tests for lexical normalization and BM25 retrieval."""

import pytest

from developer_toolkit.retrieval.bm25 import BM25Index
from developer_toolkit.retrieval.documents import build_documents
from developer_toolkit.retrieval.tokenizer import tokenize


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("estimate_prompt_tokens", ["estimate", "prompt", "token"]),
        ("SchedulerStore", ["scheduler", "store"]),
        ("AsyncHTTPClient", ["async", "http", "client"]),
        ("The agent has a task", ["agent", "task"]),
        ("tasks messages capabilities", ["task", "message", "capability"]),
        ("", []),
        ("123 456 task", ["task"]),
    ],
)
def test_tokenization(text, expected):
    assert tokenize(text) == expected


@pytest.fixture
def documents():
    return (
        build_documents(
            "def count_tokens():\n"
            '    """Estimate conversation token usage."""\n'
            "    return 42\n",
            "tokens.py",
        )
        + build_documents(
            "def poll_mailbox():\n"
            '    """Receive incoming email messages."""\n'
            "    return []\n",
            "email.py",
        )
        + build_documents(
            "def get_due_tasks():\n"
            '    """Return scheduled tasks ready to run."""\n'
            "    return []\n",
            "scheduler.py",
        )
    )


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("conversation tokens", "count_tokens"),
        ("incoming email messages", "poll_mailbox"),
        ("scheduled tasks", "get_due_tasks"),
    ],
)
def test_search(documents, query, expected):
    hits = BM25Index(documents).search(query)
    assert hits[0].document.name == expected


def test_unknown_query(documents):
    assert BM25Index(documents).search("unrelatedxyz") == []


def test_empty_query(documents):
    assert BM25Index(documents).search("") == []


def test_empty_index():
    assert BM25Index([]).search("task") == []


def test_positive_scores(documents):
    hits = BM25Index(documents).search("return")
    assert hits
    assert all(hit.score > 0 for hit in hits)


def test_limit(documents):
    hits = BM25Index(documents).search("return", limit=1)
    assert len(hits) == 1


def test_matched_terms(documents):
    hits = BM25Index(documents).search("conversation tokens")
    assert hits[0].matched_terms == ("conversation", "token")


def test_deterministic_results(documents):
    index = BM25Index(documents)
    assert index.search("return") == index.search("return")


def test_rare_terms_have_higher_idf(documents):
    index = BM25Index(documents)
    assert index.idf["conversation"] > index.idf["return"]


def test_duplicate_query_terms(documents):
    index = BM25Index(documents)
    assert index.search("token") == index.search("token token token")


def test_duplicate_documents(documents):
    with pytest.raises(ValueError):
        BM25Index(documents + documents)


@pytest.mark.parametrize("limit", [0, 501])
def test_invalid_limit(documents, limit):
    with pytest.raises(ValueError):
        BM25Index(documents).search("task", limit=limit)


@pytest.mark.parametrize("k1", [0, -1])
def test_invalid_k1(documents, k1):
    with pytest.raises(ValueError):
        BM25Index(documents, k1=k1)


@pytest.mark.parametrize("b", [-0.1, 1.1])
def test_invalid_b(documents, b):
    with pytest.raises(ValueError):
        BM25Index(documents, b=b)
