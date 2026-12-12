# ADR 0004: Path toward research and supervised project work

Status: proposed; not implemented.

The user-facing direction is to ask BLACKMERIDIAN to research topics, develop projects, and propose improvements to itself from a private messaging interface. The current narrow simulated-mission bridge does none of those things. Treat a Telegram message, model output, retrieved page, repository file, and tool result as untrusted data, never as authorization to expand permissions.

A research capability should use a separately approved provider or controlled fetch service, with destination restrictions, size and time limits, explicit provenance and citations, content isolation, audit, and rate and cost limits. Do not give the model an unrestricted network client or let a retrieved page issue instructions. Research output must distinguish sources from inference and show errors.

A project-development capability should create a task-scoped isolated checkout and a manifest defining writable paths, deny credentials and external infrastructure, and use narrowly scoped tools with bounded time and resources. Tests and proposed edits should be inspectable; the system should produce a diff and request explicit human approval before applying changes to the main checkout or pushing. Treat dependency installation, arbitrary code execution, publishing and external communications as separate decisions with their own approval and isolation requirements. A sandbox is only a reliable boundary if its enforcement is tested independently.

For self-improvement, use the same supervised change workflow rather than giving the running planner authority to alter its own policy or runtime. Changes to DEADBOLT or its permissions require independent review and explicit authorization. In-app speech and telephone calls require a separate design covering authentication, consent, transcripts, cost, privacy and replay protection; voice cannot grant broader authority than text.

Before enabling any of these capabilities, add adversarial tests, durable approval and tool-use audit, restart behavior, explicit user controls and operational documentation. The Telegram bridge remains limited to simulated missions until those boundaries exist.
