"""Execution des tests pytest et Hypothesis dans la sandbox et conversion des echecs en preuves (BF05, BF07)."""
from backend.modules.pytest_runner import run_pytest
from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity

CMD = "python -m pytest -q --hypothesis-seed=0 test_user.py"


def _failing_input(out):
    lines = out.splitlines()
    for i, line in enumerate(lines):
        if "Failing test case" in line or "Falsifying example" in line:
            return "\n".join(x.strip(" |") for x in lines[i:i + 6])
    return None


def run_dynamic_tests(code, test_code):
    """Execute les tests fournis dans la sandbox ; NOT_EVALUATED si aucun test, une preuve par echec (BF05, BF07)."""
    if not test_code.strip():
        return ModuleResult(module="tests", status=ModuleStatus.NOT_EVALUATED,
                            error="Aucun test fourni")
    try:
        r = run_pytest(code, test_code)
    except Exception as e:
        return ModuleResult(module="tests", status=ModuleStatus.FAILED, error=str(e))
    if r.timeout:
        return ModuleResult(module="tests", status=ModuleStatus.FAILED,
                            error="Delai depasse (30 s)")
    if r.exit_code == 0:
        return ModuleResult(module="tests", status=ModuleStatus.OK)
    kind = "test_failure" if r.exit_code == 1 else "test_error"
    tail = "\n".join(r.stdout.strip().splitlines()[-5:]) or r.stderr[-300:]
    ev = Evidence(type=kind, severity=Severity.HIGH, input=_failing_input(r.stdout),
                  actual=tail, command=CMD)
    return ModuleResult(module="tests", status=ModuleStatus.OK, evidences=[ev])


