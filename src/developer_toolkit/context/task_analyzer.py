"""Deterministic extraction of technical terms from coding tasks."""

import re
from dataclasses import dataclass

STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "to",
        "of",
        "in",
        "on",
        "for",
        "and",
        "or",
        "with",
        "from",
        "by",
        "is",
        "are",
        "be",
        "this",
        "that",
        "it",
        "please",
        "can",
        "you",
        "how",
        "what",
        "where",
        "why",
        "should",
        "would",
        "fix",
        "improve",
        "refactor",
        "update",
        "add",
        "remove",
        "implement",
        "change",
        "find",
        "check",
        "make",
        "use",
        "create",
        "explain",
        "analyze",
        "review",
        "class",
        "function",
        "method",
        "file",
        "code",
        "project",
        "module",
        "bir",
        "ve",
        "ile",
        "için",
        "olan",
        "nasıl",
        "neden",
        "hangi",
        "bu",
        "şu",
        "düzelt",
        "geliştir",
        "ekle",
        "kaldır",
        "incele",
        "değiştir",
        "iyileştir",
        "fonksiyon",
        "sınıf",
        "dosya",
        "kod",
        "proje",
        "içinde",
        "üzerinde",
    }
)

IDENTIFIER_PATTERN = re.compile(
    r"[^\W\d]\w*(?:\.[^\W\d]\w*)*",
    re.UNICODE,
)

PATH_PATTERN = re.compile(r"(?<![\w/])(?:[\w.-]+/)*[\w.-]+\.py\b")

CAMEL_PATTERN = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z]|$)|\d+")


@dataclass(frozen=True)
class TaskAnalysis:
    task: str
    identifiers: tuple[str, ...]
    file_paths: tuple[str, ...]
    keywords: tuple[str, ...]


def split_identifier(value: str) -> list[str]:
    """Split common Python identifier naming conventions."""
    parts = re.split(r"[_.]+", value)
    result = []

    for part in parts:
        if part.isascii():
            matches = CAMEL_PATTERN.findall(part)
            result.extend(matches or [part])
        elif part:
            result.append(part)

    return result


def analyze_task(
    task: str,
    max_terms: int = 30,
) -> TaskAnalysis:
    """Extract bounded search hints from a coding task."""
    task = task.strip()

    if not task:
        raise ValueError("Task must not be empty.")

    if len(task) > 10000:
        raise ValueError("Task exceeds maximum length.")

    if not 1 <= max_terms <= 100:
        raise ValueError("max_terms must be between 1 and 100.")

    file_paths = list(dict.fromkeys(PATH_PATTERN.findall(task)))

    identifiers = []
    keywords = []
    seen_identifiers = set()
    seen_keywords = set()

    def add_keyword(value: str) -> None:
        normalized = value.casefold()

        if (
            len(normalized) >= 2
            and normalized not in STOP_WORDS
            and normalized not in seen_keywords
            and len(keywords) < max_terms
        ):
            seen_keywords.add(normalized)
            keywords.append(normalized)

    for match in IDENTIFIER_PATTERN.finditer(task):
        value = match.group()
        normalized = value.casefold()

        if normalized in STOP_WORDS:
            continue

        is_identifier = (
            "_" in value
            or "." in value
            or any(char.isupper() for char in value[1:])
            or (match.start() > 0 and task[match.start() - 1] == "`")
        )

        if (
            is_identifier
            and value not in seen_identifiers
            and len(identifiers) < max_terms
        ):
            seen_identifiers.add(value)
            identifiers.append(value)

        add_keyword(value)

        if is_identifier:
            for part in split_identifier(value):
                add_keyword(part)

    return TaskAnalysis(
        task=task,
        identifiers=tuple(identifiers),
        file_paths=tuple(file_paths[:max_terms]),
        keywords=tuple(keywords),
    )
