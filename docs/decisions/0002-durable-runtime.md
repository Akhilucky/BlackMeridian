# ADR 0002: Transactional checkpoints and isolated simulated actions

Status: accepted.

Persist each mission snapshot and its associated audit entries in one SQL transaction. Use a version-checked update so cancellation and action completion cannot overwrite each other. An API startup resumes unfinished jobs; a previously committed action is not repeated, while an uncommitted action is reauthorized and retried. Cancellation marks the job terminal and discards a running child's uncommitted state. A separate spawned process enforces the capability's wall-clock timeout and contains all simulation mutations until the result is checkpointed.

This design depends on actions having no external side effects. It does not provide exactly-once execution for real systems. A host-local advisory lock prevents overlapping local runtime processes for the same configured database URL; it does not provide distributed ownership. PostgreSQL is not yet tested. The log is durable with the database, not tamper-proof or independently replicated. An external adapter requires an explicit idempotency/reconciliation and distributed-ownership design before it can be used.
