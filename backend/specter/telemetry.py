from backend.core.models import WorldState


def health(world: WorldState) -> dict[str, bool]:
    entities = {entity.id: entity for entity in world.entities}
    return {entity.id: entity.healthy and (entity.depends_on is None or (
        entity.depends_on in entities and entities[entity.depends_on].healthy))
        for entity in world.entities}
