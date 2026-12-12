# ADR 0003: Restricted planning and opt-in messaging

Status: accepted.

Separate the planner's proposed actions from policy and execution. A typed adapter contract allows a deterministic mock and an optional Ollama-compatible local model. The latter uses a fixed loopback endpoint with a bounded response and socket timeout; its output is untrusted. The runtime assigns action IDs and status and DEADBOLT checks every action against current simulation state. Invalid model output fails before mission creation rather than falling back silently. A small exact command allowlist prevents unsupported free text from being interpreted as permission to perform other work.

Telegram is an optional transport hosted in the API process. It polls only Telegram's fixed HTTPS host, is disabled by default, and requires a bot token plus an explicitly configured private chat ID matching the sender. The only side effect it can request is an existing baseline simulated mission. A deterministic mission ID makes duplicate update delivery idempotent at the database primary key. Replies can be delivered more than once, and invalid/failed model planning is not yet durably audited. Bot credentials remain environment secrets. We have tested transport behavior with fakes, not a real Telegram bot or real local model.

Alternatives included granting a language model shell and network tools or automatically modifying the repository. Those would expand the trust boundary beyond the current simulated runtime. Web research, project generation, calls, and supervised code changes need separate threat models, scoped capabilities, authentication, approval and recovery designs.
