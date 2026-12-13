from backend.modules.pytest_runner import run_pytest
from backend.modules.sandbox_runner import run_in_sandbox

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


def test_pass():
    r = run_pytest(GOOD, TESTS)
    assert r.exit_code == 0


def test_fail():
    r = run_pytest(BAD, TESTS)
    assert r.exit_code == 1 and "assert" in r.stdout


def test_hypothesis_crash_gives_input():
    r = run_pytest(CRASH, PROP)
    assert r.exit_code == 1 and ("Failing test case" in r.stdout or "Falsifying example" in r.stdout)


def test_memory_limit():
    r = run_in_sandbox(["python", "a.py"], {"a.py": "x = b'a' * (400*1024*1024)"})
    assert r.exit_code != 0

