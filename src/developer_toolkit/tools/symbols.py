"""Extract Python symbols and their lexical scopes."""

import ast


class SymbolVisitor(ast.NodeVisitor):
    """Collect functions, classes and methods."""

    def __init__(self):
        self.symbols = []
        self.scopes = []

    def _record(self, node, kind):
        scope_names = [name for name, _ in self.scopes]

        qualified_name = ".".join([*scope_names, node.name])

        self.symbols.append(
            {
                "name": node.name,
                "qualified_name": qualified_name,
                "kind": kind,
                "line": node.lineno,
                "end_line": node.end_lineno,
                "parent": (".".join(scope_names) if scope_names else None),
                "is_async": isinstance(node, ast.AsyncFunctionDef),
            }
        )

        self.scopes.append((node.name, kind))

        try:
            for statement in node.body:
                self.visit(statement)
        finally:
            self.scopes.pop()

    def visit_ClassDef(self, node):
        self._record(node, "class")

    def visit_FunctionDef(self, node):
        kind = "method" if self.scopes and self.scopes[-1][1] == "class" else "function"

        self._record(node, kind)

    def visit_AsyncFunctionDef(self, node):
        self.visit_FunctionDef(node)


def extract_symbols(source):
    """Extract symbols without executing Python code."""

    tree = ast.parse(source)

    visitor = SymbolVisitor()
    visitor.visit(tree)

    return sorted(
        visitor.symbols,
        key=lambda item: item["line"],
    )
