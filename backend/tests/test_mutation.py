import json
import shutil

import pytest
from hypothesis import given
from hypothesis import strategies as st

from backend.modules import mutation
from backend.modules.mutation import MARKER, classify, parse_results, run_mutation
from backend.modules.sandbox_runner import SandboxResult
from backend.schemas import ModuleStatus

CODE = "def add(a, b):\n    return a + b\n"
TESTS = "from solution import add\n\n\ndef test_add():\n    assert add(1, 2) == 3\n"


def ran(exit_code=0, timeout=False, stdout="", stderr=""):
    return SandboxResult(stdout, stderr, exit_code, timeout)


def mutmut_output(codes):
    return "bruit\n" + MARKER + json.dumps(codes) + "\n"


class FakeSandbox:
    """Remplace la sandbox : enregistre les appels et renvoie un résultat fixe."""

    def __init__(self, result):
        self.result, self.calls = result, []

    def __call__(self, cmd, files, timeout_sec=30):
        self.calls.append((cmd, files, timeout_sec))
        return self.result


def passing(code, test_code):
    return ran(0)


def failing(code, test_code):
    return ran(1)


def run(codes, **kw):
    sandbox = FakeSandbox(ran(0, stdout=mutmut_output(codes)))
    return run_mutation(CODE, TESTS, sandbox=sandbox, check_tests=passing, **kw), sandbox


def test_classification_of_mutmut_exit_codes():
    assert classify(1) == "killed" and classify(3) == "killed"
    assert classify(36) == "killed" and classify(37) == "killed"
    assert classify(0) == "survived" and classify(35) == "survived"
    assert classify(5) == "no_tests" and classify(33) == "no_tests"
    assert classify(None) == "ignored" and classify(34) == "ignored"


def test_parse_results_reads_the_marker_line():
    assert parse_results(mutmut_output({"a": 1, "b": 0})) == {"a": 1, "b": 0}


def test_parse_results_without_marker_gives_none():
    assert parse_results("rien ici\n") is None


def test_score_is_killed_over_total():
    r, _ = run({"m1": 1, "m2": 1, "m3": 0, "m4": 0})
    assert r.status == ModuleStatus.OK
    assert r.metrics["mutants_total"] == 4 and r.metrics["mutants_killed"] == 2
    assert r.metrics["mutation_score"] == 50.0


def test_every_survivor_gets_an_evidence():
    r, _ = run({"m1": 1, "m2": 0, "m3": 35})
    assert [e.input for e in r.evidences] == ["m2", "m3"]
    assert all(e.type == "surviving_mutant" and e.command for e in r.evidences)


def test_mutants_without_tests_are_not_killed():
    r, _ = run({"m1": 1, "m2": 5})
    assert r.metrics["mutants_no_tests"] == 1 and r.metrics["mutation_score"] == 50.0


def test_not_checked_and_skipped_mutants_are_left_out():
    r, _ = run({"m1": 1, "m2": None, "m3": 34})
    assert r.metrics["mutants_total"] == 1 and r.metrics["mutation_score"] == 100.0


def test_evidences_are_capped():
    r, _ = run({f"m{i}": 0 for i in range(50)})
    assert len(r.evidences) == mutation.MAX_EVIDENCES and r.metrics["mutants_survived"] == 50


def test_no_mutant_is_not_evaluated():
    r, _ = run({})
    assert r.status == ModuleStatus.NOT_EVALUATED and r.metrics == {}


def test_empty_tests_are_not_evaluated_and_nothing_runs():
    sandbox = FakeSandbox(ran(0))
    r = run_mutation(CODE, "  \n", sandbox=sandbox, check_tests=passing)
    assert r.status == ModuleStatus.NOT_EVALUATED and sandbox.calls == []


def test_failing_tests_are_not_evaluated_never_zero():
    sandbox = FakeSandbox(ran(0))
    r = run_mutation(CODE, TESTS, sandbox=sandbox, check_tests=failing)
    assert r.status == ModuleStatus.NOT_EVALUATED
    assert "mutation_score" not in r.metrics and sandbox.calls == []


def test_timeout_of_the_first_test_run_is_not_evaluated():
    r = run_mutation(CODE, TESTS, sandbox=FakeSandbox(ran(0)),
                     check_tests=lambda c, t: ran(-1, timeout=True))
    assert r.status == ModuleStatus.NOT_EVALUATED


def test_sandbox_timeout_is_a_failure():
    r = run_mutation(CODE, TESTS, sandbox=FakeSandbox(ran(-1, timeout=True)),
                     check_tests=passing)
    assert r.status == ModuleStatus.FAILED and "Délai" in r.error


def test_missing_result_is_a_failure():
    r = run_mutation(CODE, TESTS, sandbox=FakeSandbox(ran(0, stdout="rien")),
                     check_tests=passing)
    assert r.status == ModuleStatus.FAILED


def test_exception_is_a_failure_not_a_crash():
    def boom(*args, **kwargs):
        raise RuntimeError("docker absent")

    r = run_mutation(CODE, TESTS, sandbox=boom, check_tests=passing)
    assert r.status == ModuleStatus.FAILED and "docker absent" in r.error


def test_code_and_tests_are_sent_to_the_sandbox_with_a_long_timeout():
    _, sandbox = run({"m1": 1})
    cmd, files, timeout = sandbox.calls[0]
    assert files == {mutation.CODE_FILE: CODE, mutation.TEST_FILE: TESTS}
    assert cmd[:2] == ["sh", "-c"] and timeout == mutation.MUTATION_TIMEOUT


codes_strategy = st.dictionaries(
    st.text(min_size=1, max_size=8),
    st.sampled_from([0, 1, 3, 5, 33, 34, 35, 36, 37, None, -11, 99]))


@given(codes_strategy)
def test_counts_add_up_and_score_stays_in_range(codes):
    r = mutation._result_from(codes)
    if r.status == ModuleStatus.NOT_EVALUATED:
        assert r.metrics == {}
        return
    m = r.metrics
    assert m["mutants_total"] == m["mutants_killed"] + m["mutants_survived"] + m["mutants_no_tests"]
    assert 0.0 <= m["mutation_score"] <= 100.0


@pytest.mark.skipif(shutil.which("docker") is None, reason="Docker requis")
def test_real_sandbox_run_on_a_small_module():
    """Test d'intégration : nécessite Docker et l'image cld-sandbox avec mutmut."""
    code = ("def add(a, b):\n    return a + b\n\n\n"
            "def is_adult(age):\n    if age >= 18:\n        return True\n    return False\n")
    tests = ("from solution import add, is_adult\n\n\ndef test_add():\n"
             "    assert add(1, 2) == 3\n\n\ndef test_adult():\n    assert is_adult(30)\n")
    r = run_mutation(code, tests)
    assert r.status == ModuleStatus.OK, r.error
    assert r.metrics["mutants_total"] == 5 and r.metrics["mutation_score"] == 40.0