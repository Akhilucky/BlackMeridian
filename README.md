# BLACKMERIDIAN / DARKSTART

A local-first research prototype for simulated infrastructure recovery. OPERATION BLACKOUT uses a seeded failure, deterministic planner, independent policy checks, simulated execution, health observation, and persisted mission reports. It does not control real infrastructure or use an LLM.

## Requirements

Python 3.12+, Node.js 20+ and npm for the optional command center. SQLite is the default; PostgreSQL is optional. All commands below run from the repository root.

## Quick start

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
python -m backend --seed 7
```

The command prints a JSON report and saves its checkpoints and audit trail to `blackmeridian.db`. Run the CLI while the API is stopped: one local runtime may own the database at a time. Run another seed with `python -m backend --seed 4`. Simulation time is measured in minutes, not wall-clock time.

To run the API and frontend, in separate terminals:

```sh
uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

```sh
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. The frontend reads the API at http://127.0.0.1:8000. API documentation is at http://127.0.0.1:8000/docs. The API has no authentication and is intended for local use only. Mission creation returns HTTP 202 with a queued mission; poll its resource for status, POST `/api/missions/{id}/cancel` to cancel, and GET `/api/missions/{id}/audit` for its durable audit trail. On startup the API resumes unfinished jobs. Cancellation cannot undo a previously committed action.

## Verification and benchmarks

```sh
pytest -q
ruff check .
python -m benchmarks.blackout
cd frontend && npm run build
```

The benchmark runs ten seeded deterministic scenarios and writes `benchmark-results.json`; latency is host-dependent. It does not compare an AI planner. Report data include initial and final state, plan, policy decisions, simulation events, evaluation and audit reference. Set `DATABASE_URL` to a SQLAlchemy URL to change storage; for PostgreSQL install `pip install -e '.[postgres]'` and use `postgresql+psycopg://...`. Never commit credentials.

## Architecture

AXIOM plans against a snapshot; DEADBOLT authorizes each proposed action; VECTOR executes the simulated capability; BADLANDS owns simulated state; SPECTER computes dependent service health. SQLAlchemy atomically checkpoints the mission and audit throughout execution. Simulated actions run in a separate process with a one-second deadline. A host-local lock prevents overlapping configured runtimes; multi-host execution is unsupported. See [architecture](docs/architecture/overview.md), [decision record](docs/decisions/0001-modular-monolith.md), and [status](docs/STATUS.md).
