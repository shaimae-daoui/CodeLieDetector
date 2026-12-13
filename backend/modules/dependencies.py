"""Détection et vérification des dépendances (BF03)."""
import sys
from typing import Callable, Dict, Iterable, Optional

import requests

from backend.schemas import (Evidence, EvidenceStatus, ModuleResult,
                             ModuleStatus, Severity)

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


def pypi_exists(name: str, timeout: float = 5.0) -> Optional[bool]:
    """True si le paquet existe, False s'il n'existe pas, None si inconnu."""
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
                    overrides: Optional[Dict[str, str]] = None) -> str:
    if overrides and import_name in overrides:
        return overrides[import_name]
    return IMPORT_TO_PACKAGE.get(import_name, import_name)


def check_dependencies(
    imports: Iterable[str],
    overrides: Optional[Dict[str, str]] = None,
    exists: Callable[[str], Optional[bool]] = pypi_exists,
) -> ModuleResult:
    overrides = overrides or {}
    third_party = sorted({i for i in imports if i not in sys.stdlib_module_names})

    evidences = []
    checked = verified = unverified = ambiguous = 0

    for name in third_party:
        if name in AMBIGUOUS and name not in overrides:
            ambiguous += 1
            options = ", ".join(AMBIGUOUS[name])
            evidences.append(Evidence(
                type="AMBIGUOUS_PACKAGE", severity=Severity.MEDIUM,
                input=f"import {name}",
                expected="Un seul paquet PyPI correspond à cet import",
                actual=f"Plusieurs paquets possibles : {options}",
                fix="Préciser le paquet voulu (CU3)",
                status=EvidenceStatus.UNVERIFIED))
            continue

        package = resolve_package(name, overrides)
        result = exists(package)
        checked += 1
        if result is True:
            verified += 1
        elif result is False:
            evidences.append(Evidence(
                type="NONEXISTENT_DEPENDENCY", severity=Severity.CRITICAL,
                input=f"import {name}",
                expected=f"Le paquet « {package} » existe sur PyPI",
                actual=f"Le paquet « {package} » est introuvable sur PyPI",
                command=f"pip index versions {package}",
                fix="Vérifier le nom ou supprimer cette dépendance inventée",
                status=EvidenceStatus.OPEN))
        else:
            unverified += 1
            evidences.append(Evidence(
                type="UNVERIFIED_DEPENDENCY", severity=Severity.LOW,
                input=f"import {name}",
                expected=f"Le paquet « {package} » est vérifié sur PyPI",
                actual="PyPI n'a pas pu être joint : dépendance non vérifiée",
                status=EvidenceStatus.UNVERIFIED))

    metrics = {
        "imports_checked": float(checked),
        "imports_verified": float(verified),
        "imports_unverified": float(unverified),
        "imports_ambiguous": float(ambiguous),
    }
    if checked > 0 and unverified == checked:
        return ModuleResult(module="dependencies",
                            status=ModuleStatus.NOT_EVALUATED,
                            evidences=evidences, metrics=metrics,
                            error="PyPI inaccessible : aucune dépendance vérifiée")
    return ModuleResult(module="dependencies", status=ModuleStatus.OK,
                        evidences=evidences, metrics=metrics)