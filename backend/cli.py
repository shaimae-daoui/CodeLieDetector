"""Interface en ligne de commande de CodeLieDetector (BF10)."""
import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from backend.pipeline import run_pipeline
from backend.schemas import Severity

EXIT_OK = 0
EXIT_REFUSED = 1       # entrée vide, introuvable ou non Python
EXIT_SYNTAX = 2        # erreur de syntaxe
EXIT_CRITICAL = 3      # dépendance inexistante ou faille critique


def _read_python_file(path, label):
    """Lit un fichier .py. Renvoie (texte, None) ou (None, message d'erreur)."""
    if path.suffix.lower() != ".py":
        return None, f"Entrée refusée : {label} n'est pas du Python (.py attendu)."
    if not path.is_file():
        return None, f"Entrée refusée : {label} introuvable ({path})."
    return path.read_text(encoding="utf-8", errors="replace"), None


def _print_report(path, parsed, modules):
    print(f"Fichier : {path}")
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
    a.add_argument("--tests", metavar="FICHIER",
                   help="fichier .py contenant les tests à exécuter dans la sandbox")
    a.add_argument("--package", action="append", default=[], metavar="IMPORT=PAQUET",
                   help="préciser un paquet ambigu, par exemple cv2=opencv-python")
    a.add_argument("--json", action="store_true", help="sortie au format JSON")
    return p


def main(argv=None):
    args = _build_parser().parse_args(argv)
    path = Path(args.file)

    code, error = _read_python_file(path, "le fichier")
    if error:
        print(error)
        return EXIT_REFUSED
    if not code.strip():
        print("Entrée refusée : le fichier est vide.")
        return EXIT_REFUSED

    test_code = ""
    if args.tests:
        test_code, error = _read_python_file(Path(args.tests), "le fichier de tests")
        if error:
            print(error)
            return EXIT_REFUSED

    overrides = {}
    for item in args.package:
        name, _, package = item.partition("=")
        if not name or not package:
            print(f"Option --package invalide : « {item} » (format IMPORT=PAQUET).")
            return EXIT_REFUSED
        overrides[name] = package

    parsed, modules = run_pipeline(code, test_code, overrides)

    if args.json:
        print(json.dumps({"parser": asdict(parsed),
                          "modules": [m.model_dump(mode="json") for m in modules]},
                         indent=2, ensure_ascii=False))
    else:
        _print_report(path, parsed, modules)

    if parsed.status == "syntax_error":
        return EXIT_SYNTAX
    if any(e.severity == Severity.CRITICAL for m in modules for e in m.evidences):
        return EXIT_CRITICAL
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())