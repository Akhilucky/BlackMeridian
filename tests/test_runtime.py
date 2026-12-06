import time

from backend.core.persistence import ReportStore
from backend.core.runtime import MissionRuntime, isolated_execute
from backend.deadbolt.policy import authorize


def setup_runtime(tmp_path):
    return MissionRuntime(ReportStore(f"sqlite:///{tmp_path}/runtime.db"))


def test_cancel_blocks_stale_checkpoint_and_survives_restart(tmp_path):
    runtime = setup_runtime(tmp_path)
    report = runtime.create(3)
    stale, version = runtime.store.job(report.id)
    cancelled = runtime.cancel(report.id)
    assert cancelled.status == "cancelled"
    stale.status = "running"
    assert not runtime.store.checkpoint(stale, version, [("should_not_exist", {})])
    restarted = setup_runtime(tmp_path)
    restarted.resume()
    assert restarted.store.job(report.id)[0].status == "cancelled"
    assert [e["event_type"] for e in restarted.store.audit_entries(report.id)][-1] == "mission_cancelled"
    assert "should_not_exist" not in [e["event_type"] for e in restarted.store.audit_entries(report.id)]


def test_interrupted_mission_resumes_from_checkpoint(tmp_path):
    runtime = setup_runtime(tmp_path)
    report = runtime.create(8)
    checkpoint, version = runtime.store.job(report.id)
    checkpoint.status = "running"
    assert runtime.store.checkpoint(checkpoint, version, [("mission_started", {})])
    resumed = setup_runtime(tmp_path)
    resumed.resume()
    for _ in range(100):
        result = resumed.store.job(report.id)[0]
        if result.status in ("completed", "failed"):
            break
        time.sleep(0.05)
    resumed.stop()
    assert result.status == "completed"
    assert result.evaluation.resource_cost == 1
    types = [entry["event_type"] for entry in resumed.store.audit_entries(report.id)]
    assert types.count("action_executed") == 1
    assert types.index("action_proposed") < types.index("policy_decision") < types.index("action_executed")


def test_timeout_does_not_mutate_world(tmp_path):
    runtime = setup_runtime(tmp_path)
    report = runtime.create(1)
    action = report.plan[0]
    decision = authorize(action, report.final_state, frozenset({"simulation.repair"}))
    original = report.final_state.model_copy(deep=True)
    outcome = isolated_execute(action, decision, report.final_state, 0.000001, lambda: False)
    assert outcome == ("timeout",)
    assert report.final_state == original


def test_cancellation_during_execution_discards_result(tmp_path, monkeypatch):
    runtime = setup_runtime(tmp_path)
    report = runtime.create(1)
    def executor(action, decision, world, timeout, interrupted, fault_mode):
        runtime.cancel(report.id)
        assert interrupted()
        return ("interrupted",)
    monkeypatch.setattr("backend.core.runtime.isolated_execute", executor)
    runtime.run(report.id)
    result = runtime.store.job(report.id)[0]
    assert result.status == "cancelled"
    assert result.final_state == result.initial_state
    assert not any(e["event_type"] == "action_executed" for e in runtime.store.audit_entries(report.id))


def test_timeout_is_recorded_in_report_and_audit(tmp_path, monkeypatch):
    runtime = setup_runtime(tmp_path)
    report = runtime.create(1)
    monkeypatch.setattr("backend.core.runtime.isolated_execute", lambda *args: ("timeout",))
    runtime.run(report.id)
    result = runtime.store.job(report.id)[0]
    assert result.status == "failed"
    assert result.plan[0].status == "failed"
    assert result.evaluation.error_details == ["Action timed out"]
    assert result.final_state == result.initial_state
    assert runtime.store.audit_entries(report.id)[-1]["event_type"] == "action_failed"


def test_resume_after_committed_action_does_not_repeat_it(tmp_path):
    from backend.core.runtime import evaluate
    from backend.vector.execution import execute

    runtime = setup_runtime(tmp_path)
    report = runtime.create(1)
    checkpoint, version = runtime.store.job(report.id)
    checkpoint.status = "running"
    action = checkpoint.plan[0]
    decision = authorize(action, checkpoint.final_state, frozenset({"simulation.repair"}))
    checkpoint.policy_decisions.append(decision)
    checkpoint.events.append(execute(action, decision, checkpoint.final_state))
    evaluate(checkpoint, "running")
    assert runtime.store.checkpoint(checkpoint, version, [("action_executed", {"action_id": action.id})])
    restarted = setup_runtime(tmp_path)
    restarted.run(report.id)
    result = restarted.store.job(report.id)[0]
    assert result.status == "completed"
    assert result.evaluation.resource_cost == 1
    assert len([e for e in restarted.store.audit_entries(report.id) if e["event_type"] == "action_executed"]) == 1


def test_runtime_ownership_rejects_second_owner(tmp_path):
    import pytest

    from backend.core.ownership import single_runtime

    url = f"sqlite:///{tmp_path}/runtime.db"
    with single_runtime(url):
        with pytest.raises(RuntimeError, match="Another BlackMeridian runtime"):
            with single_runtime(url):
                pass
    with single_runtime(url):
        pass
