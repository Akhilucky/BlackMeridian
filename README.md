# BLACKMERIDIAN / DARKSTART

A local-first research prototype for simulated infrastructure recovery. OPERATION BLACKOUT uses a seeded failure, deterministic planner, independent policy checks, simulated execution, health observation, and persisted mission reports. It does not control real infrastructure. An optional local language-model adapter can propose simulated recovery plans; the default remains deterministic.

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

The classic scenario contains two simulated power sources. The district profile adds a third source and four facilities, with up to three concurrent outages. The default mission fails one source. The deterministic planner repairs failed sources in identifier order, five simulated minutes and one repair unit per action. Every action is authorized against the current checkpoint. If resources run out, DEADBOLT denies the next action and the mission fails with earlier committed repairs retained.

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


## Text requests and local model planning

The command center accepts a narrow set of text requests: `Restore simulated power`, `Restore power`, `Restore critical infrastructure`, `Restore simulated critical infrastructure`, and `Run blackout simulation`. Case, extra spaces, and trailing periods are ignored. Other mission requests are rejected. Telegram separately supports bounded Wikipedia research; this is not an unrestricted conversational assistant, coding agent, or self-modifying system.

Choose **Baseline** for the deterministic planner or **Mock model** for a deterministic offline model substitute that prioritizes sources serving more critical facilities. **Local model** opts into an Ollama-compatible service at the fixed loopback address `127.0.0.1:11434`. Set `BLACKMERIDIAN_OLLAMA_MODEL` to an already installed local model name (default: `llama3.2`). No model is installed or downloaded automatically. The service receives the mission objective, simulated world snapshot and capability description. A structured, bounded response is parsed as untrusted data, and every proposed action still goes through DEADBOLT. Model errors or invalid output fail the request without silently using a different planner. Planning happens before the durable mission is created; failed planning attempts are not yet saved in mission audit. The optional adapter has been exercised with a simulated service response, not a live local model.

```sh
python -m backend --profile district --outages 3 --repair-units 3 --planner mock --objective 'Restore simulated power'
python -m benchmarks.planners
```

The latter compares three seeds for the deterministic baseline and offline mock. It is not an AI benchmark. The one-second action deadline includes child-process startup and can be sensitive to host load.

## Telegram research and persistent connection

The private Telegram bot supports natural questions such as `What is solar energy?` and `/research solar energy`. It returns up to two short passages from English Wikipedia with direct source links. This is retrieval, not an AI-written synthesis or independently verified answer. Only English Wikipedia is searched; it may not cover recent events or every question. Check sources and use specialist sources where accuracy matters. Questions are sent to Wikimedia; do not include private information. Retrieved text is untrusted data and cannot invoke BLACKMERIDIAN tools. DEADBOLT authorizes the fixed read-only research operation before it contacts Wikipedia. The audit records the decision and outcome without storing the question; successful responses include a research ID, retrievable locally at `/api/research/{id}/audit`. The bot limits research to five requests per minute per process. It also supports `/help`, `/status`, `/mission <full-id>` and the existing `Restore simulated power` mission command.

The bridge accepts only the configured private chat and matching sender ID. It is opt-in, uses Telegram long polling and has no webhooks, general web browsing, shell, project editing, voice, or real infrastructure access. Messages and responses travel through Telegram. Research requests may repeat if Telegram redelivers an update; mission creation is idempotent. Rate limits reset after a restart. The local API remains unauthenticated and must stay bound to loopback.

### Pair once and save in macOS Keychain

1. Create your bot with [BotFather](https://core.telegram.org/bots/tutorial) if you haven't already. Never share its token in a chat or commit it to Git.
2. Stop the currently running BLACKMERIDIAN API with Ctrl+C in its terminal. In an interactive Mac Terminal, run:

   ```sh
   cd /Users/akhileshkumaravel/Documents/ChatGPT/BlackMer
   python3 -m backend.setup.telegram
   ```

3. Paste the token into the hidden prompt. From your phone send the printed pairing command to the bot username displayed in Terminal. Press Enter, verify that you sent the message, and confirm pairing.
4. When asked whether to save the pairing in **macOS Keychain**, type `y`. Approve your Mac's Keychain prompt if shown. The token and private chat ID are stored together in Keychain; there is no plaintext file fallback. The program starts in the foreground; send the bot `/help` and a question to try it.
5. To use the saved pairing in a later session without re-pairing, run:

   ```sh
   cd /Users/akhileshkumaravel/Documents/ChatGPT/BlackMer
   python3 -m backend.setup.telegram --start
   ```

### Optional: start in the background at login

After saving the pairing, first stop the foreground API with Ctrl+C. Then run:

```sh
python3 -m backend.setup.telegram --install-service
```

This explicitly installs a macOS LaunchAgent at `~/Library/LaunchAgents/com.blackmeridian.telegram.plist`. It contains the Python and project paths, not your token; the process retrieves the pairing from Keychain. It starts at login and restarts after a crash while you are logged in and the Mac is awake. Keychain permissions, a locked keychain, sleep, logout, network outages or a moved project/interpreter can prevent it from working. Keep the Mac online. The service and Keychain paths have been tested with fakes, not installed or verified against a real Telegram bot in this environment.

Stop and remove the login service with `python3 -m backend.setup.telegram --uninstall-service`. This retains the Keychain pairing. After uninstalling the service and stopping any foreground bot, `python3 -m backend.setup.telegram --forget` removes the saved pairing. If service bootstrap fails, the agent file may remain; inspect it and its LaunchAgent status before removing it. A failed or unrecognized uninstall does not remove the file.

Pairing and Keychain storage require local user interaction and a Keychain-accessible macOS session. If dependencies are missing, install the project with `pip install -e '.[dev]'`. No token is required by or should be sent to the assistant. In-app speech, phone calls, project creation and supervised self-modification remain future work; see [the proposed design](docs/decisions/0004-research-and-code-changes.md).
