"""Bounded callee expansion from seed candidates (experimental, Stage 31).

Call edges are resolved statically and conservatively from the seed's AST;
nothing is executed and no edge is invented:

  same_class    ``self.name(...)`` / ``cls.name(...)`` resolved to a method of
                the enclosing class (not inherited methods)
  same_file     ``name(...)`` resolved to a module-level function of the same file
  unique_name   ``name(...)`` resolved to the only module-level function with
                that name in the index (no import check: marked uncertain)

Attribute calls on other objects (``obj.name(...)``) and names with several
possible definitions are ambiguous and are skipped, never guessed. Each added
candidate records ``call_edge`` with its seed, resolution kind and certainty.
"""

from __future__ import annotations

import ast
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from developer_toolkit.config import ToolkitConfig
from developer_toolkit.security.paths import resolve_workspace
from developer_toolkit.tools.source_scope import read_source_text, validate_source_path

CERTAIN = frozenset({"same_class", "same_file"})


@dataclass(frozen=True)
class CallExpansionConfig:
    max_seeds: int = 3
    max_callees_per_seed: int = 3
    max_depth: int = 2
    max_total: int = 8
    include_uncertain: bool = True

    def __post_init__(self) -> None:
        if not 1 <= self.max_seeds <= 20:
            raise ValueError("Invalid max_seeds.")
        if not 1 <= self.max_callees_per_seed <= 20:
            raise ValueError("Invalid max_callees_per_seed.")
        if not 1 <= self.max_depth <= 3:
            raise ValueError("Invalid max_depth.")
        if not 1 <= self.max_total <= 50:
            raise ValueError("Invalid max_total.")


@dataclass(frozen=True)
class Symbol:
    file: str
    qualified_name: str
    name: str
    kind: str
    start_line: int
    end_line: int


class SymbolTable:
    """Index of definitions (from semantic documents or equivalent records)."""

    def __init__(self, symbols: Iterable[Symbol]) -> None:
        self.functions: dict[str, list[Symbol]] = defaultdict(list)
        self.members: dict[tuple[str, str], Symbol] = {}
        self.by_key: dict[tuple[str, str], Symbol] = {}
        for symbol in symbols:
            self.by_key.setdefault((symbol.file, symbol.qualified_name), symbol)
            if symbol.kind == "function" and "." not in symbol.qualified_name:
                self.functions[symbol.name].append(symbol)
            elif symbol.kind == "method":
                self.members.setdefault((symbol.file, symbol.qualified_name), symbol)

    @classmethod
    def from_documents(cls, documents: Iterable) -> SymbolTable:
        return cls(
            Symbol(d.file, d.qualified_name, d.name, d.kind, d.start_line, d.end_line)
            for d in documents
        )


def _called_names(node: ast.AST) -> list[tuple[str, bool]]:
    """(name, via_self) for calls in source order, nested scopes excluded."""
    found: list[tuple[int, int, str, bool]] = []

    def visit(current: ast.AST, top: bool) -> None:
        if not top and isinstance(
            current, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
        ):
            return
        if isinstance(current, ast.Call):
            func = current.func
            if isinstance(func, ast.Name):
                found.append((current.lineno, current.col_offset, func.id, False))
            elif (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id in {"self", "cls"}
            ):
                found.append((current.lineno, current.col_offset, func.attr, True))
        for child in ast.iter_child_nodes(current):
            visit(child, False)

    visit(node, True)
    ordered: list[tuple[str, bool]] = []
    for _, _, name, via_self in sorted(found):
        if (name, via_self) not in ordered:
            ordered.append((name, via_self))
    return ordered


class _Sources:
    def __init__(self, config: ToolkitConfig) -> None:
        self.config = config
        self.trees: dict[str, ast.Module | None] = {}

    def node(self, file: str, start: int) -> ast.AST | None:
        if file not in self.trees:
            try:
                text, _ = read_source_text(
                    resolve_workspace(self.config.workspace),
                    validate_source_path(file),
                    self.config.max_file_size,
                )
                self.trees[file] = ast.parse(text)
            except (OSError, ValueError, SyntaxError, LookupError):
                self.trees[file] = None
        tree = self.trees[file]
        if tree is None:
            return None
        for current in ast.walk(tree):
            if (
                isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef))
                and current.lineno == start
            ):
                return current
        return None


def resolve_call(
    table: SymbolTable, seed: Symbol, name: str, via_self: bool
) -> tuple[Symbol, str] | None:
    if via_self:
        owner = seed.qualified_name.rpartition(".")[0]
        if not owner:
            return None
        member = table.members.get((seed.file, f"{owner}.{name}"))
        return (member, "same_class") if member else None
    definitions = table.functions.get(name, [])
    local = [d for d in definitions if d.file == seed.file]
    if len(local) == 1:
        return local[0], "same_file"
    if not local and len(definitions) == 1:
        return definitions[0], "unique_name"
    return None


def expand_callees(
    config: ToolkitConfig,
    candidates: list[dict],
    table: SymbolTable,
    expansion: CallExpansionConfig = CallExpansionConfig(),
    priority: Mapping[tuple[str, str], int] | None = None,
) -> dict:
    """Return callee candidates placed directly after their seed's score.

    ``priority`` (optional) maps (file, qualified_name) to a retrieval rank;
    a seed's resolved callees are then taken best rank first (unranked ones
    last, in source order) instead of in source order.
    """
    sources = _Sources(config)
    present = {(c["file"], c.get("qualified_name")) for c in candidates}
    seeds = [
        c
        for c in sorted(candidates, key=lambda c: (-c["score"], c["file"], c["line"]))
        if c.get("kind") in {"function", "method"}
    ][: expansion.max_seeds]

    added: list[dict] = []
    skipped_ambiguous = 0
    frontier = [(seed, 1) for seed in seeds]
    while frontier and len(added) < expansion.max_total:
        parent, depth = frontier.pop(0)
        symbol = table.by_key.get((parent["file"], parent.get("qualified_name")))
        if symbol is None:
            continue
        node = sources.node(symbol.file, symbol.start_line)
        if node is None:
            continue
        resolved_calls = []
        for order, (name, via_self) in enumerate(_called_names(node)):
            resolved = resolve_call(table, symbol, name, via_self)
            if resolved is None:
                skipped_ambiguous += 1
                continue
            rank = (priority or {}).get(
                (resolved[0].file, resolved[0].qualified_name), 10**9
            )
            resolved_calls.append((rank, order, resolved))
        if priority is not None:
            resolved_calls.sort(key=lambda item: (item[0], item[1]))
        taken = 0
        for _, _, (callee, how) in resolved_calls:
            if taken >= expansion.max_callees_per_seed:
                break
            if len(added) >= expansion.max_total:
                break
            if how not in CERTAIN and not expansion.include_uncertain:
                continue
            key = (callee.file, callee.qualified_name)
            if key in present:
                continue
            present.add(key)
            taken += 1
            candidate = {
                "file": callee.file,
                "name": callee.name,
                "qualified_name": callee.qualified_name,
                "kind": callee.kind,
                "line": callee.start_line,
                "end_line": callee.end_line,
                "parent": callee.qualified_name.rpartition(".")[0] or None,
                "score": parent["score"] - 0.001 * (len(added) + 1),
                "rank": None,
                "reasons": ["callee"],
                "call_edge": {
                    "caller": f"{symbol.file}::{symbol.qualified_name}",
                    "resolution": how,
                    "certain": how in CERTAIN,
                    "depth": depth,
                },
            }
            added.append(candidate)
            if depth < expansion.max_depth:
                frontier.append((candidate, depth + 1))

    return {
        "candidates": added,
        "seeds": len(seeds),
        "skipped_unresolved_calls": skipped_ambiguous,
    }
