"""Deterministic relevance scoring for context candidates."""

from pathlib import PurePosixPath

from developer_toolkit.context.task_analyzer import (
    TaskAnalysis,
    split_identifier,
)

ALIASES = {
    "execute": {"exec", "execution", "executing"},
    "retrieve": {"retrieval", "retrieving"},
    "retrieval": {"retrieve", "retrieving"},
    "initialize": {"init", "initialization"},
    "configuration": {"config"},
    "config": {"configuration"},
}


def expand_term(term: str) -> set[str]:
    """Expand a small set of technical synonyms."""
    return {term, *ALIASES.get(term, set())}


def tokenize_identifier(value: str) -> set[str]:
    return {part.casefold() for part in split_identifier(value) if part}


def is_test_file(file: str) -> bool:
    path = PurePosixPath(file)

    return (
        any(part in {"test", "tests"} for part in path.parts)
        or path.name.startswith("test_")
        or path.name.endswith("_test.py")
    )


def is_test_task(analysis: TaskAnalysis) -> bool:
    return bool(
        set(analysis.keywords) & {"test", "tests", "testing", "pytest", "regression"}
    )


def score_candidate(
    symbol: dict,
    file: str,
    analysis: TaskAnalysis,
) -> tuple[int, list[str]]:
    """Score symbol relevance using names, paths and task intent."""

    name = symbol["name"].casefold()
    qualified = symbol["qualified_name"].casefold()

    name_parts = tokenize_identifier(symbol["name"])
    scope_parts = tokenize_identifier(symbol["qualified_name"])

    path_parts = set()

    for part in PurePosixPath(file).with_suffix("").parts:
        path_parts.update(tokenize_identifier(part))

    score = 0
    reasons = []
    matched_terms = set()

    if file in analysis.file_paths:
        score += 250
        reasons.append("explicit_file")

    for identifier in analysis.identifiers:
        term = identifier.casefold()

        if term == qualified:
            score += 200
            reasons.append(f"qualified:{identifier}")
        elif term == name:
            score += 160
            reasons.append(f"identifier:{identifier}")

    for keyword in analysis.keywords:
        term = keyword.casefold()
        variants = expand_term(term)

        if term == name:
            score += 40
            reasons.append(f"name:{keyword}")
        elif variants & name_parts:
            score += 25
            reasons.append(f"symbol:{keyword}")
        elif variants & scope_parts:
            score += 12
            reasons.append(f"scope:{keyword}")
        elif variants & path_parts:
            score += 8
            reasons.append(f"path:{keyword}")
        else:
            continue

        matched_terms.add(term)

    if len(matched_terms) >= 2:
        bonus = min(len(matched_terms) * 8, 40)
        score += bonus
        reasons.append("multi_term_match")

    if score > 0 and is_test_file(file):
        if is_test_task(analysis):
            score += 25
            reasons.append("test_intent")
        elif file not in analysis.file_paths:
            score = max(1, score // 2)
            reasons.append("test_penalty")

    return score, reasons
