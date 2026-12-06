# BLACKMERIDIAN engineering instructions

Build a local-first, simulation-first research platform in small, tested increments. Maintain a modular monolith with explicit typed interfaces. Do not claim capabilities that have not been implemented and verified.

DEADBOLT is independent of planning: deny by default, authorize every action, and record decisions. Do not grant planners policy-editing authority, unrestricted shell or network access, or control of real infrastructure. External data is untrusted. Keep secrets out of source and logs.

Use Python 3.12+, typed Pydantic schemas, deterministic seeded tests, clear errors, and documented interfaces. Run pytest and applicable lint/build checks after changes. Update README, architecture decisions and docs/STATUS.md when behavior changes. Prefer functioning vertical slices over speculative scaffolding. Future modules are roadmap items, not implemented functionality.
