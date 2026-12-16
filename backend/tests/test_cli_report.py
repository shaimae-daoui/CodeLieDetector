import runpy
import sys

import pytest

from backend import cli
from backend.modules.parser import ParseResult
from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity


def test_report_prints_every_evidence_field(monkeypatch, capsys, tmp_path):
    f = tmp_path / "a.py"
    f.write_text("import os\n", encoding="utf-8")
    ev = Evidence(type="X", severity=Severity.HIGH, input="in", expected="exp",
                  actual="act", command="cmd", fix="fix")
    res = ModuleResult(module="m", status=ModuleStatus.OK, evidences=[ev])
    monkeypatch.setattr(cli, "run_pipeline",
                        lambda code, tests, overrides: (ParseResult(status="ok"), [res]))
    assert cli.main(["analyze", str(f)]) == 0
    out = capsys.readouterr().out
    for part in ("Attendu", "Obtenu", "Reproduire", "Correctif"):
        assert part in out


def test_module_entry_point_exit_code(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["codeliedetector", "analyze", "inexistant.py"])
    with pytest.raises(SystemExit) as e:
        runpy.run_module("backend.cli", run_name="__main__")
    assert e.value.code == 1
