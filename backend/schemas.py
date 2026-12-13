"""Schema JSON commun entre les modules : preuves (Evidence) et resultats (ModuleResult) (BNF08)."""
from enum import Enum

from pydantic import BaseModel


class Severity(str, Enum):
    """Severite d'une preuve, de LOW a CRITICAL."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class EvidenceStatus(str, Enum):
    """Statut d'une preuve : OPEN, REPRODUCED, FIXED ou UNVERIFIED."""
    OPEN = "OPEN"
    REPRODUCED = "REPRODUCED"
    FIXED = "FIXED"
    UNVERIFIED = "UNVERIFIED"


class ModuleStatus(str, Enum):
    """Statut d'un module : OK, FAILED ou NOT_EVALUATED."""
    OK = "OK"
    FAILED = "FAILED"
    NOT_EVALUATED = "NOT_EVALUATED"


class Evidence(BaseModel):
    """Preuve reproductible d'un defaut : ligne, type, severite, entree, attendu, obtenu, commande, correctif, statut."""
    line: int | None = None
    type: str
    severity: Severity
    input: str | None = None
    expected: str | None = None
    actual: str | None = None
    command: str | None = None
    fix: str | None = None
    status: EvidenceStatus = EvidenceStatus.OPEN


class ModuleResult(BaseModel):
    """Resultat d'un module : statut, preuves, metriques et erreur eventuelle."""
    module: str
    status: ModuleStatus
    evidences: list[Evidence] = []
    metrics: dict[str, float] = {}
    error: str | None = None

