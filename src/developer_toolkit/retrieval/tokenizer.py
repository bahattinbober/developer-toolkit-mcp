"""Normalize source code and natural-language search text."""

import re

STOPWORDS = frozenset(
    [
        "a",
        "an",
        "the",
        "and",
        "or",
        "but",
        "if",
        "then",
        "else",
        "is",
        "am",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "has",
        "have",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "shall",
        "should",
        "can",
        "could",
        "may",
        "might",
        "must",
        "to",
        "of",
        "in",
        "on",
        "at",
        "by",
        "for",
        "from",
        "with",
        "as",
        "into",
        "it",
        "its",
        "this",
        "that",
        "these",
        "those",
        "i",
        "you",
        "he",
        "she",
        "we",
        "they",
        "them",
        "their",
        "our",
        "your",
        "who",
        "whom",
        "whose",
        "which",
        "what",
        "when",
        "where",
        "why",
        "how",
        "some",
        "any",
        "all",
        "each",
        "every",
        "many",
        "much",
        "please",
        "help",
        "want",
        "need",
        "def",
        "class",
        "self",
        "none",
        "true",
        "false",
        "file",
        "symbol",
        "kind",
        "signature",
        "documentation",
        "source",
    ]
)

CAMEL_BOUNDARY = re.compile(r"([a-z0-9])([A-Z])")

ACRONYM_BOUNDARY = re.compile(r"([A-Z]+)([A-Z][a-z])")

WORD_PATTERN = re.compile(r"[^\W_]+", re.UNICODE)


def normalize_word(word: str) -> str:
    """Apply conservative plural normalization."""

    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"

    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]

    return word


def tokenize(text: str) -> list[str]:
    """Split identifiers and natural language into search terms."""

    text = ACRONYM_BOUNDARY.sub(r"\1 \2", text)

    text = CAMEL_BOUNDARY.sub(r"\1 \2", text)

    tokens = []

    for word in WORD_PATTERN.findall(text.casefold()):
        if word in STOPWORDS:
            continue

        if word.isdigit():
            continue

        if len(word) < 2:
            continue

        word = normalize_word(word)

        if word not in STOPWORDS:
            tokens.append(word)

    return tokens
