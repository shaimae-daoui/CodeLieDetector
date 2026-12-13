"""Détection et vérification des dépendances (BF03)."""
import sys
from collections.abc import Callable, Iterable

import requests

from backend.schemas import (
    Evidence,
    EvidenceStatus,
    ModuleResult,
    ModuleStatus,
    Severity,
)

PYPI_URL = "https://pypi.org/pypi/{name}/json"

# Nom d'import -> nom du paquet sur PyPI quand ils sont différents.
IMPORT_TO_PACKAGE = {
    "PIL": "Pillow",
    "sklearn": "scikit-learn",
    "skimage": "scikit-image",
    "yaml": "PyYAML",
    "bs4": "beautifulsoup4",
    "dateutil": "python-dateutil",
    "dotenv": "python-dotenv",
    "jwt": "PyJWT",
    "docx": "python-docx",
    "git": "GitPython",
    "attr": "attrs",
    "serial": "pyserial",
}

# Noms d'import qui peuvent correspondre à plusieurs paquets.
AMBIGUOUS = {
    "cv2": ["opencv-python", "opencv-python-headless", "opencv-contrib-python"],
}


def pypi_exists(name: str, timeout: float = 5.0) -> bool | None:
    """Interroge PyPI : True si le paquet existe, False sinon, None si inconnu."""
    try:
        response = requests.get(PYPI_URL.format(name=name), timeout=timeout)
    except requests.RequestException:
        return None
    if response.status_code == 200:
        return True
    if response.status_code == 404:
        return False
    return None


def resolve_package(import_name: str,
                    overrides: dict[str, str] | None = None) -> str:
    """Renvoie le nom du paquet PyPI qui correspond à un nom d'import.

    Un choix de l'utilisateur dans `overrides` (CU3) a la priorité, puis la
    table IMPORT_TO_PACKAGE ; sinon le nom d'import est utilisé tel quel.
    """
    if overrides and import_name in overrides:
        return overrides[import_name]
    return IMPORT_TO_PACKAGE.get(import_name, import_name)


def _ambiguous_evidence(name):
    options = ", ".join(AMBIGUOUS[name])
    return Evidence(
        type="AMBIGUOUS_PACKAGE", severity=Severity.MEDIUM,
        input=f"import {name}",
        expected="Un seul paquet PyPI correspond à cet import",
        actual=f"Plusieurs paquets possibles : {options}",
        fix="Préciser le paquet voulu (CU3)",
        status=EvidenceStatus.UNVERIFIED)


def _missing_evidence(name, package):
    return Evidence(
        type="NONEXISTENT_DEPENDENCY", severity=Severity.CRITICAL,
        input=f"import {name}",
        expected=f"Le paquet « {package} » existe sur PyPI",
        actual=f"Le paquet « {package} » est introuvable sur PyPI",
        command=f"pip index versions {package}",
        fix="Vérifier le nom ou supprimer cette dépendance inventée",
        status=EvidenceStatus.OPEN)


def _unverified_evidence(name, package):
    return Evidence(
        type="UNVERIFIED_DEPENDENCY", severity=Severity.LOW,
        input=f"import {name}",
        expected=f"Le paquet « {package} » est vérifié sur PyPI",
        actual="PyPI n'a pas pu être joint : dépendance non vérifiée",
        status=EvidenceStatus.UNVERIFIED)


def _check_one(name, overrides, exists):
    """Vérifie un import. Renvoie (issue, preuve ou None).

    L'issue vaut "ambiguous", "verified", "missing" ou "unverified".
    """
    if name in AMBIGUOUS and name not in overrides:
        return "ambiguous", _ambiguous_evidence(name)
    package = resolve_package(name, overrides)
    found = exists(package)
    if found is True:
        return "verified", None
    if found is False:
        return "missing", _missing_evidence(name, package)
    return "unverified", _unverified_evidence(name, package)


def check_dependencies(
    imports: Iterable[str],
    overrides: dict[str, str] | None = None,
    exists: Callable[[str], bool | None] = pypi_exists,
) -> ModuleResult:
    """Vérifie sur PyPI les dépendances tierces d'un code et renvoie un `ModuleResult`.

    Les modules de la bibliothèque standard sont ignorés. Un paquet inexistant
    donne une preuve CRITICAL, un nom ambigu ou impossible à vérifier donne une
    preuve UNVERIFIED. Si PyPI est inaccessible pour tous les paquets, le
    module vaut NOT_EVALUATED. `exists` peut être remplacé dans les tests.
    """
    overrides = overrides or {}
    names = sorted({i for i in imports if i not in sys.stdlib_module_names})

    counts = {"ambiguous": 0, "verified": 0, "missing": 0, "unverified": 0}
    evidences = []
    for name in names:
        outcome, evidence = _check_one(name, overrides, exists)
        counts[outcome] += 1
        if evidence is not None:
            evidences.append(evidence)

    checked = counts["verified"] + counts["missing"] + counts["unverified"]
    metrics = {
        "imports_checked": float(checked),
        "imports_verified": float(counts["verified"]),
        "imports_unverified": float(counts["unverified"]),
        "imports_ambiguous": float(counts["ambiguous"]),
    }
    if checked > 0 and counts["unverified"] == checked:
        return ModuleResult(module="dependencies",
                            status=ModuleStatus.NOT_EVALUATED,
                            evidences=evidences, metrics=metrics,
                            error="PyPI inaccessible : aucune dépendance vérifiée")
    return ModuleResult(module="dependencies", status=ModuleStatus.OK,
                        evidences=evidences, metrics=metrics)