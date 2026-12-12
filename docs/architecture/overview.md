# Architecture

```text
Seeded failure → checkpoint / proposed-action audit → AXIOM plan
→ DEADBOLT decision and audit → isolated VECTOR simulated action
→ atomic BADLANDS state / event checkpoint → SPECTER health → final evaluation
```

Pydantic models define boundaries. The capability registry describes a versioned simulated repair operation. DEADBOLT checks capability, permissions, parameters, target state, resource budget, and stop flag. VECTOR checks the matching decision and state before applying it. A spawned process performs simulated mutations on a copy, with a wall-clock timeout. Only a completed result is committed. Version checks make cancellation and action results mutually exclusive at checkpoint boundaries. Queued and running missions resume after restart. SQL audit entries and snapshots are committed together. See [ADR 0002](../decisions/0002-durable-runtime.md) for guarantees and limits.

The policy engine and executor are not isolated security boundaries against malicious code in the host process. There is no real infrastructure adapter or message broker. Single-host ownership is enforced for the configured database URL; multi-host operation is not supported.

Scenario configuration can select up to two initial outages in the classic profile or three in the district profile, repair-unit availability, and a deterministic simulated error or timeout for a one-based action position. Configuration is persisted in the checkpoint and mission-created audit entry. Faults run only in the isolated child after its private mutation; failed or timed-out results are never committed. Every action is separately reauthorized against the latest committed world. These experiments do not model external side effects.


Text requests pass through a narrow deterministic command allowlist before planning. AXIOM supports the baseline, a deterministic mock, and an opt-in Ollama adapter with a fixed loopback destination, bounded JSON response and socket timeout. Model output becomes only typed proposed actions; IDs and execution status are created by trusted code, and DEADBOLT revalidates each action. Planning failures occur before job creation. The optional Telegram bridge uses Telegram long polling, verifies a configured private chat and sender, and creates baseline simulations with deterministic IDs derived from the bot fingerprint and update ID. It is disabled without explicit configuration. The bridge offers read-only bounded Wikipedia lookup on one fixed HTTPS host, separately authorized by DEADBOLT and audited without storing the question, without passing retrieved material to an execution tool. It has no shell, arbitrary web browsing, external-device adapters, or self-editing tools.


The optional guided Telegram setup requests a token through a hidden prompt, creates a random pairing code and only accepts that code from a private chat whose sender ID matches the chat ID. It verifies the bot username and requires local confirmation before enabling the bridge. It starts processing after the pairing batch to avoid treating older pending messages as commands and keeps credentials in process environment rather than writing them to a file. A code is valid only for that setup invocation; Telegram messages and any metadata travel through Telegram.


An optional macOS-only pairing store uses the Keychain backend with no plaintext fallback. A separately invoked login service writes a user LaunchAgent containing only the interpreter and project paths, then reads the saved pairing from Keychain at runtime. No service is installed automatically.
