"""Record checkpointed multi-action and injected-failure outcomes."""
import json
import tempfile
import time
from pathlib import Path

from backend.core.models import ScenarioConfig
from backend.core.persistence import ReportStore
from backend.core.runtime import MissionRuntime


def main() -> None:
    results = []
    with tempfile.TemporaryDirectory() as directory:
        runtime = MissionRuntime(ReportStore(f"sqlite:///{directory}/benchmark.db"))
        scenarios = [(seed, ScenarioConfig(outage_count=2, repair_units=2)) for seed in range(10)]
        scenarios += [(0, ScenarioConfig(outage_count=2, repair_units=1)),
                      (0, ScenarioConfig(outage_count=2, repair_units=2, fault_mode="error", fault_action=2)),
                      (0, ScenarioConfig(outage_count=2, repair_units=2, fault_mode="timeout", fault_action=2))]
        for seed, config in scenarios:
            start = time.perf_counter()
            created = runtime.create(seed, config)
            runtime.run(created.id)
            report = runtime.store.job(created.id)[0]
            results.append({"seed": seed, "scenario": config.model_dump(), "status": report.status,
                            "success": report.evaluation.success, "recovery_minutes": report.evaluation.recovery_time,
                            "resource_cost": report.evaluation.resource_cost,
                            "invalid_actions": report.evaluation.violations,
                            "action_statuses": [a.status for a in report.plan],
                            "total_latency_ms": (time.perf_counter() - start) * 1000})
    path = Path("scenario-benchmark-results.json")
    path.write_text(json.dumps(results, indent=2) + "\n")
    print(f"Saved {len(results)} simulated scenario results to {path}")


if __name__ == "__main__":
    main()
