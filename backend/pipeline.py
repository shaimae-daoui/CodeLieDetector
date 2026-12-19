"""Point d entree commun de l analyse, partage par l API, la CLI et l interface web (BF10)."""
from backend.modules.dependencies import check_dependencies
from backend.modules.dynamic_tests import run_dynamic_tests
from backend.modules.mutation import run_mutation
from backend.modules.parser import parse_code
from backend.modules.static_analyzer import analyze_static
from backend.schemas import ModuleResult, ModuleStatus


def _safe(name, fn, *args):
    try:
        return fn(*args)
    except Exception as e:
        return ModuleResult(module=name, status=ModuleStatus.FAILED, error=str(e))


def _not_evaluated(name, reason):
    return ModuleResult(module=name, status=ModuleStatus.NOT_EVALUATED, error=reason)


def run_pipeline(code, test_code="", overrides=None, with_mutation=False):
    """Point d'entree commun a l'API, a la CLI et a l'interface web."""
    parsed = parse_code(code)
    results = [_safe("static", analyze_static, code)]
    if parsed.status == "syntax_error":
        reason = "Erreur de syntaxe ligne " + str(parsed.error_line)
        results.append(_not_evaluated("dependencies", reason))
        results.append(_not_evaluated("tests", reason))
        if with_mutation:
            results.append(_not_evaluated("mutation", reason))
    else:
        results.append(_safe("dependencies", check_dependencies, parsed.imports, overrides or {}))
        results.append(_safe("tests", run_dynamic_tests, code, test_code))
        if with_mutation:
            results.append(_safe("mutation", run_mutation, code, test_code))
    return parsed, results

