from typing import Protocol

from backend.core.models import Action, WorldState
from backend.vector.registry import REPAIR


class Planner(Protocol):
    def plan(self, mission_id: str, world: WorldState) -> list[Action]: ...


class DeterministicPlanner:
    def plan(self, mission_id: str, world: WorldState) -> list[Action]:
        return [Action(mission_id=mission_id, capability_id=REPAIR.id,
                       parameters={"target": e.id})
                for e in sorted(world.entities, key=lambda item: item.id)
                if e.kind == "power_source" and not e.healthy]
