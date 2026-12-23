"""Analyse statique : syntaxe (ast), complexite et Halstead (radon), qualite (ruff), securite (bandit) (BF02, BF04)."""
import ast
import json
import os
import subprocess
import sys
import tempfile

from radon.complexity import cc_visit
from radon.metrics import h_visit

from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity

MCCABE_LIMIT = 10
BANDIT_SEV = {"LOW": Severity.LOW, "MEDIUM": Severity.MEDIUM, "HIGH": Severity.HIGH}


def _bandit_severity(result):
    """Severite d'une alerte bandit : HIGH avec une confiance HIGH devient CRITICAL (plafond du score)."""
    severity = BANDIT_SEV.get(result.get("issue_severity"), Severity.LOW)
    if severity == Severity.HIGH and result.get("issue_confidence") == "HIGH":
        return Severity.CRITICAL
    return severity


def _tool(args, cwd):
    p = subprocess.run([sys.executable, "-m"] + args, check=False, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=cwd, timeout=20)
    return json.loads(p.stdout or "[]")


def analyze_static(code):
    """Analyse le code (ast, radon, ruff, bandit) et retourne les preuves et les metriques McCabe et Halstead."""
    try:
        ast.parse(code)
    except SyntaxError as e:
        ev = Evidence(line=e.lineno, type="syntax_error", severity=Severity.HIGH,
                      actual=str(e.msg), command="python -m ast a.py")
        return ModuleResult(module="static", status=ModuleStatus.OK, evidences=[ev])

    evidences, metrics = [], {}
    try:
        blocks = cc_visit(code)
        metrics["mccabe_max"] = float(max((b.complexity for b in blocks), default=0))
        metrics["halstead_volume"] = round(float(h_visit(code).total.volume), 1)
        for b in blocks:
            if b.complexity > MCCABE_LIMIT:
                evidences.append(Evidence(line=b.lineno, type="radon:complexity",
                                          severity=Severity.MEDIUM,
                                          actual=f"{b.name}: {b.complexity}",
                                          expected=f"<= {MCCABE_LIMIT}",
                                          command="radon cc a.py"))
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.py"), "w", encoding="utf-8") as f:
                f.write(code)
            for r in _tool(["ruff", "check", "--isolated", "--no-cache",
                            "--output-format", "json", "a.py"], d):
                sev = Severity.MEDIUM if r["code"].startswith(("F", "E9")) else Severity.LOW
                evidences.append(Evidence(line=r["location"]["row"], type="ruff:" + r["code"],
                                          severity=sev, actual=r["message"],
                                          command="ruff check a.py"))
            for r in (_tool(["bandit", "-f", "json", "-q", "a.py"], d) or {}).get("results", []):
                evidences.append(Evidence(line=r["line_number"], type="bandit:" + r["test_id"],
                                          severity=_bandit_severity(r),
                                          actual=r["issue_text"], command="bandit a.py"))
        return ModuleResult(module="static", status=ModuleStatus.OK,
                            evidences=evidences, metrics=metrics)
    except Exception as e:
        return ModuleResult(module="static", status=ModuleStatus.FAILED, error=str(e))


