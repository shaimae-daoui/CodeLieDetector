from pathlib import Path

from backend import pipeline
from backend.modules.dependencies import check_dependencies
from backend.pipeline import run_pipeline

EX = Path("examples")


def _run(name, tests=""):
    code = (EX / name).read_text(encoding="utf-8")
    _, results = run_pipeline(code, tests)
    return {r.module: r for r in results}


def test_insecure_eval_detected():
    ev = _run("insecure_eval.py")["static"].evidences
    assert any(e.type == "bandit:B307" for e in ev)


def test_buggy_add_detected_by_tests():
    tests = (EX / "test_buggy_add.py").read_text(encoding="utf-8")
    ev = _run("buggy_add.py", tests)["tests"].evidences
    assert ev[0].type == "test_failure"


def test_fake_dependency_is_critical(monkeypatch):
    monkeypatch.setattr(pipeline, "check_dependencies",
                        lambda imports, overrides=None: check_dependencies(
                            imports, overrides, exists=lambda n: False))
    ev = _run("fake_dependency.py")["dependencies"].evidences
    assert ev[0].type == "NONEXISTENT_DEPENDENCY" and ev[0].severity == "CRITICAL"


def test_critical_bandit_caps_score():
    from backend.scoring import compute_score
    code = "import os\n\ndef run(cmd):\n    os.system(cmd)\n    return 1\n"
    tests = "from solution import run\n\ndef test_run():\n    assert run('true') == 1\n"
    _, res = run_pipeline(code, tests)
    s = compute_score(res)
    assert s.capped and s.cap_reason == "faille critique"
    assert s.trust_score == 30.0
