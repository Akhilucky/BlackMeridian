from backend.core.models import Capability

REPAIR = Capability(
    id="sim.power.repair", operation="repair_power_source",
    input_schema={"type": "object", "required": ["target"], "additionalProperties": False,
                  "properties": {"target": {"type": "string"}}},
    output_schema={"type": "object", "required": ["target", "repaired"]},
    required_permissions=["simulation.repair"], resource_cost=1,
    constraints=["simulated failed power sources only", "one repair unit per action"],
)
REGISTRY = {REPAIR.id: REPAIR}
