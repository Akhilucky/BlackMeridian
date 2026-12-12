"""Deterministic authorization independent of the planner."""
from backend.core.models import Action, PolicyDecision, WorldState
from backend.vector.registry import REGISTRY


def authorize(action: Action, world: WorldState, permissions: frozenset[str],
              stopped: bool = False) -> PolicyDecision:
    reason = "approved"
    capability = REGISTRY.get(action.capability_id)
    target = action.parameters.get("target")
    entity = next((e for e in world.entities if e.id == target), None)
    if stopped:
        reason = "emergency stop active"
    elif capability is None:
        reason = "unknown capability"
    elif not set(capability.required_permissions).issubset(permissions):
        reason = "missing permission"
    elif set(action.parameters) != {"target"} or not isinstance(target, str):
        reason = "invalid parameters"
    elif entity is None or entity.kind != "power_source" or entity.healthy:
        reason = "target must be a failed simulated power source"
    elif world.resources.get("repair_units", 0) < capability.resource_cost:
        reason = "insufficient resources"
    return PolicyDecision(action_id=action.id, allowed=reason == "approved",
                          policy_id="darkstart.simulation.v1", reason=reason)


def authorize_research(action_id: str, query: str, permissions: frozenset[str]) -> PolicyDecision:
    """Authorize only the fixed, read-only Wikipedia capability."""
    if "research.wikipedia.read" not in permissions:
        reason = "missing permission"
    elif not isinstance(query, str) or not query.strip() or len(query) > 200:
        reason = "invalid research question"
    else:
        reason = "approved"
    return PolicyDecision(action_id=action_id, allowed=reason == "approved",
                          policy_id="darkstart.research.wikipedia.v1", reason=reason)
