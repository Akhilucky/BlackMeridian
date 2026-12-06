# Architecture

The synchronous modular monolith executes a mission as follows:

```text
Seeded failure → snapshot → AXIOM deterministic planner → DEADBOLT decision
→ VECTOR simulated repair → BADLANDS state → SPECTER health → evaluation → SQL report
```

Pydantic models define the boundaries. The capability registry describes a versioned simulated repair operation. DEADBOLT checks capability, permissions, parameters, target state, resource budget, and stop flag on every action. VECTOR checks the decision belongs to the action and rechecks state before applying it. Events and decisions are retained in the mission report. The API and CLI persist the same report structure.

The policy engine and executor are in-process Python modules, not isolated security boundaries against malicious code running in the same process. The system exposes no real infrastructure adapter. The current event list is a report history, not a message broker. Simulation state is in memory during a synchronous run; only completed reports persist. See status for limitations.
