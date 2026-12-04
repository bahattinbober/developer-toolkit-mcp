"""Static Python function complexity estimation."""

import ast


class ComplexityVisitor(ast.NodeVisitor):
    """Estimate decision complexity within one function."""

    def __init__(self):
        self.score = 1

    def visit_FunctionDef(self, node):
        pass

    def visit_AsyncFunctionDef(self, node):
        pass

    def visit_ClassDef(self, node):
        pass

    def visit_Lambda(self, node):
        pass

    def visit_If(self, node):
        self.score += 1
        self.generic_visit(node)

    def visit_For(self, node):
        self.score += 1
        self.generic_visit(node)

    def visit_AsyncFor(self, node):
        self.score += 1
        self.generic_visit(node)

    def visit_While(self, node):
        self.score += 1
        self.generic_visit(node)

    def visit_IfExp(self, node):
        self.score += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        self.score += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node):
        self.score += len(node.values) - 1
        self.generic_visit(node)

    def visit_comprehension(self, node):
        self.score += 1 + len(node.ifs)
        self.generic_visit(node)

    def visit_Match(self, node):
        for case in node.cases:
            wildcard = (
                isinstance(case.pattern, ast.MatchAs)
                and case.pattern.pattern is None
                and case.guard is None
            )

            if not wildcard:
                self.score += 1

            if case.guard is not None:
                self.score += 1

        self.generic_visit(node)


def calculate_complexity(node):
    """Calculate complexity without counting nested scopes."""

    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        raise TypeError("Expected a function definition.")

    visitor = ComplexityVisitor()

    for statement in node.body:
        visitor.visit(statement)

    return visitor.score


def complexity_grade(score):
    """Return a heuristic complexity category."""

    if score <= 5:
        return "low"

    if score <= 10:
        return "moderate"

    if score <= 20:
        return "high"

    return "very_high"


def analyze_functions(source):
    """Return complexity metrics for Python functions."""

    tree = ast.parse(source)
    results = []

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue

        score = calculate_complexity(node)

        results.append(
            {
                "name": node.name,
                "line": node.lineno,
                "end_line": node.end_lineno,
                "complexity": score,
                "grade": complexity_grade(score),
                "is_async": isinstance(node, ast.AsyncFunctionDef),
            }
        )

    return sorted(
        results,
        key=lambda item: (
            -item["complexity"],
            item["line"],
        ),
    )
