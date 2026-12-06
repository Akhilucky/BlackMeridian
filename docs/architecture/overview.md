# Architecture

```text
Seeded failure → checkpoint / proposed-action audit → AXIOM plan
→ DEADBOLT decision and audit → isolated VECTOR simulated action
→ atomic BADLANDS state / event checkpoint → SPECTER health → final evaluation
```

Pydantic models define boundaries. The capability registry describes a versioned simulated repair operation. DEADBOLT checks capability, permissions, parameters, target state, resource budget, and stop flag. VECTOR checks the matching decision and state before applying it. A spawned process performs simulated mutations on a copy, with a wall-clock timeout. Only a completed result is committed. Version checks make cancellation and action results mutually exclusive at checkpoint boundaries. Queued and running missions resume after restart. SQL audit entries and snapshots are committed together. See [ADR 0002](../decisions/0002-durable-runtime.md) for guarantees and limits.

The policy engine and executor are not isolated security boundaries against malicious code in the host process. There is no real infrastructure adapter or message broker. Single-host ownership is enforced for the configured database URL; multi-host operation is not supported.

Scenario configuration can select one or two initial outages, repair-unit availability, and a deterministic simulated error or timeout for a one-based action position. Configuration is persisted in the checkpoint and mission-created audit entry. Faults run only in the isolated child after its private mutation; failed or timed-out results are never committed. Every action is separately reauthorized against the latest committed world. These experiments do not model external side effects.
