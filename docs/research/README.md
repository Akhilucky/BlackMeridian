# Research

`python -m benchmarks.blackout` records ten seeded single-outage deterministic runs. `python -m benchmarks.scenarios` records ten two-outage runs and three adverse cases using the checkpointed runtime. `python -m benchmarks.planners` compares the deterministic baseline with a deterministic mock over three seeds of a three-outage district. It records total latency, outcomes, cost, policy denials and action order. Neither is an AI quality comparison.

In one local run all six district trials completed at 15 simulated minutes and three units. The baseline repaired grid-a, grid-b, grid-c; the mock prioritized grid-c, which serves two critical facilities. This is a tiny fixed topology, not evidence of real-world performance. Local-model results have not been measured.
