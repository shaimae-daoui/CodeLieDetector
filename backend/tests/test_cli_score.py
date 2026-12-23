"""Affichage du Trust Score et de la Verification Coverage dans la CLI (BF08, BF10)."""
import json

import pytest

from backend import cli
from backend.cli import main
from backend.modules.parser import parse_code
from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity


def module(name, status=ModuleStatus.OK, evidences=(), **metrics):
    return ModuleResult(module=name, status=status, evidences=list(evidences), metrics=metrics)


def good_modules():
    return [
        module("static", mccabe_max=3, halstead_volume=100),
        module("dependencies", imports_checked=1, imports_verified=1,
               imports_unverified=0, imports_ambiguous=0),
        module("tests", tests_total=4, tests_passed=4, properties_total=1, properties_passed=1),
    ]


def run_with(monkeypatch, tmp_path, modules, extra=()):
    parsed = parse_code("import os\n")
    monkeypatch.setattr(cli, "run_pipeline", lambda code, tests, overrides: (parsed, modules))
    path = tmp_path / "code.py"
    path.write_text("import os\n", encoding="utf-8")
    return main(["analyze", str(path), *extra])


def test_score_and_coverage_are_printed(monkeypatch, tmp_path, capsys):
    assert run_with(monkeypatch, tmp_path, good_modules()) == 0
    out = capsys.readouterr().out
    assert "Trust Score :" in out
    assert "/ 100" in out
    assert "Verification Coverage : 90,0 %" in out      # sans mutation : 90 % au maximum


def test_every_criterion_is_listed(monkeypatch, tmp_path, capsys):
    run_with(monkeypatch, tmp_path, good_modules())
    out = capsys.readouterr().out
    for label in ("Exactitude", "Fiabilité", "Intégrité", "Maintenabilité", "Testabilité"):
        assert label in out
    assert "non évalué" in out                           # Testabilité : pas de mutation


def test_insufficient_evidence_replaces_the_score(monkeypatch, tmp_path, capsys):
    modules = [module(n, ModuleStatus.NOT_EVALUATED) for n in ("static", "dependencies", "tests")]
    run_with(monkeypatch, tmp_path, modules)
    out = capsys.readouterr().out
    assert "Trust Score : Insufficient evidence" in out
    assert "/ 100" not in out


def test_nonexistent_dependency_caps_the_score_and_returns_three(monkeypatch, tmp_path, capsys):
    modules = good_modules()
    modules[1] = module("dependencies", evidences=[Evidence(
        type="NONEXISTENT_DEPENDENCY", severity=Severity.CRITICAL, input="import fakepkg")],
        imports_checked=1, imports_verified=0, imports_unverified=0, imports_ambiguous=0)
    assert run_with(monkeypatch, tmp_path, modules) == 3
    out = capsys.readouterr().out
    assert "Plafond de 30 appliqué" in out
    assert "Alerte" in out


def test_json_output_contains_the_score(monkeypatch, tmp_path, capsys):
    run_with(monkeypatch, tmp_path, good_modules(), extra=("--json",))
    data = json.loads(capsys.readouterr().out)
    assert set(data) == {"parser", "modules", "score"}
    assert data["score"]["coverage"] == 90.0
    assert len(data["score"]["criteria"]) == 5


def test_print_report_still_works_without_a_score(capsys):
    cli._print_report("code.py", parse_code("import os\n"), good_modules())
    out = capsys.readouterr().out
    assert "Module static" in out
    assert "Trust Score" not in out


@pytest.mark.parametrize(("value", "text"), [(0.0, "0,0"), (98.04, "98,0"), (100.0, "100,0")])
def test_numbers_use_the_french_comma(value, text):
    assert cli._num(value) == text