"""Tests de mutation avec mutmut dans la sandbox (BF06).

Le module vérifie d'abord que les tests fournis réussissent sur le code
d'origine. Sans test qui réussit, il renvoie NOT_EVALUATED, jamais un score de 0.
Il lance ensuite mutmut dans le conteneur et renvoie le nombre de mutants
tués, survivants et sans test, avec une preuve par mutant survivant.
"""
import json

from backend.modules.pytest_runner import run_pytest
from backend.modules.sandbox_runner import run_in_sandbox
from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity

CODE_FILE = "solution.py"        # nom du fichier de code dans la sandbox (à aligner sur pytest_runner)
TEST_FILE = "test_user.py"       # nom du fichier de tests dans la sandbox
MUTATION_TIMEOUT = 120           # secondes pour l'ensemble des mutants
MARKER = "MUTMUT_RESULT="
MAX_EVIDENCES = 20               # nombre maximal de mutants survivants détaillés

# Codes de sortie de mutmut 3.10 (voir mutmut/stats.py)
KILLED = {1, 3, 36, 37, 24, -24, 152, 255, -11, -9}   # tests en échec, délai, type, plantage
NO_TESTS = {5, 33}                                    # aucun test ne couvre la fonction
IGNORED = {None, 2, 34}                               # non testé, interrompu, ignoré

_PRINT_RESULT = (
    "import glob, json; d = {}\n"
    "for f in glob.glob('mutants/**/*.meta', recursive=True):\n"
    "    d.update(json.load(open(f))['exit_code_by_key'])\n"
    f"print('{MARKER}' + json.dumps(d))"
)
SCRIPT = (
    "cp -r /work /tmp/p && cd /tmp/p && "
    f"printf '[mutmut]\\nsource_paths={CODE_FILE}\\n"
    "pytest_add_cli_args=--hypothesis-seed=0\\n' > setup.cfg && "
    "(mutmut run > /dev/null 2>&1; true) && "
    f"python -c \"{_PRINT_RESULT}\""
)


def classify(exit_code):
    """Renvoie "killed", "survived", "no_tests" ou "ignored" pour un code de mutmut."""
    if exit_code in KILLED:
        return "killed"
    if exit_code in NO_TESTS:
        return "no_tests"
    if exit_code in IGNORED:
        return "ignored"
    return "survived"      # 0 (survivant), 35 (suspect) et codes inconnus


def parse_results(stdout):
    """Extrait le dictionnaire {mutant: code de sortie} de la sortie du conteneur."""
    for line in reversed(stdout.splitlines()):
        if line.startswith(MARKER):
            return json.loads(line[len(MARKER):])
    return None


def _survivor_evidence(key):
    return Evidence(
        type="surviving_mutant", severity=Severity.LOW, input=key,
        expected="Au moins un test échoue quand le code est modifié",
        actual="Aucun test n'a détecté ce mutant",
        command="mutmut run && mutmut show " + key,
        fix="Ajouter un test qui distingue le comportement d'origine du mutant")


def _summary(codes):
    groups = {"killed": [], "survived": [], "no_tests": []}
    for key, code in sorted(codes.items()):
        kind = classify(code)
        if kind != "ignored":
            groups[kind].append(key)
    return groups


def _result_from(codes):
    groups = _summary(codes)
    killed, survived, no_tests = (len(groups[k]) for k in ("killed", "survived", "no_tests"))
    total = killed + survived + no_tests
    if total == 0:
        return ModuleResult(module="mutation", status=ModuleStatus.NOT_EVALUATED,
                            error="Aucun mutant généré")
    metrics = {
        "mutants_total": float(total), "mutants_killed": float(killed),
        "mutants_survived": float(survived), "mutants_no_tests": float(no_tests),
        "mutation_score": round(100.0 * killed / total, 1),
    }
    weak = groups["survived"] + groups["no_tests"]
    evidences = [_survivor_evidence(k) for k in weak[:MAX_EVIDENCES]]
    return ModuleResult(module="mutation", status=ModuleStatus.OK,
                        evidences=evidences, metrics=metrics)


def _not_evaluated(reason):
    return ModuleResult(module="mutation", status=ModuleStatus.NOT_EVALUATED, error=reason)


def run_mutation(code, test_code, sandbox=run_in_sandbox, check_tests=run_pytest):
    """Mesure la qualité des tests par mutation et renvoie un `ModuleResult`.

    NOT_EVALUATED si aucun test n'est fourni ou si les tests échouent sur le
    code d'origine (jamais un score de 0). `sandbox` et `check_tests` peuvent
    être remplacés dans les tests.
    """
    if not test_code.strip():
        return _not_evaluated("Aucun test fourni")
    try:
        first = check_tests(code, test_code)
        if first.timeout or first.exit_code != 0:
            return _not_evaluated("Aucun test ne réussit : la mutation n'est pas évaluée")
        run = sandbox(["sh", "-c", SCRIPT], {CODE_FILE: code, TEST_FILE: test_code},
                      timeout_sec=MUTATION_TIMEOUT)
        if run.timeout:
            return ModuleResult(module="mutation", status=ModuleStatus.FAILED,
                                error=f"Délai dépassé ({MUTATION_TIMEOUT} s)")
        codes = parse_results(run.stdout)
        if codes is None:
            return ModuleResult(module="mutation", status=ModuleStatus.FAILED,
                                error="mutmut n'a renvoyé aucun résultat : " + run.stderr[-200:])
        return _result_from(codes)
    except Exception as e:
        return ModuleResult(module="mutation", status=ModuleStatus.FAILED, error=str(e))