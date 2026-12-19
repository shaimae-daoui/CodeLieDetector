import pytest
from fastapi.testclient import TestClient

from backend import db, main, pipeline
from backend.schemas import ModuleResult, ModuleStatus


@pytest.fixture
def client(tmp_path, monkeypatch):
    p = str(tmp_path / "t.db")
    db.init_db(p)
    monkeypatch.setattr(main, "DB_PATH", p)
    monkeypatch.setattr(pipeline, "check_dependencies", lambda imports, overrides=None: ModuleResult(module="dependencies", status=ModuleStatus.OK))
    return TestClient(main.app)


def test_empty_refused(client):
    r = client.post("/analyses", json={"code": "   "})
    assert r.status_code == 422


def test_not_python_refused(client):
    r = client.post("/analyses", json={"code": "Bonjour, ceci est un texte"})
    assert r.status_code == 422


def test_create_and_get(client):
    r = client.post("/analyses", json={"code": "import os\n", "requirement": "x"})
    assert r.status_code == 201
    data = r.json()
    assert data["status"] == "DONE"
    assert any(e["type"] == "ruff:F401" for e in data["results"][0]["evidences"])
    g = client.get(f"/analyses/{data['id']}")
    assert g.status_code == 200 and g.json() == data


def test_syntax_error_reports_line(client):
    r = client.post("/analyses", json={"code": "def f(:\n    pass\n"})
    assert r.status_code == 201
    assert r.json()["results"][0]["evidences"][0]["line"] == 1


def test_unknown_404(client):
    assert client.get("/analyses/999").status_code == 404

def test_failing_tests_in_api(client):
    code = "def add(a, b):\n    return a - b\n"
    tests = "from solution import add\n\ndef test_add():\n    assert add(1, 2) == 3\n"
    r = client.post("/analyses", json={"code": code, "test_code": tests})
    mod = [m for m in r.json()["results"] if m["module"] == "tests"][0]
    assert mod["evidences"][0]["type"] == "test_failure"


def test_module_failure_does_not_stop_others(client, monkeypatch):
    def boom(*a):
        raise RuntimeError("panne")
    monkeypatch.setattr(pipeline, "run_dynamic_tests", boom)
    r = client.post("/analyses", json={"code": "import os\n", "test_code": "x"})
    mods = {m["module"]: m for m in r.json()["results"]}
    assert r.status_code == 201
    assert mods["tests"]["status"] == "FAILED"
    assert mods["static"]["status"] == "OK" and mods["static"]["evidences"]


def test_syntax_error_marks_dependents_not_evaluated(client):
    r = client.post("/analyses", json={"code": "def f(:\n    pass\n", "test_code": "x"})
    mods = {m["module"]: m for m in r.json()["results"]}
    assert mods["dependencies"]["status"] == "NOT_EVALUATED"
    assert mods["tests"]["status"] == "NOT_EVALUATED"


def test_dependencies_receive_imports_and_overrides(client, monkeypatch):
    seen = {}

    def fake(imports, overrides=None):
        seen["imports"] = list(imports)
        seen["overrides"] = overrides
        return ModuleResult(module="dependencies", status=ModuleStatus.OK)

    monkeypatch.setattr(pipeline, "check_dependencies", fake)
    client.post("/analyses", json={"code": "import cv2\n",
                                   "overrides": {"cv2": "opencv-python"}})
    assert seen["imports"] == ["cv2"]
    assert seen["overrides"] == {"cv2": "opencv-python"}



BAD_FIX = "def add(a, b):\n    return a - b\n"
GOOD_FIX = "def add(a, b):\n    return a + b\n"
TESTS = "from solution import add\n\ndef test_add():\n    assert add(1, 2) == 3\n"


def test_retest_good_fix_validated(client):
    aid = client.post("/analyses", json={"code": BAD_FIX}).json()["id"]
    r = client.post(f"/analyses/{aid}/retest", json={"fixed_code": GOOD_FIX, "test_code": TESTS})
    assert r.status_code == 200 and r.json()["validated"] is True


def test_retest_bad_fix_not_validated(client):
    aid = client.post("/analyses", json={"code": BAD_FIX}).json()["id"]
    r = client.post(f"/analyses/{aid}/retest", json={"fixed_code": BAD_FIX, "test_code": TESTS})
    assert r.json()["validated"] is False


def test_retest_requires_tests_and_known_analysis(client):
    aid = client.post("/analyses", json={"code": BAD_FIX}).json()["id"]
    assert client.post(f"/analyses/{aid}/retest", json={"fixed_code": GOOD_FIX, "test_code": " "}).status_code == 422
    assert client.post("/analyses/999/retest", json={"fixed_code": GOOD_FIX, "test_code": TESTS}).status_code == 404


def test_retest_rejects_empty_fixed_code(client):
    aid = client.post("/analyses", json={"code": "x = 1\n"}).json()["id"]
    r = client.post(f"/analyses/{aid}/retest", json={"fixed_code": "  ", "test_code": "x"})
    assert r.status_code == 422


def test_payload_contains_score(client):
    s = client.post("/analyses", json={"code": "import os\n"}).json()["score"]
    assert s["insufficient_evidence"] is True and s["trust_score"] is None
    assert len(s["criteria"]) == 5


def test_score_with_failing_tests(client):
    code = "def add(a, b):\n    return a - b\n"
    tests = "from solution import add\n\ndef test_add():\n    assert add(1, 2) == 3\n"
    s = client.post("/analyses", json={"code": code, "test_code": tests}).json()["score"]
    assert s["trust_score"] == 50.0 and s["coverage"] == 70.0


def test_mutation_only_on_request(client, monkeypatch):
    calls = []

    def fake(code, tests):
        calls.append(1)
        return ModuleResult(module="mutation", status=ModuleStatus.OK,
                            metrics={"mutants_total": 4.0, "mutants_killed": 4.0})

    monkeypatch.setattr(pipeline, "run_mutation", fake)
    client.post("/analyses", json={"code": "x = 1\n"})
    assert calls == []
    r = client.post("/analyses", json={"code": "x = 1\n", "with_mutation": True})
    assert calls == [1]
    assert "mutation" in [m["module"] for m in r.json()["results"]]


def test_report_pdf(client):
    aid = client.post("/analyses", json={"code": "import os\n", "requirement": "x"}).json()["id"]
    r = client.get(f"/analyses/{aid}/report.pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")
    assert client.get("/analyses/999/report.pdf").status_code == 404


def test_retest_does_not_change_score(client):
    code = "def add(a, b):\n    return a - b\n"
    tests = "from solution import add\n\ndef test_add():\n    assert add(1, 2) == 3\n"
    created = client.post("/analyses", json={"code": code, "test_code": tests}).json()
    fixed = "def add(a, b):\n    return a + b\n"
    client.post(f"/analyses/{created['id']}/retest", json={"fixed_code": fixed, "test_code": tests})
    assert client.get(f"/analyses/{created['id']}").json()["score"] == created["score"]
