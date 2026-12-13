import json

from backend.schemas import Evidence, ModuleResult, ModuleStatus, Severity


def test_roundtrip():
    ev = Evidence(line=3, type="bandit:B102", severity=Severity.HIGH, command="bandit a.py")
    res = ModuleResult(module="static", status=ModuleStatus.OK, evidences=[ev], metrics={"mccabe": 4.0})
    data = json.loads(res.model_dump_json())
    assert data["evidences"][0]["status"] == "OPEN"
    assert ModuleResult(**data) == res


def test_failed_module_has_error():
    res = ModuleResult(module="deps", status=ModuleStatus.FAILED, error="PyPI indisponible")
    assert res.evidences == [] and res.error
