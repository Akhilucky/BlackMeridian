from backend.core.models import Action, PolicyDecision, SimulationEvent, WorldState
from backend.vector.registry import REPAIR


def execute(action: Action, decision: PolicyDecision, world: WorldState) -> SimulationEvent:
    # Fail closed even if this function is called directly with an unrelated decision.
    if not decision.allowed or decision.action_id != action.id or action.capability_id != REPAIR.id:
        raise ValueError("action has no matching authorization")
    target = action.parameters["target"]
    entity = next(e for e in world.entities if e.id == target)
    if entity.kind != "power_source" or entity.healthy or world.resources["repair_units"] < 1:
        raise ValueError("world changed after authorization")
    entity.healthy = True
    world.resources["repair_units"] -= 1
    world.time += 5
    world.active_incidents.remove(target)
    action.status = "executed"
    action.result = {"target": target, "repaired": True}
    return SimulationEvent(simulation_time=world.time, event_type="power_restored",
                           affected_entities=[target], state_changes={"healthy": True})
