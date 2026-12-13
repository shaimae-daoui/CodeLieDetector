"""Analyse syntaxique du code soumis (BF01, BF02)."""
import ast
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ParseResult:
    status: str                      # "ok", "empty" ou "syntax_error"
    error_line: Optional[int] = None
    error_message: Optional[str] = None
    imports: List[str] = field(default_factory=list)
    functions: List[str] = field(default_factory=list)
    classes: List[str] = field(default_factory=list)


def parse_code(code: str) -> ParseResult:
    if code is None or not code.strip():
        return ParseResult(status="empty", error_message="Entrée vide")
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return ParseResult(status="syntax_error", error_line=exc.lineno,
                           error_message=exc.msg)
    except (ValueError, RecursionError) as exc:
        return ParseResult(status="syntax_error", error_message=str(exc))

    imports, functions, classes = set(), [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:   # on ignore les imports relatifs
                imports.add(node.module.split(".")[0])
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)
    return ParseResult(status="ok", imports=sorted(imports),
                       functions=functions, classes=classes)