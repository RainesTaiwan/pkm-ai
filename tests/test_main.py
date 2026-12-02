from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_ok():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

def test_secret_value_never_returned(monkeypatch):
    monkeypatch.setenv("DEMO_SECRET", "super-secret-value")
    r = client.get("/health")
    assert r.json()["secret_loaded"] is True
    assert "super-secret-value" not in r.text
