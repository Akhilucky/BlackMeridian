"""Reproducible baseline; wall-clock latency varies by host."""
import json
import time
from pathlib import Path

from backend.core.mission import run_blackout

results = []
for seed in range(10):
    start = time.perf_counter()
    report = run_blackout(seed)
    results.append({"seed": seed, "success": report.evaluation.success,
                    "recovery_minutes": report.evaluation.recovery_time,
                    "resource_cost": report.evaluation.resource_cost,
                    "invalid_actions": report.evaluation.violations,
                    "total_latency_ms": (time.perf_counter() - start) * 1000})
path = Path("benchmark-results.json")
path.write_text(json.dumps(results, indent=2) + "\n")
print(f"Saved {len(results)} simulated baseline results to {path}")
