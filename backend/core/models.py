"""Versioned, validated messages shared across the simulation boundary."""
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, model_validator


def uid() -> str:
    return str(uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


class Entity(BaseModel):
    id: str
    kind: Literal["power_source", "facility"]
    healthy: bool = True
    depends_on: str | None = None
    critical: bool = False


class WorldState(BaseModel):
    simulation_id: str = Field(default_factory=uid)
    time: int = 0
    entities: list[Entity]
    resources: dict[str, int] = Field(default_factory=lambda: {"repair_units": 3})
    active_incidents: list[str] = Field(default_factory=list)


class Capability(BaseModel):
    id: str
    protocol_version: Literal["1.0"] = "1.0"
    provider: str = "badlands.simulated"
    operation: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    required_permissions: list[str]
    resource_cost: int
    timeout_seconds: float = 1.0
    constraints: list[str] = Field(default_factory=list)
    recovery_operations: list[str] = Field(default_factory=list)


class Action(BaseModel):
    id: str = Field(default_factory=uid)
    mission_id: str
    capability_id: str
    parameters: dict[str, Any]
    status: Literal["proposed", "denied", "executed", "failed"] = "proposed"
    result: dict[str, Any] | None = None


class PolicyDecision(BaseModel):
    action_id: str
    allowed: bool
    policy_id: str
    reason: str
    timestamp: datetime = Field(default_factory=now)


class SimulationEvent(BaseModel):
    id: str = Field(default_factory=uid)
    simulation_time: int
    event_type: str
    affected_entities: list[str]
    state_changes: dict[str, Any]


class MissionEvaluation(BaseModel):
    success: bool
    recovery_time: int
    resource_cost: int
    violations: int
    error_details: list[str]


class ScenarioConfig(BaseModel):
    """Trusted simulation configuration; action numbers are one-based plan positions."""
    profile: Literal["classic", "district"] = "classic"
    outage_count: int = Field(default=1, ge=1, le=3, strict=True)
    repair_units: int = Field(default=3, ge=0, le=3, strict=True)
    fault_mode: Literal["none", "error", "timeout"] = "none"
    fault_action: int | None = Field(default=None, ge=1, le=3, strict=True)

    @model_validator(mode="after")
    def validate_fault(self):
        if self.profile == "classic" and self.outage_count > 2:
            raise ValueError("classic profile supports at most two outages")
        if self.fault_mode == "none" and self.fault_action is not None:
            raise ValueError("fault_action requires a fault mode")
        if self.fault_mode != "none" and (self.fault_action is None or self.fault_action > self.outage_count):
            raise ValueError("fault_action must identify an action in the plan")
        return self


class MissionReport(BaseModel):
    id: str = Field(default_factory=uid)
    objective: str
    status: Literal["queued", "running", "completed", "failed", "cancelled"]
    created_at: datetime = Field(default_factory=now)
    seed: int
    scenario: ScenarioConfig = Field(default_factory=ScenarioConfig)
    planner: Literal["baseline", "mock", "ollama"] = "baseline"
    initial_state: WorldState
    detected_failure: list[str]
    plan: list[Action]
    policy_decisions: list[PolicyDecision]
    events: list[SimulationEvent]
    final_state: WorldState
    health: dict[str, bool]
    evaluation: MissionEvaluation
    audit_log_reference: str
