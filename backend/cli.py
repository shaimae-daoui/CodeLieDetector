"""Interface en ligne de commande de CodeLieDetector (BF10)."""
import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from backend.modules import dependencies as deps
from backend.modules.parser import parse_code
from backend.schemas import ModuleResult, ModuleStatus, Severity

EXIT_OK = 0
EXIT_REFUSED = 1       # entrée vide, introuvable ou non Python
EXIT_SYNTAX = 2        # erreur de syntaxe
EXIT_CRITICAL = 3      # dépendance inexistante ou faille critique


def analyze(code, overrides=None, exists=None):
    """Lance le parseur puis, si possible, la vérification des dépendances."""
    parsed = parse_code(code)
    modules = []
    if parsed.status == "ok":
        kwargs = {} if exists is None else {"exists": exists}
        modules.append(deps.check_dependencies(parsed.imports, overrides, **kwargs))
    elif parsed.status == "syntax_error":
        modules.append(ModuleResult(
            module="dependencies", status=ModuleStatus.NOT_EVALUATED,
            error="Erreur de syntaxe : modules dépendants non évalués"))
    return parsed, modules


def _print_report(path, parsed, modules):
    print(f"Fichier : {path}")
    if parsed.status == "empty":
        print("Entrée refusée : le fichier est vide.")
        return
    if parsed.status == "syntax_error":
        where = f" à la ligne {parsed.error_line}" if parsed.error_line else ""
        print(f"Erreur de syntaxe{where} : {parsed.error_message}")
    else:
        print(f"Imports : {', '.join(parsed.imports) or 'aucun'}")
        print(f"Fonctions : {', '.join(parsed.functions) or 'aucune'}")
        print(f"Classes : {', '.join(parsed.classes) or 'aucune'}")
    for m in modules:
        print(f"\nModule {m.module} : {m.status.value}")
        if m.error:
            print(f"  {m.error}")
        for e in m.evidences:
            print(f"  [{e.severity.value}] {e.type} - {e.input}")
            if e.expected:
                print(f"    Attendu    : {e.expected}")
            if e.actual:
                print(f"    Obtenu     : {e.actual}")
            if e.command:
                print(f"    Reproduire : {e.command}")
            if e.fix:
                print(f"    Correctif  : {e.fix}")


def _build_parser():
    p = argparse.ArgumentParser(prog="codeliedetector",
                                description="Analyse du code Python généré par IA.")
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("analyze", help="analyser un fichier Python")
    a.add_argument("file", help="fichier .py à analyser")
    a.add_argument("--package", action="append", default=[], metavar="IMPORT=PAQUET",
                   help="préciser un paquet ambigu, par exemple cv2=opencv-python")
    a.add_argument("--json", action="store_true", help="sortie au format JSON")
    return p


def main(argv=None, exists=None):
    args = _build_parser().parse_args(argv)
    path = Path(args.file)

    if path.suffix.lower() != ".py":
        print("Entrée refusée : le fichier n'est pas du Python (.py attendu).")
        return EXIT_REFUSED
    if not path.is_file():
        print(f"Entrée refusée : fichier introuvable ({path}).")
        return EXIT_REFUSED

    overrides = {}
    for item in args.package:
        name, _, package = item.partition("=")
        if not name or not package:
            print(f"Option --package invalide : « {item} » (format IMPORT=PAQUET).")
            return EXIT_REFUSED
        overrides[name] = package

    code = path.read_text(encoding="utf-8", errors="replace")
    parsed, modules = analyze(code, overrides, exists)

    if args.json:
        print(json.dumps({"parser": asdict(parsed),
                          "modules": [m.model_dump(mode="json") for m in modules]},
                         indent=2, ensure_ascii=False))
    else:
        _print_report(path, parsed, modules)

    if parsed.status == "empty":
        return EXIT_REFUSED
    if parsed.status == "syntax_error":
        return EXIT_SYNTAX
    if any(e.severity == Severity.CRITICAL for m in modules for e in m.evidences):
        return EXIT_CRITICAL
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())