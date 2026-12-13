from backend import db
from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity


def test_create_and_read(tmp_path):
    p = str(tmp_path / "t.db")
    db.init_db(p)
    aid = db.create_analysis("print(1)", "afficher 1", p)
    a = db.get_analysis(aid, p)
    assert a["status"] == "CREATED" and a["code"] == "print(1)"
    db.set_status(aid, "DONE", p)
    assert db.get_analysis(aid, p)["status"] == "DONE"


def test_module_results_roundtrip(tmp_path):
    p = str(tmp_path / "t.db")
    db.init_db(p)
    aid = db.create_analysis("x", "", p)
    ev = Evidence(line=1, type="ruff:F401", severity=Severity.LOW)
    res = ModuleResult(module="static", status=ModuleStatus.OK, evidences=[ev], metrics={"mccabe_max": 1.0})
    db.save_module_result(aid, res, p)
    db.save_module_result(aid, ModuleResult(module="deps", status=ModuleStatus.FAILED, error="PyPI"), p)
    out = db.get_module_results(aid, p)
    assert out[0] == res and out[1].status == ModuleStatus.FAILED


def test_unknown_analysis(tmp_path):
    p = str(tmp_path / "t.db")
    db.init_db(p)
    assert db.get_analysis(999, p) is None
