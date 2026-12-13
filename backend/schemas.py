from enum import Enum
from typing import Optional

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
    line: Optional[int] = None
    type: str
    severity: Severity
    input: Optional[str] = None
    expected: Optional[str] = None
    actual: Optional[str] = None
    command: Optional[str] = None
    fix: Optional[str] = None
    status: EvidenceStatus = EvidenceStatus.OPEN


class ModuleResult(BaseModel):
    module: str
    status: ModuleStatus
    evidences: list[Evidence] = []
    metrics: dict[str, float] = {}
    error: Optional[str] = None
