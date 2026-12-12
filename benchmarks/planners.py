"""Compare the conventional baseline and deterministic mock; no AI quality claim."""
import json
import tempfile
import time
from pathlib import Path

from backend.core.models import ScenarioConfig
from backend.core.persistence import ReportStore
from backend.core.runtime import MissionRuntime


def main():
    results = []
    with tempfile.TemporaryDirectory() as directory:
        runtime = MissionRuntime(ReportStore(f"sqlite:///{directory}/benchmark.db"))
        config = ScenarioConfig(profile="district", outage_count=3, repair_units=3)
        for seed in range(3):
            for planner in ("baseline", "mock"):
                start = time.perf_counter()
                created = runtime.create(seed, config, "Restore simulated power", planner)
                runtime.run(created.id)
                report = runtime.store.job(created.id)[0]
                results.append({"seed": seed, "planner": planner, "status": report.status,
                    "success": report.evaluation.success, "resource_cost": report.evaluation.resource_cost,
                    "recovery_minutes": report.evaluation.recovery_time,
                    "policy_denials": report.evaluation.violations,
                    "targets": [a.parameters.get("target") for a in report.plan],
                    "total_latency_ms": (time.perf_counter() - start) * 1000})
    Path("planner-benchmark-results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"Saved {len(results)} simulated planner trials to planner-benchmark-results.json")


if __name__ == "__main__":
    main()
