# Status

## Working

- Seeded classic and district simulations: up to two or three failed power sources respectively, dependent facilities, constrained repair units and deterministic action-level fault injection.
- Baseline deterministic planner, critical-facility-prioritizing deterministic mock, and a provider-independent proposal interface with an optional local Ollama-compatible adapter. Untrusted proposals are bounded and separately authorized before simulated execution.
- Narrow text commands for simulated power recovery in the command center and API. The Telegram bridge additionally supports bounded English Wikipedia research with attributed passages and links. DEADBOLT decisions and outcomes are audited without saving the question.
- Optional private Telegram long-poll bridge, disabled by default, with one-time-code pairing, opt-in macOS Keychain storage, and an optional macOS login service. It accepts only the configured private chat and sender, supports `/help`, `/status` and the narrow simulated recovery commands, and uses idempotent mission IDs for redelivered updates.
- Mission cancellation, isolated simulated action timeout, checkpoint recovery, SQL mission audit, API, CLI, command center and baseline/mock benchmark.

## Limits and remaining work

The mock is deterministic and is not a language model. The local-model adapter has only been tested with a fake service. The previous Telegram bridge was paired by the user, but the new research, Keychain, and login-service integration has only been tested with fakes; no live local model was tested. Telegram HTTPS certificate validation was verified against Telegram using the bundled CA certificates, without a bot token. Failed planning happens before mission persistence and is not durably audited. Telegram replies may be duplicated after transport failures. Wikipedia research retrieves short passages, not synthesized AI answers or general web search. Questions are sent to Wikimedia. There is no general conversation, project creation, code editing, in-app voice, phone call capability, external infrastructure control, dynamic incident generation or autonomous self-improvement. Phone and voice require separate integrations and authentication. Telegram text uses the baseline planner.

The district remains a small fixed topology with one repair capability, not the target city. The optional local model receives the objective and simulated state; it uses a socket timeout, not a hard end-to-end planning deadline. The policy engine is not a security boundary against malicious code in the host process. Only isolated, in-memory simulated actions can be recovered safely; this is not safe for real external side effects. The planner benchmark compares only the baseline and deterministic mock; it makes no AI performance claim.

Cancellation cannot roll back a previously committed action. The one-second action timeout includes process startup and can be sensitive to host load. SQL audit is not tamper-proof. A host-local lock does not provide distributed ownership. The API is unauthenticated and must stay local. PostgreSQL and Docker remain unverified; the runtime currently requires POSIX `fcntl`.

Remaining work includes broader source coverage, independently evaluated research synthesis, project capability adapters, isolated and supervised code-change workflows, model evaluation, richer simulations, in-app speech and phone integration, stronger process isolation, migrations, retention, and operational testing.

## Verification

`pytest -q`: 64 passed. `ruff check .` and `npm run build --prefix frontend`: passed. A three-outage district mission using the mock planner also completed through the local interface. The test suite checks mock planning, district recovery, invalid and unauthorized model proposals, private Telegram authorization, message redelivery idempotency, and mocked transport behavior. The existing ten-seed blackout benchmark and a six-run baseline/mock district benchmark cover only simulations. Results are not real-world performance claims.

A live, non-sensitive Wikipedia query for solar energy returned two sources. Keychain and LaunchAgent installation were not exercised against the real system; the service is opt-in and only runs while the user is logged in and the Mac is awake.
