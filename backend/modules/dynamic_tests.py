"""Execution des tests pytest et Hypothesis dans la sandbox et conversion des echecs en preuves (BF05, BF07)."""
import ast
import re

from backend.modules.pytest_runner import run_pytest
from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity

CMD = "python -m pytest -v --hypothesis-seed=0 test_user.py"
OUTCOME = re.compile(r"^test_user\.py::(\S+)\s+(PASSED|FAILED|ERROR)\b", re.MULTILINE)


def _failing_input(out):
    lines = out.splitlines()
    for i, line in enumerate(lines):
        if "Failing test case" in line or "Falsifying example" in line:
            return "\n".join(x.strip(" |") for x in lines[i:i + 6])
    return None


def _property_tests(test_code):
    """Retourne les noms des fonctions de test decorees par given (Hypothesis)."""
    try:
        tree = ast.parse(test_code)
    except SyntaxError:
        return set()
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for d in node.decorator_list:
                target = d.func if isinstance(d, ast.Call) else d
                name = target.attr if isinstance(target, ast.Attribute) else getattr(target, "id", "")
                if name == "given":
                    names.add(node.name)
    return names


def _test_metrics(stdout, test_code):
    """Compte les tests et les proprietes Hypothesis (les proprietes comptent aussi dans les tests)."""
    props = _property_tests(test_code)
    counts = {"tests_total": 0, "tests_passed": 0,
              "properties_total": 0, "properties_passed": 0}
    for name, outcome in OUTCOME.findall(stdout):
        kinds = ["tests"]
        if name.split("[")[0] in props:
            kinds.append("properties")
        for kind in kinds:
            counts[kind + "_total"] += 1
            if outcome == "PASSED":
                counts[kind + "_passed"] += 1
    return {k: float(v) for k, v in counts.items()}


def run_dynamic_tests(code, test_code):
    """Execute les tests fournis dans la sandbox ; NOT_EVALUATED si aucun test, une preuve par echec (BF05, BF07).

    Les metriques tests_total, tests_passed, properties_total et properties_passed alimentent le score (BF08).
    """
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
    metrics = _test_metrics(r.stdout, test_code)
    if r.exit_code == 0:
        return ModuleResult(module="tests", status=ModuleStatus.OK, metrics=metrics)
    kind = "test_failure" if r.exit_code == 1 else "test_error"
    tail = "\n".join(r.stdout.strip().splitlines()[-5:]) or r.stderr[-300:]
    ev = Evidence(type=kind, severity=Severity.HIGH, input=_failing_input(r.stdout),
                  actual=tail, command=CMD)
    return ModuleResult(module="tests", status=ModuleStatus.OK, evidences=[ev],
                        metrics=metrics)
