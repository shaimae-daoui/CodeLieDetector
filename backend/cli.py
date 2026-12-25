"""Interface en ligne de commande de CodeLieDetector (BF10)."""
import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from backend.pipeline import run_pipeline
from backend.schemas import Severity
from backend.scoring import compute_score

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


def _load_inputs(args):
    """Lit le code et les tests. Renvoie (code, test_code, message d'erreur)."""
    code, error = _read_python_file(Path(args.file), "le fichier")
    if error:
        return None, None, error
    if not code.strip():
        return None, None, "Entrée refusée : le fichier est vide."
    test_code = ""
    if args.tests:
        test_code, error = _read_python_file(Path(args.tests), "le fichier de tests")
        if error:
            return None, None, error
    return code, test_code, None


def _parse_overrides(items):
    """Transforme les options IMPORT=PAQUET. Renvoie (dict, message d'erreur)."""
    overrides = {}
    for item in items:
        name, _, package = item.partition("=")
        if not name or not package:
            return None, f"Option --package invalide : « {item} » (format IMPORT=PAQUET)."
        overrides[name] = package
    return overrides, None


def _print_parsed(parsed):
    """Affiche le résultat de l'analyse syntaxique."""
    if parsed.status == "syntax_error":
        where = f" à la ligne {parsed.error_line}" if parsed.error_line else ""
        print(f"Erreur de syntaxe{where} : {parsed.error_message}")
        return
    print(f"Imports : {', '.join(parsed.imports) or 'aucun'}")
    print(f"Fonctions : {', '.join(parsed.functions) or 'aucune'}")
    print(f"Classes : {', '.join(parsed.classes) or 'aucune'}")


def _print_evidence(e):
    """Affiche une preuve avec ses champs renseignés."""
    print(f"  [{e.severity.value}] {e.type} - {e.input}")
    fields = (("Attendu", e.expected), ("Obtenu", e.actual),
              ("Reproduire", e.command), ("Correctif", e.fix))
    for label, value in fields:
        if value:
            print(f"    {label:<11}: {value}")


def _print_module(m):
    """Affiche le résultat d'un module et ses preuves."""
    print(f"\nModule {m.module} : {m.status.value}")
    if m.error:
        print(f"  {m.error}")
    for e in m.evidences:
        _print_evidence(e)


def _num(value):
    """Nombre à une décimale, avec la virgule française."""
    return f"{value:.1f}".replace(".", ",")


def _print_criterion(c):
    """Affiche la ligne d'un critère McCall."""
    note = "non évalué" if c.score is None else _num(c.score)
    print(f"  {c.label:<15} poids {c.weight:>3}   note {note:>10}   "
          f"vérifié {round(c.verified * 100):>3} %")


def _print_score(score):
    """Affiche le Trust Score, la couverture, le plafond, les alertes et le détail."""
    print("\nScore")
    if score.trust_score is None:
        print("  Trust Score : Insufficient evidence")
    else:
        print(f"  Trust Score : {_num(score.trust_score)} / 100")
    print(f"  Verification Coverage : {_num(score.coverage)} %")
    if score.capped:
        print(f"  Plafond de 30 appliqué : {score.cap_reason}")
    for alert in score.alerts:
        print(f"  Alerte : {alert}")
    for c in score.criteria:
        _print_criterion(c)


def _print_report(path, parsed, modules, score=None):
    print(f"Fichier : {path}")
    _print_parsed(parsed)
    for m in modules:
        _print_module(m)
    if score is not None:
        _print_score(score)


def _exit_code(parsed, modules):
    """Code de sortie : 2 erreur de syntaxe, 3 preuve critique, 0 sinon."""
    if parsed.status == "syntax_error":
        return EXIT_SYNTAX
    if any(e.severity == Severity.CRITICAL for m in modules for e in m.evidences):
        return EXIT_CRITICAL
    return EXIT_OK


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
    """Point d'entrée de la ligne de commande ; renvoie le code de sortie
    (0 ok, 1 refus, 2 erreur de syntaxe, 3 preuve critique)."""
    args = _build_parser().parse_args(argv)

    code, test_code, error = _load_inputs(args)
    if error:
        print(error)
        return EXIT_REFUSED
    overrides, error = _parse_overrides(args.package)
    if error:
        print(error)
        return EXIT_REFUSED

    parsed, modules = run_pipeline(code, test_code, overrides)
    score = compute_score(modules)

    if args.json:
        print(json.dumps({"parser": asdict(parsed),
                          "modules": [m.model_dump(mode="json") for m in modules],
                          "score": score.model_dump(mode="json")},
                         indent=2, ensure_ascii=False))
    else:
        _print_report(Path(args.file), parsed, modules, score)
    return _exit_code(parsed, modules)


if __name__ == "__main__":
    sys.exit(main())