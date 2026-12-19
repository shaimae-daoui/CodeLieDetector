import time

from backend.modules.static_analyzer import analyze_static


def types(res):
    return [e.type for e in res.evidences]


def test_syntax_error_line():
    r = analyze_static("x = 1\ndef f(:\n    pass\n")
    assert any(e.type == "syntax_error" and e.line == 2 for e in r.evidences)


def test_ruff_unused_import():
    r = analyze_static("import os\n")
    assert "ruff:F401" in types(r)


def test_bandit_eval():
    r = analyze_static("x = eval(input())\n")
    assert "bandit:B307" in types(r)


def test_metrics():
    r = analyze_static("def f(x):\n    return x\n")
    assert r.status == "OK" and "mccabe_max" in r.metrics and "halstead_volume" in r.metrics


def test_perf_300_lines():
    code = "\n".join(f"def f{i}(x):\n    return x + {i}\n" for i in range(100))
    t = time.time()
    analyze_static(code)
    assert time.time() - t < 10


def test_bandit_high_high_is_critical():
    from backend.modules.static_analyzer import _bandit_severity
    from backend.schemas import Severity
    assert _bandit_severity({"issue_severity": "HIGH", "issue_confidence": "HIGH"}) == Severity.CRITICAL
    assert _bandit_severity({"issue_severity": "HIGH", "issue_confidence": "MEDIUM"}) == Severity.HIGH
    assert _bandit_severity({"issue_severity": "MEDIUM", "issue_confidence": "HIGH"}) == Severity.MEDIUM
    assert _bandit_severity({"issue_severity": "LOW", "issue_confidence": "HIGH"}) == Severity.LOW
    assert _bandit_severity({}) == Severity.LOW
