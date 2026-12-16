"""Analyse syntaxique du code soumis (BF01, BF02)."""
import ast
from dataclasses import dataclass, field


@dataclass
class ParseResult:
    """Résultat de l'analyse syntaxique d'un code Python.

    `status` vaut "ok", "empty" ou "syntax_error". En cas d'erreur de syntaxe,
    `error_line` et `error_message` décrivent le problème. Sinon, `imports`,
    `functions` et `classes` listent ce que le code contient.
    """

    status: str
    error_line: int | None = None
    error_message: str | None = None
    imports: list[str] = field(default_factory=list)
    functions: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)


def _imported_modules(node):
    """Renvoie les noms de modules importés par un nœud (imports relatifs ignorés)."""
    if isinstance(node, ast.Import):
        return {alias.name.split(".")[0] for alias in node.names}
    if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
        return {node.module.split(".")[0]}
    return set()


def _collect(tree):
    """Parcourt l'arbre et renvoie (imports triés, fonctions, classes)."""
    imports, functions, classes = set(), [], []
    for node in ast.walk(tree):
        imports |= _imported_modules(node)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(node.name)
        elif isinstance(node, ast.ClassDef):
            classes.append(node.name)
    return sorted(imports), functions, classes


def parse_code(code: str) -> ParseResult:
    """Analyse le code avec `ast` et renvoie un `ParseResult`.

    Une entrée vide donne le statut "empty", une erreur de syntaxe donne
    "syntax_error" avec le numéro de ligne, sinon le statut est "ok" avec les
    imports (noms de modules de premier niveau), fonctions et classes trouvés.
    """
    if code is None or not code.strip():
        return ParseResult(status="empty", error_message="Entrée vide")
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return ParseResult(status="syntax_error", error_line=exc.lineno,
                           error_message=exc.msg)
    except (ValueError, RecursionError) as exc:
        return ParseResult(status="syntax_error", error_message=str(exc))
    imports, functions, classes = _collect(tree)
    return ParseResult(status="ok", imports=imports, functions=functions,
                       classes=classes)