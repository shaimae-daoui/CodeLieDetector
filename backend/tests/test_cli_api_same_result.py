"""BF10 : la CLI et l'API donnent le même résultat pour le même code."""
import json

import pytest
from fastapi.testclient import TestClient

from backend import cli, db, main, pipeline
from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity

CODE = "import numpy\nimport fakepkgxyz123\n"
TESTS = "def test_ok():\n    assert True\n"


def fake_static(code):
    return ModuleResult(module="static", status=ModuleStatus.OK,
                        metrics={"mccabe_max": 2, "halstead_volume": 50})


def fake_dependencies(imports, overrides=None):
    missing = [i for i in imports if i.startswith("fake")]
    evidences = [Evidence(type="NONEXISTENT_DEPENDENCY", severity=Severity.CRITICAL,
                          input=f"import {i}") for i in missing]
    return ModuleResult(module="dependencies", status=ModuleStatus.OK, evidences=evidences,
                        metrics={"imports_checked": len(imports),
                                 "imports_verified": len(imports) - len(missing),
                                 "imports_unverified": 0, "imports_ambiguous": 0})


def fake_tests(code, test_code):
    if not test_code.strip():
        return ModuleResult(module="tests", status=ModuleStatus.NOT_EVALUATED,
                            error="Aucun test fourni")
    return ModuleResult(module="tests", status=ModuleStatus.OK,
                        metrics={"tests_total": 3, "tests_passed": 3,
                                 "properties_total": 1, "properties_passed": 1})


@pytest.fixture
def client(tmp_path, monkeypatch):
    path = str(tmp_path / "t.db")
    db.init_db(path)
    monkeypatch.setattr(main, "DB_PATH", path)
    monkeypatch.setattr(pipeline, "analyze_static", fake_static)
    monkeypatch.setattr(pipeline, "check_dependencies", fake_dependencies)
    monkeypatch.setattr(pipeline, "run_dynamic_tests", fake_tests)
    return TestClient(main.app)


def run_both(client, tmp_path, capsys, code, tests=""):
    """Envoie le même code à l'API et à la CLI. Renvoie (réponse API, JSON CLI, texte CLI)."""
    api = client.post("/analyses", json={"code": code, "test_code": tests}).json()
    code_file = tmp_path / "code.py"
    code_file.write_text(code, encoding="utf-8")
    args = ["analyze", str(code_file)]
    if tests:
        tests_file = tmp_path / "test_code.py"
        tests_file.write_text(tests, encoding="utf-8")
        args += ["--tests", str(tests_file)]
    cli.main(args + ["--json"])
    as_json = json.loads(capsys.readouterr().out)
    cli.main(args)
    as_text = capsys.readouterr().out
    return api, as_json, as_text


@pytest.mark.parametrize(("code", "tests"), [
    (CODE, ""),                      # dépendance inexistante, sans tests
    (CODE, TESTS),                   # dépendance inexistante, avec tests
    ("import os\n", TESTS),          # code sain avec tests
    ("def f(:\n", ""),               # erreur de syntaxe
])
def test_cli_and_api_return_the_same_modules_and_score(client, tmp_path, capsys, code, tests):
    api, cli_json, _ = run_both(client, tmp_path, capsys, code, tests)
    assert api["results"] == cli_json["modules"]
    assert api["score"] == cli_json["score"]


def test_text_report_shows_the_score_returned_by_the_api(client, tmp_path, capsys):
    api, _, text = run_both(client, tmp_path, capsys, "import os\n", TESTS)
    coverage = f"{api['score']['coverage']:.1f}".replace(".", ",")
    trust = f"{api['score']['trust_score']:.1f}".replace(".", ",")
    assert f"Verification Coverage : {coverage} %" in text
    assert f"Trust Score : {trust} / 100" in text


def test_both_flag_the_same_critical_dependency(client, tmp_path, capsys):
    api, cli_json, _ = run_both(client, tmp_path, capsys, CODE)
    assert api["score"]["capped"] and cli_json["score"]["capped"]
    assert api["score"]["alerts"] == cli_json["score"]["alerts"]
    assert api["score"]["insufficient_evidence"] == cli_json["score"]["insufficient_evidence"]
