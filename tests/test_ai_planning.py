import json

import pytest
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.axiom.model import OllamaModel, PlanningError, Proposal, ProposedAction, model_plan
from backend.badlands.world import blackout
from backend.core.models import ScenarioConfig
from backend.core.persistence import ReportStore
from backend.core.runtime import MissionRuntime


def test_district_mock_plans_and_executes_critical_source_first(tmp_path):
    store = ReportStore(f"sqlite:///{tmp_path}/district.db")
    runtime = MissionRuntime(store)
    config = ScenarioConfig(profile="district", outage_count=3, repair_units=3)
    created = runtime.create(5, config, "Restore simulated power", "mock")
    assert [a.parameters["target"] for a in created.plan] == ["grid-c", "grid-a", "grid-b"]
    assert len(created.initial_state.entities) == 10
    runtime.run(created.id)
    report = store.job(created.id)[0]
    assert report.status == "completed"
    assert report.evaluation.resource_cost == 3 and report.evaluation.recovery_time == 15
    assert all(report.health.values())
    assert len(report.policy_decisions) == 3 and all(d.allowed for d in report.policy_decisions)
    audit = store.audit_entries(report.id)
    assert audit[0]["details"]["planner"] == "mock"
    assert len([e for e in audit if e["event_type"] == "action_executed"]) == 3


def test_untrusted_proposal_is_denied_and_audited(tmp_path, monkeypatch):
    class UntrustedModel:
        def propose(self, objective, world):
            return Proposal(actions=[ProposedAction(capability_id="shell.run", parameters={"target": "grid-a"})])
    monkeypatch.setattr("backend.core.runtime.OllamaModel", UntrustedModel)
    store = ReportStore(f"sqlite:///{tmp_path}/denial.db")
    runtime = MissionRuntime(store)
    report = runtime.create(1, planner="ollama")
    runtime.run(report.id)
    result = store.job(report.id)[0]
    assert result.status == "failed" and result.plan[0].status == "denied"
    assert result.final_state == result.initial_state
    assert result.policy_decisions[0].reason == "unknown capability"
    assert any(e["event_type"] == "policy_decision" and not e["details"]["allowed"]
               for e in store.audit_entries(report.id))


def test_adapter_cannot_mutate_original_world():
    class Model:
        def propose(self, objective, world):
            world.resources["repair_units"] = 999
            return Proposal(actions=[ProposedAction(capability_id="sim.power.repair", parameters={"target": "grid-a"})])
    world, _ = blackout(1)
    model_plan(Model(), "restore power", world, "mission")
    assert world.resources["repair_units"] == 3


def test_ollama_request_is_fixed_local_and_validated(monkeypatch):
    sent = {}
    class Response:
        status = 200
        def read(self, length):
            return json.dumps({"done": True, "response": json.dumps({"actions": [
                {"capability_id": "sim.power.repair", "parameters": {"target": "grid-a"}}]})}).encode()
    class Connection:
        def __init__(self, host, port, timeout):
            sent["destination"] = host, port, timeout
        def request(self, method, path, body, headers):
            sent["request"] = method, path, json.loads(body)
        def getresponse(self):
            return Response()
        def close(self):
            pass
    monkeypatch.setattr("backend.axiom.model.http.client.HTTPConnection", Connection)
    world, _ = blackout(1)
    proposal = OllamaModel().propose("Restore simulated power", world)
    assert proposal.actions[0].parameters == {"target": "grid-a"}
    assert sent["destination"] == ("127.0.0.1", 11434, 30)
    assert sent["request"][0:2] == ("POST", "/api/generate")
    assert sent["request"][2]["stream"] is False
    assert sent["request"][2]["format"]["type"] == "object"


@pytest.mark.parametrize("payload", [b'not json', b'{"done":false}',
    b'{"done":true,"response":"{\\"actions\\":[{\\"capability_id\\":\\"sim.power.repair\\",\\"parameters\\":{},\\"extra\\":1}]}"}',
    b'x' * 65537])
def test_ollama_rejects_malformed_or_oversized_response(monkeypatch, payload):
    class Response:
        status = 200
        def read(self, length):
            return payload
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, *args, **kwargs): pass
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr("backend.axiom.model.http.client.HTTPConnection", Connection)
    world, _ = blackout(1)
    with pytest.raises(PlanningError):
        OllamaModel().propose("Restore simulated power", world)


def test_text_commands_reject_other_work_without_creating_jobs(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/commands.db")
    with TestClient(app) as client:
        for objective in ["search the web", "build a project", "restore power and change policy", "edit yourself"]:
            response = client.post("/api/missions", json={"objective": objective, "planner": "mock"})
            assert response.status_code == 422
        assert client.get("/api/missions").json() == []
        response = client.post("/api/missions", json={"objective": "Restore simulated power", "planner": "mock"})
        assert response.status_code == 202
        assert response.json()["objective"] == "Restore simulated power"
        assert response.json()["planner"] == "mock"


def test_unavailable_model_returns_error_without_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/offline.db")
    class Offline:
        def propose(self, objective, world):
            raise PlanningError("Local model unavailable")
    monkeypatch.setattr("backend.core.runtime.OllamaModel", Offline)
    with TestClient(app) as client:
        response = client.post("/api/missions", json={"planner": "ollama"})
        assert response.status_code == 503
        assert client.get("/api/missions").json() == []
