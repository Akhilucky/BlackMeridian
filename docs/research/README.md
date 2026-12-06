# Research

`python -m benchmarks.blackout` records ten seeded single-outage deterministic runs using the synchronous baseline. `python -m benchmarks.scenarios` records ten two-outage runs using the checkpointed runtime, plus resource exhaustion and injected error and timeout cases. The latter stores outcome, plan statuses, simulated recovery time, cost, policy denials, and combined wall-clock latency in `scenario-benchmark-results.json`.

Observed locally: all ten two-outage runs completed using two units over ten simulated minutes; the resource-limited run executed one repair and denied the second, while the error and timeout cases retained only the first repair. These seeds vary failure ordering, not network topology: there are only two sources. Wall-clock latency depends on the host. No model comparison or real-world performance claim is made.
