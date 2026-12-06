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

Open http://127.0.0.1:5173. The command center visualizes the selected mission’s actual simulated infrastructure dependencies, lets you compare initial and current state, and shows the action plan, simulation events, audit trail and mission history. It also exposes scenario controls and cancellation. The frontend reads the API at http://127.0.0.1:8000. API documentation is at http://127.0.0.1:8000/docs. The API has no authentication and is intended for local use only. Mission creation returns HTTP 202 with a queued mission; poll its resource for status, POST `/api/missions/{id}/cancel` to cancel, and GET `/api/missions/{id}/audit` for its durable audit trail. On startup the API resumes unfinished jobs. Cancellation cannot undo a previously committed action.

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

## Multi-action scenarios and failure injection

The scenario contains two simulated power sources. The default mission fails one; choose two outages for a two-action plan. The deterministic planner repairs failed sources in identifier order, five simulated minutes and one repair unit per action. Every action is authorized against the current checkpoint. If resources run out, DEADBOLT denies the next action and the mission fails with earlier committed repairs retained.

With the API stopped, try:

```sh
python -m backend --seed 7 --outages 2 --repair-units 2
python -m backend --seed 7 --outages 2 --repair-units 1
python -m backend --seed 7 --outages 2 --repair-units 2 --fault error --fault-action 2
python -m backend --seed 7 --outages 2 --repair-units 2 --fault timeout --fault-action 2
```

The command center offers the same choices. For the API, POST a request such as:

```json
{"seed": 7, "scenario": {"outage_count": 2, "repair_units": 2, "fault_mode": "error", "fault_action": 2}}
```

`fault_mode` is `none`, `error`, or `timeout`; an error or timeout requires a one-based `fault_action` within the planned outage count. With `none`, omit `fault_action` or set it to null. Faults are deterministic simulation experiments, stored with the mission, and take effect only if that action reaches execution. The injected error or delay happens after the isolated child changes its private world copy, before it returns; the failed action's changes are discarded. There are no automatic retries after a reported error or timeout. An interrupted but uncommitted action is reauthorized and attempted again after restart, including its configured fault. The audit's `fault_armed` entry records an attempt before child execution, so an interruption may result in more than one such entry.

Run `python -m benchmarks.scenarios` for ten two-outage baseline runs plus resource exhaustion, error, and timeout cases. It writes `scenario-benchmark-results.json` with per-run outcomes and host-dependent total latency. This is a simulated reliability exercise, not a model comparison or real-world performance test.
