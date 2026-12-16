from backend.modules.dynamic_tests import run_dynamic_tests

GOOD = "def add(a, b):\n    return a + b\n"
BAD = "def add(a, b):\n    return a - b\n"
TESTS = "from solution import add\n\ndef test_add():\n    assert add(1, 2) == 3\n"
PROP = (
    "from hypothesis import given, strategies as st\n"
    "from solution import add\n\n"
    "@given(st.integers(), st.integers())\n"
    "def test_comm(a, b):\n    assert add(a, b) == add(b, a)\n"
)
CRASH = "def add(a, b):\n    return 1 / a + b\n"


def test_no_tests_not_evaluated():
    r = run_dynamic_tests(GOOD, "")
    assert r.status == "NOT_EVALUATED" and r.evidences == []


def test_passing():
    r = run_dynamic_tests(GOOD, TESTS)
    assert r.status == "OK" and r.evidences == []


def test_failing():
    r = run_dynamic_tests(BAD, TESTS)
    assert r.evidences[0].type == "test_failure"


def test_hypothesis_input_kept():
    r = run_dynamic_tests(CRASH, PROP)
    assert r.evidences[0].input is not None


def test_reproducible_failing_input():
    a = run_dynamic_tests(CRASH, PROP)
    b = run_dynamic_tests(CRASH, PROP)
    assert a.evidences[0].input == b.evidences[0].input
    assert "--hypothesis-seed=0" in a.evidences[0].command
