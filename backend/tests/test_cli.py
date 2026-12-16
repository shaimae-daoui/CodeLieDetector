import json

import pytest

import backend.pipeline as pipeline
from backend.cli import main
from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity


def ok(name):
    return ModuleResult(module=name, status=ModuleStatus.OK)


@pytest.fixture(autouse=True)
def fake_modules(monkeypatch):
    """Remplace les 3 modules : pas de Docker ni de réseau dans ces tests."""
    calls = {"deps": [], "tests": []}

    def fake_deps(imports, overrides=None):
        calls["deps"].append((list(imports), dict(overrides or {})))
        return ok("dependencies")

    def fake_tests(code, test_code):
        calls["tests"].append(test_code)
        return ok("tests")

    monkeypatch.setattr(pipeline, "analyze_static", lambda code: ok("static"))
    monkeypatch.setattr(pipeline, "check_dependencies", fake_deps)
    monkeypatch.setattr(pipeline, "run_dynamic_tests", fake_tests)
    return calls


def write(tmp_path, text, name="code.py"):
    f = tmp_path / name
    f.write_text(text, encoding="utf-8")
    return str(f)


def test_empty_file_is_refused(tmp_path):
    assert main(["analyze", write(tmp_path, "  \n")]) == 1


def test_non_python_file_is_refused(tmp_path):
    assert main(["analyze", write(tmp_path, "hello", "notes.txt")]) == 1


def test_missing_file_is_refused(tmp_path):
    assert main(["analyze", str(tmp_path / "absent.py")]) == 1


def test_uppercase_extension_is_accepted(tmp_path):
    assert main(["analyze", write(tmp_path, "import os\n", "CODE.PY")]) == 0


def test_syntax_error_reports_line(tmp_path, capsys):
    code = main(["analyze", write(tmp_path, "x = 1\ndef f(:\n    pass\n")])
    assert code == 2
    assert "ligne 2" in capsys.readouterr().out


def test_valid_code_runs_the_three_modules(tmp_path, capsys):
    code = main(["analyze", write(tmp_path, "import os\n"), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 0
    assert [m["module"] for m in out["modules"]] == ["static", "dependencies", "tests"]


def test_critical_evidence_returns_three(tmp_path, capsys, monkeypatch):
    critical = ModuleResult(
        module="dependencies", status=ModuleStatus.OK,
        evidences=[Evidence(type="NONEXISTENT_DEPENDENCY", severity=Severity.CRITICAL)])
    monkeypatch.setattr(pipeline, "check_dependencies",
                        lambda imports, overrides=None: critical)
    code = main(["analyze", write(tmp_path, "import fakepkg\n"), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 3
    assert out["modules"][1]["evidences"][0]["severity"] == "CRITICAL"


def test_package_option_is_passed_to_the_pipeline(tmp_path, fake_modules):
    main(["analyze", write(tmp_path, "import cv2\n"), "--package", "cv2=opencv-python"])
    assert fake_modules["deps"][0][1] == {"cv2": "opencv-python"}


def test_tests_option_passes_the_test_code(tmp_path, fake_modules):
    tests = write(tmp_path, "def test_x():\n    assert True\n", "test_code.py")
    main(["analyze", write(tmp_path, "x = 1\n"), "--tests", tests])
    assert fake_modules["tests"] == ["def test_x():\n    assert True\n"]


def test_without_tests_option_test_code_is_empty(tmp_path, fake_modules):
    main(["analyze", write(tmp_path, "x = 1\n")])
    assert fake_modules["tests"] == [""]


def test_missing_tests_file_is_refused(tmp_path):
    assert main(["analyze", write(tmp_path, "x = 1\n"),
                 "--tests", str(tmp_path / "absent.py")]) == 1


def test_non_python_tests_file_is_refused(tmp_path):
    tests = write(tmp_path, "hello", "tests.txt")
    assert main(["analyze", write(tmp_path, "x = 1\n"), "--tests", tests]) == 1


def test_bad_package_option_is_refused(tmp_path):
    assert main(["analyze", write(tmp_path, "import cv2\n"), "--package", "cv2"]) == 1