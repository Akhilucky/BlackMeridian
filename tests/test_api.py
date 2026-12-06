from fastapi.testclient import TestClient

from backend.api.main import app


def test_api_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/api.db")
    client = TestClient(app)
    assert client.get("/api/health").json() == {"status": "ok"}
    response = client.post("/api/missions", json={"seed": 4})
    assert response.status_code == 201
    report = response.json()
    assert report["evaluation"]["success"]
    assert client.get(f"/api/missions/{report['id']}").json() == report
    assert len(client.get("/api/missions").json()) == 1
    assert client.get("/api/missions/missing").status_code == 404
