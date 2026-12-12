"""A seeded synthetic power network; time is measured in simulation minutes."""
import random

from backend.core.models import Entity, SimulationEvent, WorldState


def blackout(seed: int, outage_count: int = 1, repair_units: int = 3,
             profile: str = "classic") -> tuple[WorldState, SimulationEvent]:
    entities = [Entity(id="grid-a", kind="power_source"),
                Entity(id="grid-b", kind="power_source"),
                Entity(id="hospital", kind="facility", depends_on="grid-a", critical=True),
                Entity(id="water", kind="facility", depends_on="grid-b", critical=True),
                Entity(id="housing", kind="facility", depends_on="grid-a")]
    if profile == "district":
        entities.extend([Entity(id="grid-c", kind="power_source"),
                         Entity(id="clinic", kind="facility", depends_on="grid-c", critical=True),
                         Entity(id="communications", kind="facility", depends_on="grid-c", critical=True),
                         Entity(id="shelter", kind="facility", depends_on="grid-b"),
                         Entity(id="transit", kind="facility", depends_on="grid-c")])
    if profile not in ("classic", "district") or outage_count not in range(1, 4 if profile == "district" else 3) or not 0 <= repair_units <= 3:
        raise ValueError("invalid simulation configuration")
    world = WorldState(entities=entities, resources={"repair_units": repair_units})
    sources = random.Random(seed).sample([e.id for e in entities if e.kind == "power_source"], outage_count)
    for source in sources:
        next(e for e in world.entities if e.id == source).healthy = False
        world.active_incidents.append(source)
    return world, SimulationEvent(simulation_time=0, event_type="power_failure",
                                  affected_entities=sources, state_changes={"healthy": False})
