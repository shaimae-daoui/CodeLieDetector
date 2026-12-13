"""Schema JSON commun entre les modules : preuves (Evidence) et resultats (ModuleResult) (BNF08)."""
from enum import Enum

from pydantic import BaseModel


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class EvidenceStatus(str, Enum):
    OPEN = "OPEN"
    REPRODUCED = "REPRODUCED"
    FIXED = "FIXED"
    UNVERIFIED = "UNVERIFIED"


class ModuleStatus(str, Enum):
    OK = "OK"
    FAILED = "FAILED"
    NOT_EVALUATED = "NOT_EVALUATED"


class Evidence(BaseModel):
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
    module: str
    status: ModuleStatus
    evidences: list[Evidence] = []
    metrics: dict[str, float] = {}
    error: str | None = None

