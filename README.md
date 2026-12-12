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

The command center accepts a narrow set of text requests: `Restore simulated power`, `Restore power`, `Restore critical infrastructure`, `Restore simulated critical infrastructure`, and `Run blackout simulation`. Case, extra spaces, and trailing periods are ignored. Other requests are rejected: this is not yet an unrestricted conversational assistant, web researcher, coding agent, or self-modifying system.

Choose **Baseline** for the deterministic planner or **Mock model** for a deterministic offline model substitute that prioritizes sources serving more critical facilities. **Local model** opts into an Ollama-compatible service at the fixed loopback address `127.0.0.1:11434`. Set `BLACKMERIDIAN_OLLAMA_MODEL` to an already installed local model name (default: `llama3.2`). No model is installed or downloaded automatically. The service receives the mission objective, simulated world snapshot and capability description. A structured, bounded response is parsed as untrusted data, and every proposed action still goes through DEADBOLT. Model errors or invalid output fail the request without silently using a different planner. Planning happens before the durable mission is created; failed planning attempts are not yet saved in mission audit. The optional adapter has been exercised with a simulated service response, not a live local model.

```sh
python -m backend --profile district --outages 3 --repair-units 3 --planner mock --objective 'Restore simulated power'
python -m benchmarks.planners
```

The latter compares three seeds for the deterministic baseline and offline mock. It is not an AI benchmark. The one-second action deadline includes child-process startup and can be sensitive to host load.

## Optional Telegram messages

The Telegram bridge is **off by default**. When enabled it polls Telegram's Bot API and accepts text only from one explicitly configured private chat and its matching sender ID. It can answer `/help` and `/status`, and accept the same limited recovery text listed above. It uses the baseline planner for Telegram missions. It cannot browse, edit code, control external infrastructure, or process voice. Replies and messages travel through Telegram; do not send secrets to the bot. A stable mission ID prevents a redelivered update from launching a duplicate simulation, though a reply can be repeated after a connection failure. The bridge uses long polling and does not support an existing webhook or multiple running consumers for the same bot.

### Guided setup (recommended)

1. Create your bot with [BotFather](https://core.telegram.org/bots/tutorial). Keep its token private; do not paste it into a chat.
2. Stop any already-running BLACKMERIDIAN API. Open Terminal on your Mac and run:

   ```sh
   cd /Users/akhileshkumaravel/Documents/ChatGPT/BlackMer
   python3 -m backend.setup.telegram
   ```

3. Paste the token into the hidden terminal prompt. The setup contacts Telegram, shows your bot's username, and prints a unique pairing command. From your phone, open that bot in Telegram and send the command exactly as shown.
4. Press Enter in the Mac terminal. When asked, enter `y` only if you sent the pairing message yourself. Keep the terminal open while using the bot. Send `/help`, then `Restore simulated power` and `/status`.

The token and chat ID are kept in the running process environment, not saved by the setup tool. The guided setup starts processing after the pairing updates, so messages that were pending during pairing are not executed as missions. When you stop the process, repeat setup to reconnect. If port 8000 is already in use, stop the existing API before running setup. If Telegram reports failure, check the token and connection and ensure no other bot consumer or webhook is active. The Python package uses `certifi` for HTTPS verification; install the project dependencies with `pip install -e '.[dev]'` if it is missing. No real bot has been tested yet; the pairing flow and bot transport are covered by fakes.

### Manual environment setup

To configure the same bridge manually:

1. Create a bot through [Telegram's BotFather tutorial](https://core.telegram.org/bots/tutorial). Keep its token private; treat it like a password and do not paste it into a chat or commit it.
2. With the BLACKMERIDIAN API and any other bot consumer stopped, set `BLACKMERIDIAN_TELEGRAM_BOT_TOKEN` securely in your local process environment. Open your bot in Telegram and send `/start`.
3. Run `python -m backend.telegram --identify` locally. It prints IDs from pending private messages, not their text. Confirm the ID belongs to your own account; if other people have contacted the bot, do not assume the first ID is yours. Send a fresh `/start` if no pending ID appears. Never use a group ID.
4. Set `BLACKMERIDIAN_TELEGRAM_CHAT_ID` to your verified private ID and `BLACKMERIDIAN_TELEGRAM_ENABLED=1` in the API process environment, then start `uvicorn backend.api.main:app --host 127.0.0.1 --port 8000` from the same environment. Environment variables are not loaded automatically from `.env`. Keep the API local and keep the computer running while using the bridge.
5. Send `Restore simulated power` to the bot, then `/status`. The bot sends the mission ID and current status. The command center can show its plan and audit log.

For example, in an interactive **zsh** terminal on your Mac, after stopping the existing API, enter the token silently (it will not be echoed):

```sh
cd /Users/akhileshkumaravel/Documents/ChatGPT/BlackMer
read -rs 'BLACKMERIDIAN_TELEGRAM_BOT_TOKEN?Bot token (hidden): '
printf '\n'
export BLACKMERIDIAN_TELEGRAM_BOT_TOKEN
python -m backend.telegram --identify
```

After you verify your private chat ID, in the same terminal run:

```sh
read 'BLACKMERIDIAN_TELEGRAM_CHAT_ID?Verified private chat ID: '
export BLACKMERIDIAN_TELEGRAM_CHAT_ID
export BLACKMERIDIAN_TELEGRAM_ENABLED=1
uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

Environment variables in one terminal do not configure an already-running API in another process. The identifier command only reads pending updates and does not display message text. Only identify your own ID; do not configure another person's chat ID.

The bridge and its authorization/idempotency logic are tested against a fake transport; no real bot or Telegram delivery has been tested in this environment. To disable it, stop the API and unset `BLACKMERIDIAN_TELEGRAM_ENABLED`. Revoke a compromised token through BotFather.

In-app speech, telephone calls, web research, project creation, and supervised self-modification remain future work. Those need separate explicit integrations, identity checks and permission boundaries. A safe coding workflow would propose changes in an isolated checkout, run checks, and present a diff for review before applying or publishing them; none of that workflow is currently connected to Telegram.
