"""Extract static Python import declarations."""

import ast


def extract_imports(source):
    """Extract import declarations without executing code."""

    tree = ast.parse(source)
    imports = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(
                    {
                        "kind": "import",
                        "module": alias.name,
                        "name": None,
                        "alias": alias.asname,
                        "level": 0,
                        "line": node.lineno,
                    }
                )

        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                imports.append(
                    {
                        "kind": "from",
                        "module": node.module or "",
                        "name": alias.name,
                        "alias": alias.asname,
                        "level": node.level,
                        "line": node.lineno,
                    }
                )

    return sorted(
        imports,
        key=lambda item: item["line"],
    )
