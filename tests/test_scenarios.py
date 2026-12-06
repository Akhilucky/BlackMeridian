import pytest
from pydantic import ValidationError

from backend.core.models import ScenarioConfig
from backend.core.persistence import ReportStore
from backend.core.runtime import MissionRuntime, evaluate
from backend.deadbolt.policy import authorize
from backend.vector.execution import execute


def runtime_for(tmp_path):
    return MissionRuntime(ReportStore(f"sqlite:///{tmp_path}/scenario.db"))


def test_two_outages_repair_both_with_separate_audit_entries(tmp_path):
    runtime = runtime_for(tmp_path)
    created = runtime.create(12, ScenarioConfig(outage_count=2, repair_units=2))
    runtime.run(created.id)
    report = runtime.store.job(created.id)[0]
    assert report.status == "completed"
    assert len(report.detected_failure) == 2
    assert [a.status for a in report.plan] == ["executed", "executed"]
    assert len(report.policy_decisions) == 2 and all(d.allowed for d in report.policy_decisions)
    assert report.evaluation.resource_cost == 2
    assert report.evaluation.recovery_time == 10
    assert all(report.health.values())
    events = [entry["event_type"] for entry in runtime.store.audit_entries(created.id)]
    assert events.count("action_proposed") == events.count("policy_decision") == 2
    assert events.count("action_executed") == 2


def test_insufficient_resources_denies_second_action(tmp_path):
    runtime = runtime_for(tmp_path)
    created = runtime.create(5, ScenarioConfig(outage_count=2, repair_units=1))
    runtime.run(created.id)
    report = runtime.store.job(created.id)[0]
    assert report.status == "failed"
    assert [a.status for a in report.plan] == ["executed", "denied"]
    assert report.policy_decisions[-1].reason == "insufficient resources"
    assert report.evaluation.resource_cost == 1 and report.evaluation.violations == 1
    assert len(report.final_state.active_incidents) == 1
    assert not all(report.health.values())


@pytest.mark.parametrize("fault", ["error", "timeout"])
def test_injected_failure_after_first_action_keeps_only_committed_changes(tmp_path, fault):
    runtime = runtime_for(tmp_path)
    config = ScenarioConfig(outage_count=2, repair_units=2, fault_mode=fault, fault_action=2)
    created = runtime.create(9, config)
    runtime.run(created.id)
    report = runtime.store.job(created.id)[0]
    assert report.status == "failed"
    assert [a.status for a in report.plan] == ["executed", "failed"]
    assert report.evaluation.resource_cost == 1 and report.final_state.time == 5
    assert len(report.final_state.active_incidents) == 1
    expected = "timed out" if fault == "timeout" else "injected"
    assert expected in report.evaluation.error_details[0]
    entries = runtime.store.audit_entries(created.id)
    assert [e["event_type"] for e in entries].count("action_executed") == 1
    assert next(e for e in entries if e["event_type"] == "fault_armed")["details"]["mode"] == fault
    assert entries[-1]["event_type"] == "action_failed"


def test_restart_resumes_second_action_only(tmp_path):
    runtime = runtime_for(tmp_path)
    created = runtime.create(0, ScenarioConfig(outage_count=2, repair_units=2))
    report, version = runtime.store.job(created.id)
    report.status = "running"
    action = report.plan[0]
    decision = authorize(action, report.final_state, frozenset({"simulation.repair"}))
    report.policy_decisions.append(decision)
    report.events.append(execute(action, decision, report.final_state))
    evaluate(report, "running")
    assert runtime.store.checkpoint(report, version, [("action_executed", {"action_id": action.id})])
    restarted = runtime_for(tmp_path)
    restarted.run(created.id)
    result = restarted.store.job(created.id)[0]
    assert result.status == "completed"
    assert result.evaluation.resource_cost == 2
    assert len([e for e in restarted.store.audit_entries(created.id) if e["event_type"] == "action_executed"]) == 2


def test_cancel_between_actions_keeps_first_checkpoint(tmp_path, monkeypatch):
    import backend.core.runtime as runtime_module

    runtime = runtime_for(tmp_path)
    created = runtime.create(1, ScenarioConfig(outage_count=2, repair_units=2))
    original = runtime_module.isolated_execute
    calls = 0
    def execute_then_cancel(action, decision, world, timeout, interrupted, fault_mode):
        nonlocal calls
        calls += 1
        if calls == 2:
            runtime.cancel(created.id)
            assert interrupted()
            return ("interrupted",)
        return original(action, decision, world, timeout, interrupted, fault_mode)
    monkeypatch.setattr(runtime_module, "isolated_execute", execute_then_cancel)
    runtime.run(created.id)
    result = runtime.store.job(created.id)[0]
    assert result.status == "cancelled"
    assert [a.status for a in result.plan] == ["executed", "proposed"]
    assert result.evaluation.resource_cost == 1
    assert len(result.final_state.active_incidents) == 1


def test_scenario_validation():
    for kwargs in [dict(outage_count=3), dict(repair_units=-1), dict(fault_mode="error"),
                   dict(fault_mode="none", fault_action=1),
                   dict(outage_count=1, fault_mode="timeout", fault_action=2)]:
        with pytest.raises(ValidationError):
            ScenarioConfig(**kwargs)


def test_config_and_fault_survive_restart(tmp_path):
    runtime = runtime_for(tmp_path)
    config = ScenarioConfig(outage_count=2, repair_units=2, fault_mode="error", fault_action=2)
    created = runtime.create(17, config)
    restarted = runtime_for(tmp_path)
    assert restarted.store.job(created.id)[0].scenario == config
    restarted.run(created.id)
    result = restarted.store.job(created.id)[0]
    assert [a.status for a in result.plan] == ["executed", "failed"]
    assert result.evaluation.resource_cost == 1
