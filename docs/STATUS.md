# Status

## Working

- Seeded blackout scenarios with one or two failed power sources, three dependent facilities and configurable repair resources. The two-outage scenario produces two separately authorized recovery actions.
- Deterministic planner, simulated repair capability, deny-by-default policy validation, isolated execution and health evaluation. Resource exhaustion denies the affected action and preserves prior committed work.
- Reproducible action-level error and timeout injection at a selected plan position. Failed child-process mutations are discarded; prior committed actions remain in the report and audit. Configuration is persisted for restart.
- Asynchronous API missions with cancellation, isolated action execution and a one-second per-action wall-clock deadline. The CLI uses the same checkpointed runtime.
- SQL checkpoints and audit entries committed together for mission creation, proposed actions, policy decisions, action results, events and terminal state. The API resumes queued and running missions on startup. Committed simulated actions are not repeated; unfinished ones are reauthorized and retried.
- React command center with a simulation-state dependency diagram, initial/current comparison, scenario controls, mission history, cancellation, action and event timelines, and audit log; single-outage and multi-action benchmark scripts; Docker configuration and CI.

## Limits and remaining work

The simulation is still small: only two sources, three facilities and one type of repair. Failure injection covers action error, timeout and resource exhaustion, not arbitrary dynamic incidents, intermittent failures, or varied topologies. There is no model provider, AI comparison, distributed event bus, live telemetry or external infrastructure control. The deterministic planner uses fixed identifier ordering, not optimized recovery strategies; the benchmarks do not compare AI strategies and combine planning/execution latency. The policy engine is not a security boundary against malicious code in the same process. Only isolated, in-memory simulated actions can be recovered safely; this mechanism is not safe for real external side effects.

Cancellation takes effect at checkpoint boundaries and terminates the simulated action process; it cannot roll back an action already committed before the cancellation request. A timed-out child is terminated and its uncommitted state discarded. Audit records are SQL rows, not tamper-proof, and are not retained if the database itself is lost. Old reports created before durable jobs remain readable but have no separate audit trail. A host-local advisory lock prevents two configured CLI/API runtimes using the same database URL on one host; it is not a distributed lease. Do not run instances on different hosts against the same database. The API has no authentication and must remain local. PostgreSQL and Docker have not been verified here. The runtime is POSIX-only because its host lock uses `fcntl`.

Remaining DARKSTART work includes richer simulated environments and incident dynamics, stronger policy/process isolation, database migrations and retention, model-independent provider interfaces and comparative evaluation, and more complete reliability and operational testing. Distributed ownership and real-device adapters require separate designs before external operations; the larger synthetic city remains future work.

## Verification

`pytest -q`: 22 passed. `ruff check .`: passed. `npm run build --prefix frontend`: passed. `python -m benchmarks.scenarios`: ten of ten two-outage baseline runs succeeded, and the three resource/error/timeout scenarios produced the expected failed outcomes with partial state retained. Frontend build and browser interactions were verified after the command-center redesign, including a successful two-outage mission. One UI test during a concurrent frontend build timed out at the existing one-second action deadline; the failure was correctly recorded. These results do not demonstrate real-world performance.
