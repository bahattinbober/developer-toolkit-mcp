"""Stage 33 deterministic answer scoring.

All scores are computed from the answer text and the pinned repository only:

- citation recall (strict scorer of Stage 30/32, plus the lenient variant);
- claim coverage: a claim counts when the answer contains (case-insensitive)
  at least one alternative of every keyword group of that claim;
- hallucination proxies:
  * fabricated paths: ``*.py`` paths named in the answer that do not exist
    in the repository (suffix match);
  * fabricated identifiers: code-formatted identifiers (in backticks or as
    ``name(``) that occur nowhere in the repository's Python source;
  * invalid citations: ``path:start-end`` whose file exists but whose range
    lies beyond the end of the file;
- abstention: the answer states it could not find / is unsure.

These are proxies, not a judgement of semantic correctness. Keyword claim
coverage can miss correct paraphrases and can be fooled by an answer that
names the right words with wrong logic; it is reported as such.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from run_claude_code_ab import CITATION, score
from run_local_model_validation import lenient_score
from stage33_agent import walk_files

PATH = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)*[\w.-]+\.py)\b")
BACKTICK = re.compile(r"`([^`\n]{1,120})`")
CALL = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]{2,})\(")
IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
ABSTAIN = re.compile(
    r"(could not find|couldn't find|cannot find|can't find|not able to find|unable to (find|locate|determine)|"
    r"not (?:shown|present|visible) in the (?:code|source|retrieved)|i am not sure|i'm not sure|"
    r"does not (?:answer|show)|no (?:relevant )?(?:code|evidence) (?:was )?found|insufficient)",
    re.IGNORECASE,
)
COMMON = {
    "None", "True", "False", "self", "cls", "print", "len", "dict", "list", "str", "int",
    "set", "tuple", "isinstance", "getattr", "setattr", "hasattr", "super", "type", "bool",
    "float", "range", "open", "json", "time", "asyncio", "await", "async", "return", "raise",
    "lambda", "yield", "Exception", "ValueError", "TypeError", "KeyError", "RuntimeError",
}


@lru_cache(maxsize=8)
def repository_index(root: str) -> tuple[frozenset[str], frozenset[str], dict[str, int]]:
    """(python file paths, identifiers in python source, line counts)."""

    base = Path(root)
    files: set[str] = set()
    identifiers: set[str] = set()
    lines: dict[str, int] = {}
    for relative in walk_files(base):
        if relative.suffix != ".py":
            continue
        try:
            text = (base / relative).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        files.add(str(relative))
        lines[str(relative)] = text.count("\n") + 1
        identifiers.update(IDENT.findall(text))
    return frozenset(files), frozenset(identifiers), lines


def _resolve_all(path: str, files: frozenset[str]) -> list[str]:
    """Every repository file a cited path can denote, sorted.

    A bare or partial path (``events.py``) may match several files; callers
    must not depend on set iteration order (Stage 35 fix: the previous
    version picked an arbitrary match, which made citation checks depend on
    PYTHONHASHSEED).
    """

    path = path.lstrip("./")
    if path in files:
        return [path]
    return sorted(f for f in files if f.endswith("/" + path))


def _resolve(path: str, files: frozenset[str]) -> str | None:
    matches = _resolve_all(path, files)
    return matches[0] if matches else None


def claim_coverage(task: dict, answer: str) -> dict:
    folded = answer.lower()
    per_claim = {}
    for claim in task["required_claims"]:
        groups = claim.get("keywords") or []
        per_claim[claim["id"]] = bool(groups) and all(
            any(keyword.lower() in folded for keyword in group) for group in groups
        )
    covered = sum(per_claim.values())
    return {
        "claims": per_claim,
        "claim_coverage": covered / len(per_claim) if per_claim else None,
        "all_claims": bool(per_claim) and covered == len(per_claim),
    }


def hallucination(answer: str, root: Path) -> dict:
    files, identifiers, line_counts = repository_index(str(root))
    paths = sorted(set(PATH.findall(answer)))
    fabricated_paths = [p for p in paths if _resolve(p, files) is None]
    candidates: set[str] = set()
    for span in BACKTICK.findall(answer):
        if ":" in span and ".py" in span:
            continue  # a citation, handled below
        for token in re.split(r"[\s.()\[\],=:'\"]+", span):
            if IDENT.fullmatch(token or "") and len(token) > 2:
                candidates.add(token)
    candidates.update(CALL.findall(answer))
    candidates -= COMMON
    fabricated_identifiers = sorted(t for t in candidates if t not in identifiers)
    invalid = []
    for match in CITATION.finditer(answer):
        candidates_for_path = _resolve_all(match.group(1), files)
        if not candidates_for_path:
            continue
        start = int(match.group(2))
        end = int(match.group(3) or start)
        # Invalid only if no file the path can denote has these lines.
        if max(start, end) > max(line_counts.get(f, 0) for f in candidates_for_path) + 1:
            invalid.append(match.group(0))
    return {
        "paths_named": len(paths),
        "fabricated_paths": fabricated_paths,
        "identifiers_checked": len(candidates),
        "fabricated_identifiers": fabricated_identifiers,
        "invalid_citations": invalid,
        "any_fabrication": bool(fabricated_paths or fabricated_identifiers or invalid),
    }


def score_answer(task: dict, answer: str, root: Path) -> dict:
    strict = score(task, answer)
    lenient = lenient_score(task, answer)
    return {
        "evidence_recall_strict": strict["evidence_recall"],
        "evidence_recall_lenient": lenient["evidence_recall"],
        "evidence_file_recall": lenient["evidence_file_recall"],
        "symbol_recall": strict["required_symbol_recall"],
        "citations": strict["citations"],
        **claim_coverage(task, answer),
        **hallucination(answer, root),
        "abstains": bool(ABSTAIN.search(answer)),
        "answer_chars": len(answer),
        "empty_answer": not answer.strip(),
    }
