"""Query-focused line selection inside large symbols (experimental, Stage 31).

Instead of the first ``max_lines_per_chunk`` lines of a symbol, a large
symbol contributes its signature plus the line windows that best match the
query terms. Scoring is purely lexical and deterministic: each query term is
weighted by its inverse line frequency within the symbol, and a window's
score is the sum of the weights of the distinct terms it contains. Symbols
that fit ``full_symbol_lines`` are packed whole, as before.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from developer_toolkit.context.task_analyzer import analyze_task, split_identifier

TOKEN_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
SUFFIXES = ("ations", "ation", "ings", "ing", "ies", "ers", "ed", "es", "er", "s")


@dataclass(frozen=True)
class FocusConfig:
    full_symbol_lines: int = 40
    window_lines: int = 20
    max_windows: int = 2
    header_max_lines: int = 4
    second_window_ratio: float = 0.5
    # Use the semantic matched window (window-mode retrieval) as the first
    # window and fill the rest lexically.
    match_first: bool = False

    def __post_init__(self) -> None:
        if not 1 <= self.full_symbol_lines <= 500:
            raise ValueError("Invalid full_symbol_lines.")
        if not 1 <= self.window_lines <= 200:
            raise ValueError("Invalid window_lines.")
        if not 1 <= self.max_windows <= 10:
            raise ValueError("Invalid max_windows.")
        if not 0 <= self.header_max_lines <= 20:
            raise ValueError("Invalid header_max_lines.")
        if not 0 <= self.second_window_ratio <= 1:
            raise ValueError("Invalid second_window_ratio.")


def stem(token: str) -> str:
    token = token.casefold()
    for suffix in SUFFIXES:
        if len(token) - len(suffix) >= 4 and token.endswith(suffix):
            if suffix == "ies":
                return token[: -len(suffix)] + "y"
            return token[: -len(suffix)]
    return token


def query_terms(task: str) -> frozenset[str]:
    """Stemmed query keywords (identifiers are split into their parts)."""
    analysis = analyze_task(task)
    terms = {stem(k) for k in analysis.keywords if len(k) >= 3}
    return frozenset(t for t in terms if len(t) >= 3)


def line_terms(line: str) -> set[str]:
    out = set()
    for token in TOKEN_PATTERN.findall(line):
        out.add(stem(token))
        for part in split_identifier(token):
            if len(part) >= 3:
                out.add(stem(part))
    return out


def _header_end(lines: list[str], start: int, end: int, limit: int) -> int:
    """Last line of the signature (first line ending with ':'), bounded."""
    if limit == 0:
        return start - 1
    for number in range(start, min(end, start + limit - 1) + 1):
        if lines[number - 1].split("#", 1)[0].rstrip().endswith(":"):
            return number
    return min(end, start + limit - 1)


def _docstring_end(lines: list[str], first: int, end: int) -> int:
    """Last line of a leading docstring starting at or after ``first``.

    Returns ``first - 1`` when the body does not open with a docstring. The
    docstring is skipped for window scoring only; it is a natural-language
    restatement of the symbol and would otherwise win every window.
    """
    number = first
    while number <= end and not lines[number - 1].strip():
        number += 1
    if number > end:
        return first - 1
    text = lines[number - 1].strip().lstrip("rRbBuU")
    quote = next((q for q in ('"""', "'''") if text.startswith(q)), None)
    if quote is None:
        return first - 1
    if text.count(quote) >= 2 and len(text) > 3:
        return number
    for closing in range(number + 1, end + 1):
        if quote in lines[closing - 1]:
            return closing
    return first - 1


def focus_ranges(
    lines: list[str],
    start: int,
    end: int,
    terms: frozenset[str],
    config: FocusConfig,
    fallback: tuple[int, int] | None = None,
) -> list[tuple[int, int]]:
    """Return sorted, merged 1-based line ranges to pack for one symbol."""
    end = min(end, len(lines))
    if end < start:
        return []
    if end - start + 1 <= config.full_symbol_lines:
        return [(start, end)]

    header_end = _header_end(lines, start, end, config.header_max_lines)
    body_start = _docstring_end(lines, header_end + 1, end) + 1
    if body_start > end:
        body_start = header_end + 1
    size = min(config.window_lines, end - body_start + 1)

    present = [line_terms(lines[n - 1]) & terms for n in range(body_start, end + 1)]
    count = len(present)
    frequency: dict[str, int] = {}
    for found in present:
        for term in found:
            frequency[term] = frequency.get(term, 0) + 1
    weight = {
        term: math.log(1 + (count - df + 0.5) / (df + 0.5))
        for term, df in frequency.items()
    }

    # Ties on the distinct-term score prefer windows with more matching
    # lines, then windows whose matches sit closest to their centre.
    matching = [index for index, found in enumerate(present) if found]
    ranked: list[tuple[float, int, float, int]] = []
    for offset in range(max(1, count - size + 1)):
        window = set().union(*present[offset : offset + size])
        inside = [i for i in matching if offset <= i < offset + size]
        centre = offset + (size - 1) / 2
        spread = abs(sum(inside) / len(inside) - centre) if inside else 0.0
        ranked.append((-sum(weight[t] for t in window), -len(inside), spread, offset))
    ranked.sort()
    scores = [(-item[0], item[3]) for item in ranked]

    usable_fallback = (
        fallback is not None and start <= fallback[0] <= fallback[1] <= end
    )
    windows: list[tuple[int, int]] = []
    if config.match_first and usable_fallback:
        windows.append(fallback)
    lexical = 0
    best = max((s for s, _ in scores), default=0.0)
    if best > 0:
        for score, offset in scores:
            if len(windows) >= config.max_windows:
                break
            if score <= 0 or (lexical and score < best * config.second_window_ratio):
                break
            first = body_start + offset
            last = first + size - 1
            if any(first <= b and last >= a for a, b in windows):
                continue
            windows.append((first, last))
            lexical += 1
    elif windows:
        pass
    elif usable_fallback:
        windows.append(fallback)
    else:
        windows.append((body_start, body_start + size - 1))

    ranges = sorted(
        [*(([(start, header_end)]) if header_end >= start else []), *windows]
    )
    merged: list[tuple[int, int]] = []
    for first, last in ranges:
        if merged and first <= merged[-1][1] + 2:
            merged[-1] = (merged[-1][0], max(merged[-1][1], last))
        else:
            merged.append((first, last))
    return merged
