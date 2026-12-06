# ADR 0001: Simulation-first modular monolith

Status: accepted.

Use Python modules and typed messages for the initial vertical slice, with SQLAlchemy-backed report storage and an HTTP API. A deterministic planner gives a repeatable baseline without model costs. SQLite supports a one-command local demo; the same SQLAlchemy table supports PostgreSQL with its driver.

Alternatives included microservices and a model-driven planner. They add operational complexity and nondeterminism before the recovery loop is validated. This design does not provide process isolation or interrupted-run recovery; these must be designed before connecting external systems.
