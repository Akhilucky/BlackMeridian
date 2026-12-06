"""A seeded synthetic power network; time is measured in simulation minutes."""
import random

from backend.core.models import Entity, SimulationEvent, WorldState


def blackout(seed: int) -> tuple[WorldState, SimulationEvent]:
    entities = [Entity(id="grid-a", kind="power_source"),
                Entity(id="grid-b", kind="power_source"),
                Entity(id="hospital", kind="facility", depends_on="grid-a", critical=True),
                Entity(id="water", kind="facility", depends_on="grid-b", critical=True),
                Entity(id="housing", kind="facility", depends_on="grid-a")]
    world = WorldState(entities=entities)
    source = random.Random(seed).choice(["grid-a", "grid-b"])
    next(e for e in world.entities if e.id == source).healthy = False
    world.active_incidents.append(source)
    return world, SimulationEvent(simulation_time=0, event_type="power_failure",
                                  affected_entities=[source], state_changes={"healthy": False})
