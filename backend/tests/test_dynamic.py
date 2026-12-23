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


def test_metrics_count_tests_and_properties():
    r = run_dynamic_tests(GOOD, TESTS + "\n" + PROP)
    m = r.metrics
    assert (m["tests_total"], m["tests_passed"]) == (2, 2)
    assert (m["properties_total"], m["properties_passed"]) == (1, 1)


def test_metrics_with_failures():
    r = run_dynamic_tests(BAD, TESTS + "\n" + PROP)
    m = r.metrics
    assert (m["tests_total"], m["tests_passed"]) == (2, 0)
    assert (m["properties_total"], m["properties_passed"]) == (1, 0)


def test_property_detection():
    from backend.modules.dynamic_tests import _property_tests
    code = ("import hypothesis\n@hypothesis.given(1)\ndef test_a(): pass\n"
            "@given\ndef test_b(): pass\ndef test_c(): pass\n")
    assert _property_tests(code) == {"test_a", "test_b"}
    assert _property_tests("def f(:") == set()
