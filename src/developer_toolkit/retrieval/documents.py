"""Build searchable documents from Python source symbols."""

import ast
import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class SemanticDocument:
    document_id: str
    file: str
    name: str
    qualified_name: str
    kind: str
    start_line: int
    end_line: int
    signature: str
    docstring: str
    source: str
    text: str


def build_documents(
    source: str,
    file: str,
    max_source_chars: int = 6000,
) -> list[SemanticDocument]:
    """Convert Python declarations into retrieval documents."""

    if not 100 <= max_source_chars <= 32000:
        raise ValueError("max_source_chars must be between 100 and 32000.")

    tree = ast.parse(source)
    lines = source.splitlines()
    documents = []
    scopes = []

    class Visitor(ast.NodeVisitor):
        def add_document(self, node, kind):
            qualified_name = ".".join([name for name, _ in scopes] + [node.name])

            start = node.lineno
            end = node.end_lineno or start

            code = "\n".join(lines[start - 1 : end])[:max_source_chars]

            docstring = ast.get_docstring(node) or ""
            docstring = docstring[:2000]

            if isinstance(node, ast.ClassDef):
                bases = ", ".join(ast.unparse(base) for base in node.bases)
                signature = f"class {node.name}({bases})"
            else:
                prefix = (
                    "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
                )

                signature = f"{prefix} {node.name}({ast.unparse(node.args)})"

                if node.returns is not None:
                    signature += f" -> {ast.unparse(node.returns)}"

            signature = signature[:2000]

            identity = f"{file}:{qualified_name}:{start}"

            document_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()

            text = "\n".join(
                [
                    f"File: {file}",
                    f"Symbol: {qualified_name}",
                    f"Kind: {kind}",
                    f"Signature: {signature}",
                    f"Documentation: {docstring}",
                    f"Source:\n{code}",
                ]
            )

            documents.append(
                SemanticDocument(
                    document_id=document_id,
                    file=file,
                    name=node.name,
                    qualified_name=qualified_name,
                    kind=kind,
                    start_line=start,
                    end_line=end,
                    signature=signature,
                    docstring=docstring,
                    source=code,
                    text=text,
                )
            )

            scopes.append((node.name, kind))

            try:
                self.generic_visit(node)
            finally:
                scopes.pop()

        def visit_ClassDef(self, node):
            self.add_document(node, "class")

        def visit_FunctionDef(self, node):
            kind = "method" if scopes and scopes[-1][1] == "class" else "function"

            self.add_document(node, kind)

        def visit_AsyncFunctionDef(self, node):
            self.visit_FunctionDef(node)

    Visitor().visit(tree)

    return documents
