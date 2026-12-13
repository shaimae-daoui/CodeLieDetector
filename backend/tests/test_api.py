import pytest
from fastapi.testclient import TestClient

from backend import db, main


@pytest.fixture
def client(tmp_path, monkeypatch):
    p = str(tmp_path / "t.db")
    db.init_db(p)
    monkeypatch.setattr(main, "DB_PATH", p)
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
