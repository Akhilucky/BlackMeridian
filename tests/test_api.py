import time

from fastapi.testclient import TestClient

from backend.api.main import app


def test_api_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/api.db")
    with TestClient(app) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        response = client.post("/api/missions", json={"seed": 4})
        assert response.status_code == 202
        mission_id = response.json()["id"]
        for _ in range(100):
            report = client.get(f"/api/missions/{mission_id}").json()
            if report["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)
        assert report["status"] == "completed"
        assert report["evaluation"]["success"]
        assert len(client.get("/api/missions").json()) == 1
        assert client.get(f"/api/missions/{mission_id}/audit").json()[-1]["event_type"] == "mission_finished"
        assert client.get("/api/missions/missing").status_code == 404


def test_api_validates_scenario_and_exposes_multi_action(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/scenario-api.db")
    with TestClient(app) as client:
        assert client.post("/api/missions", json={"scenario": {"outage_count": 3}}).status_code == 422
        assert client.post("/api/missions", json={"scenario": {"fault_mode": "error"}}).status_code == 422
        response = client.post("/api/missions", json={"seed": 2, "scenario": {
            "outage_count": 2, "repair_units": 1}})
        assert response.status_code == 202
        mission_id = response.json()["id"]
        for _ in range(100):
            report = client.get(f"/api/missions/{mission_id}").json()
            if report["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)
        assert report["status"] == "failed"
        assert [a["status"] for a in report["plan"]] == ["executed", "denied"]
        assert report["scenario"]["outage_count"] == 2


def test_research_audit_endpoint(tmp_path, monkeypatch):
    from uuid import uuid4

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/research-audit.db")
    with TestClient(app) as client:
        research_id = uuid4()
        assert client.get(f"/api/research/{research_id}/audit").status_code == 404
        app.state.runtime.store.record_audit(f"research:{research_id}", [("research_proposed", {})])
        response = client.get(f"/api/research/{research_id}/audit")
        assert response.status_code == 200
        assert response.json()[0]["event_type"] == "research_proposed"
        assert client.get("/api/research/not-an-id/audit").status_code == 422
