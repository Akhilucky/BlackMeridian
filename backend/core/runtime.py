"""Checkpointed local mission runtime. Only simulated, side-effect-free adapters are supported."""
import multiprocessing
import threading
import time
from collections.abc import Callable

from backend.axiom.commands import validate_objective
from backend.axiom.model import MockModel, OllamaModel, model_plan
from backend.axiom.planner import DeterministicPlanner
from backend.badlands.world import blackout
from backend.core.mission import OBJECTIVE
from backend.core.models import Action, MissionEvaluation, MissionReport, PolicyDecision, ScenarioConfig, WorldState, uid
from backend.core.persistence import ReportStore
from backend.deadbolt.policy import authorize
from backend.specter.telemetry import health
from backend.vector.execution import execute
from backend.vector.registry import REGISTRY

TERMINAL = {"completed", "failed", "cancelled"}


def new_mission(seed: int, scenario: ScenarioConfig | None = None,
                objective: str | None = None, planner: str = "baseline",
                mission_id: str | None = None) -> MissionReport:
    scenario = scenario or ScenarioConfig()
    objective = validate_objective(objective) if objective is not None else OBJECTIVE
    mission_id = mission_id or uid()
    world, failure = blackout(seed, scenario.outage_count, scenario.repair_units, scenario.profile)
    if planner == "baseline":
        actions = DeterministicPlanner().plan(mission_id, world.model_copy(deep=True))
    elif planner in ("mock", "ollama"):
        adapter = MockModel() if planner == "mock" else OllamaModel()
        actions = model_plan(adapter, objective, world, mission_id)
    else:
        raise ValueError("Unknown planner")
    return MissionReport(id=mission_id, seed=seed, scenario=scenario, planner=planner, objective=objective, status="queued",
        initial_state=world.model_copy(deep=True), detected_failure=list(world.active_incidents),
        plan=actions, policy_decisions=[], events=[failure], final_state=world,
        health=health(world), evaluation=MissionEvaluation(success=False, recovery_time=0,
        resource_cost=0, violations=0, error_details=[]), audit_log_reference=f"mission:{mission_id}")


def evaluate(report: MissionReport, status: str, error: str | None = None) -> None:
    report.health = health(report.final_state)
    errors = report.evaluation.error_details
    if error:
        errors.append(error)
    report.evaluation = MissionEvaluation(
        success=status == "completed" and all(report.health[e.id] for e in report.final_state.entities
                                               if e.critical) and not errors,
        recovery_time=report.final_state.time,
        resource_cost=report.initial_state.resources["repair_units"] - report.final_state.resources["repair_units"],
        violations=sum(not d.allowed for d in report.policy_decisions), error_details=errors)
    report.status = status  # type: ignore[assignment]
    if status == "completed" and not report.evaluation.success:
        report.status = "failed"


def _child(action_json: str, decision_json: str, world_json: str, connection, fault_mode: str) -> None:
    try:
        action = Action.model_validate_json(action_json)
        decision = PolicyDecision.model_validate_json(decision_json)
        world = WorldState.model_validate_json(world_json)
        event = execute(action, decision, world)
        # Faults occur after mutating the child copy, before its result can be committed.
        if fault_mode == "error":
            raise RuntimeError("injected simulated action failure")
        if fault_mode == "timeout":
            time.sleep(10)
        connection.send(("ok", action.model_dump_json(), world.model_dump_json(), event.model_dump_json()))
    except Exception as exc:
        connection.send(("error", f"{type(exc).__name__}: {exc}"))
    finally:
        connection.close()


def isolated_execute(action: Action, decision: PolicyDecision, world: WorldState,
                     timeout: float, interrupted: Callable[[], bool], fault_mode: str = "none"):
    """Discard all child state on timeout or cancellation; no external effects are supported."""
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_child, args=(action.model_dump_json(), decision.model_dump_json(),
                                                   world.model_dump_json(), sender, fault_mode))
    process.start()
    sender.close()
    deadline = time.monotonic() + timeout
    try:
        while True:
            if interrupted():
                return ("interrupted",)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return ("timeout",)
            if receiver.poll(min(0.05, remaining)):
                try:
                    return receiver.recv()
                except EOFError:
                    return ("error", "execution process exited without a result")
            if not process.is_alive():
                return ("error", "execution process exited without a result")
    finally:
        if process.is_alive():
            process.terminate()
        process.join(timeout=1)
        if process.is_alive():
            process.kill()
            process.join()
        receiver.close()


class MissionRuntime:
    def __init__(self, store: ReportStore):
        self.store = store
        self.shutdown = threading.Event()
        self._lock = threading.Lock()
        self._threads: dict[str, threading.Thread] = {}

    def create(self, seed: int, scenario: ScenarioConfig | None = None,
               objective: str | None = None, planner: str = "baseline",
               mission_id: str | None = None) -> MissionReport:
        report = new_mission(seed, scenario, objective, planner, mission_id)
        entries = [("mission_created", {"seed": seed, "scenario": report.scenario.model_dump(),
                                                   "objective": report.objective, "planner": report.planner}),
                   ("simulation_failure", report.events[0].model_dump(mode="json"))]
        entries.extend(("action_proposed", action.model_dump(mode="json")) for action in report.plan)
        self.store.create_job(report, entries)
        return report

    def start(self, mission_id: str) -> None:
        with self._lock:
            if mission_id in self._threads and self._threads[mission_id].is_alive():
                return
            thread = threading.Thread(target=self._run_safely, args=(mission_id,), daemon=True)
            self._threads[mission_id] = thread
            thread.start()

    def resume(self) -> None:
        for mission_id in self.store.pending():
            self.start(mission_id)

    def stop(self) -> None:
        self.shutdown.set()
        with self._lock:
            threads = list(self._threads.values())
        for thread in threads:
            thread.join(timeout=3)

    def cancel(self, mission_id: str) -> MissionReport | None:
        while (job := self.store.job(mission_id)) is not None:
            report, version = job
            if report.status in TERMINAL:
                return report
            evaluate(report, "cancelled", "Mission cancelled by user")
            if self.store.checkpoint(report, version, [("mission_cancelled", {})]):
                return report
        return None

    def _run_safely(self, mission_id: str) -> None:
        try:
            self.run(mission_id)
        except Exception as exc:
            # Record unexpected runtime errors rather than silently losing the mission.
            while (job := self.store.job(mission_id)) is not None:
                report, version = job
                if report.status in TERMINAL:
                    return
                message = f"Runtime error: {type(exc).__name__}: {exc}"
                evaluate(report, "failed", message)
                if self.store.checkpoint(report, version, [("mission_failed", {"error": message})]):
                    return

    def run(self, mission_id: str) -> None:
        from backend.core.models import SimulationEvent

        while not self.shutdown.is_set():
            job = self.store.job(mission_id)
            if job is None or job[0].status in TERMINAL:
                return
            report, version = job
            if report.status == "queued":
                report.status = "running"
                self.store.checkpoint(report, version, [("mission_started", {})])
                continue
            action = next((a for a in report.plan if a.status == "proposed"), None)
            if action is None:
                evaluate(report, "completed")
                self.store.checkpoint(report, version, [("mission_finished", {"status": report.status})])
                continue
            decision = authorize(action, report.final_state, frozenset({"simulation.repair"}))
            report.policy_decisions.append(decision)
            if not decision.allowed:
                action.status = "denied"
                evaluate(report, "failed", decision.reason)
            if not self.store.checkpoint(report, version, [("policy_decision", decision.model_dump(mode="json"))]):
                continue
            if not decision.allowed:
                continue
            current = self.store.job(mission_id)
            if current is None or current[0].status in TERMINAL:
                return
            report, version = current
            action = next(a for a in report.plan if a.id == decision.action_id)
            timeout = REGISTRY[action.capability_id].timeout_seconds
            def interrupted() -> bool:
                current_job = self.store.job(mission_id)
                return self.shutdown.is_set() or current_job is None or current_job[0].status in TERMINAL
            action_number = report.plan.index(action) + 1
            fault_mode = (report.scenario.fault_mode
                          if report.scenario.fault_action == action_number else "none")
            if fault_mode != "none":
                if not self.store.checkpoint(report, version, [("fault_armed", {
                    "action_id": action.id, "action_number": action_number, "mode": fault_mode})]):
                    continue
                current = self.store.job(mission_id)
                if current is None or current[0].status in TERMINAL:
                    return
                report, version = current
                action = report.plan[action_number - 1]
            result = isolated_execute(action, decision, report.final_state, timeout, interrupted, fault_mode)
            if result[0] == "interrupted":
                return
            if result[0] == "ok":
                updated = Action.model_validate_json(result[1])
                report.plan[report.plan.index(action)] = updated
                report.final_state = WorldState.model_validate_json(result[2])
                event = SimulationEvent.model_validate_json(result[3])
                report.events.append(event)
                evaluate(report, "running")
                entries = [("action_executed", updated.model_dump(mode="json")),
                           ("simulation_event", event.model_dump(mode="json"))]
            else:
                action.status = "failed"
                message = "Action timed out" if result[0] == "timeout" else f"Action failed: {result[1]}"
                action.result = {"error": message}
                evaluate(report, "failed", message)
                entries = [("action_failed", {"action_id": action.id, "error": message})]
            self.store.checkpoint(report, version, entries)
