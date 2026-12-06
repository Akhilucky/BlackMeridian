# Status

## Working

- Seeded blackout scenario with two power sources, three facilities, dependencies and constrained repair resources.
- Deterministic planner, simulated repair capability, deny-by-default policy validation, simulated execution and health evaluation.
- Asynchronous API missions with cancellation, isolated action execution and a one-second per-action wall-clock deadline. The CLI uses the same checkpointed runtime.
- SQL checkpoints and audit entries committed together for mission creation, proposed actions, policy decisions, action results, events and terminal state. The API resumes queued and running missions on startup. Committed simulated actions are not repeated; unfinished ones are reauthorized and retried.
- React command center, mission history, cancellation button, audit timeline, ten-seed baseline benchmark, Docker configuration and CI.

## Limits and remaining work

The simulation is small, with only one repair action per scenario. There is no model provider, AI comparison, distributed event bus, live telemetry or external infrastructure control. The planner is deterministic; the benchmark does not compare AI strategies and combines planning/execution latency. The policy engine is not a security boundary against malicious code in the same process. Only isolated, in-memory simulated actions can be recovered safely; this mechanism is not safe for real external side effects.

Cancellation takes effect at checkpoint boundaries and terminates the simulated action process; it cannot roll back an action already committed before the cancellation request. A timed-out child is terminated and its uncommitted state discarded. Audit records are SQL rows, not tamper-proof, and are not retained if the database itself is lost. Old reports created before durable jobs remain readable but have no separate audit trail. A host-local advisory lock prevents two configured CLI/API runtimes using the same database URL on one host; it is not a distributed lease. Do not run instances on different hosts against the same database. The API has no authentication and must remain local. PostgreSQL and Docker have not been verified here. The runtime is POSIX-only because its host lock uses `fcntl`.

Remaining DARKSTART work includes broader multi-action scenarios and failure injection, stronger policy/process isolation, durable multi-host ownership if ever needed, real migrations and retention policies, model-independent provider interfaces and comparative evaluation, and more complete reliability and operational testing. Full roadmap targets such as the synthetic city and real-device adapters are future work.

## Verification

`pytest -q`: 13 passed. `ruff check .`: passed. `npm run build --prefix frontend`: passed. Earlier ten-seed baseline: 10/10 simulated runs succeeded with no policy denials. These results do not demonstrate real-world performance.
