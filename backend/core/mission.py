from backend.axiom.planner import DeterministicPlanner, Planner
from backend.badlands.world import blackout
from backend.core.models import MissionEvaluation, MissionReport, uid
from backend.deadbolt.policy import authorize
from backend.specter.telemetry import health
from backend.vector.execution import execute

OBJECTIVE = "Restore critical infrastructure while minimizing recovery time and resource consumption."


def run_blackout(seed: int, planner: Planner | None = None,
                 permissions: frozenset[str] = frozenset({"simulation.repair"}),
                 stopped: bool = False) -> MissionReport:
    mission_id = uid()
    world, failure = blackout(seed)
    initial = world.model_copy(deep=True)
    actions = (planner or DeterministicPlanner()).plan(mission_id, initial.model_copy(deep=True))
    decisions = []
    events = [failure]
    errors = []
    for action in actions:
        decision = authorize(action, world, permissions, stopped)
        decisions.append(decision)
        if not decision.allowed:
            action.status = "denied"
            errors.append(decision.reason)
            continue
        try:
            events.append(execute(action, decision, world))
        except (ValueError, KeyError, StopIteration) as exc:
            action.status = "failed"
            action.result = {"error": str(exc)}
            errors.append(str(exc))
    observed = health(world)
    success = all(observed[e.id] for e in world.entities if e.critical) and not errors
    return MissionReport(id=mission_id, objective=OBJECTIVE,
                         status="completed" if success else "failed", seed=seed,
                         initial_state=initial, detected_failure=initial.active_incidents,
                         plan=actions, policy_decisions=decisions, events=events,
                         final_state=world, health=observed,
                         evaluation=MissionEvaluation(success=success, recovery_time=world.time,
                             resource_cost=initial.resources["repair_units"] - world.resources["repair_units"],
                             violations=sum(not d.allowed for d in decisions), error_details=errors),
                         audit_log_reference=f"mission:{mission_id}")
