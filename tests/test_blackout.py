from backend.axiom.planner import DeterministicPlanner
from backend.badlands.world import blackout
from backend.core.mission import run_blackout
from backend.core.models import Action, PolicyDecision
from backend.core.persistence import ReportStore
from backend.deadbolt.policy import authorize
from backend.specter.telemetry import health
from backend.vector.execution import execute


def test_blackout_pipeline_and_persistence(tmp_path):
    report = run_blackout(7)
    assert not all(health(report.initial_state).values())
    assert report.evaluation.success
    assert report.evaluation.recovery_time == 5
    assert report.evaluation.resource_cost == 1
    assert len(report.plan) == len(report.policy_decisions) == 1
    assert report.policy_decisions[0].allowed
    assert report.plan[0].status == "executed"
    assert all(report.health.values())
    store = ReportStore(f"sqlite:///{tmp_path}/missions.db")
    store.save(report)
    assert store.get(report.id) == report
    assert store.list() == [report]


def test_seed_repeats_failure_and_plan():
    a, _ = blackout(10)
    b, _ = blackout(10)
    assert a.active_incidents == b.active_incidents
    assert [x.parameters for x in DeterministicPlanner().plan("m", a)] == [
        x.parameters for x in DeterministicPlanner().plan("m", b)]


def test_denied_actions_are_recorded_and_do_not_change_world():
    report = run_blackout(1, permissions=frozenset())
    assert not report.evaluation.success
    assert report.plan[0].status == "denied"
    assert report.evaluation.violations == 1
    assert report.final_state == report.initial_state
    assert run_blackout(1, stopped=True).policy_decisions[0].reason == "emergency stop active"


def test_policy_rejects_unknown_capability_and_invalid_target():
    world, _ = blackout(1)
    action = Action(mission_id="m", capability_id="unknown", parameters={"target": "grid-a"})
    assert not authorize(action, world, frozenset({"simulation.repair"})).allowed
    action.capability_id = "sim.power.repair"
    action.parameters = {"target": "hospital"}
    assert not authorize(action, world, frozenset({"simulation.repair"})).allowed


def test_executor_rejects_unmatched_decision():
    import pytest
    world, _ = blackout(1)
    action = DeterministicPlanner().plan("m", world)[0]
    decision = PolicyDecision(action_id="different", allowed=True, policy_id="x", reason="x")
    with pytest.raises(ValueError):
        execute(action, decision, world)
