# D3M13N 𖤐 CAPSULECRAFT — signal-server-engine

By **Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT**.

Modular Active-Line Telemetry & Call-State Rendering Engine: a recursive
dual-node architecture (**ZENITH-01** Clockwise Origin / **SOLAR-02**
Counterclockwise Reciprocal), monotonic duration tracking, SHA-256
hash-chained event logging, and strict separation between simulated events
and carrier-verified telecom observations.

## Live GitHub Pages interface

- Dashboard: https://supranode00.github.io/signal-server-engine/
- Runs an autonomous browser-native WebCrypto SHA-256 simulation engine
  immediately on load — 100% operational standalone, no server required.
- The uplink bar optionally connects to your cloud-deployed FastAPI daemon
  over WebSocket. Paste `https://your-daemon.example.com` and it is
  converted to `wss://your-daemon.example.com/ws/telemetry`.

## Architecture & safeguards

- **Simulated vs. verified separation:** every `SIMULATION_ENGINE` event
  enforces `"connection_verified": false`. Simulated material is labelled
  SIMULATED in the UI and is never presented as a live carrier connection.
- **No self-asserted verification:** `POST /api/observe` only records
  `connection_verified: true` when the request carries the server-side
  `OBSERVE_TOKEN` in the `X-Observe-Token` header. Without it, observed
  events are recorded as `ANDROID_TELECOM_OBSERVER_UNVERIFIED`.
- **`external_actions_enabled: false`** on every record: this system
  records and streams events only. It places no calls and contacts no
  carrier.
- **Dual-node sync:** ZENITH-01 (`CW_ORIGIN`) emits state transitions;
  SOLAR-02 (`CCW_RECIPROCAL`) mirrors reciprocal transitions with
  independent UTC timestamps and monotonic durations.
- **Persistent hash-chained ledger:** events are stored in SQLite
  (`api/storage_ledger.py`) with a JSONL mirror, and the daemon resumes
  its counter and previous hash from storage on startup.
  `GET /api/verify-chain` recomputes the full SHA-256 chain as an audit.

## Cloud daemon endpoints

| Route | Purpose |
|---|---|
| `GET /api/health` | Operational status, WS subscriber count, safeguard flags |
| `GET /api/ledger?limit=25` | Recent SHA-256 chained event records (limit 1–100) |
| `GET /api/verify-chain` | Recompute the full chain: `valid`, `verified_records`, `tip_hash` (or the broken event) |
| `POST /api/observe` | Ingest a locally observed Android Telecom / TelephonyManager state |
| `WS /ws/telemetry` | Real-time event stream for the GitHub Pages dashboard |

Call states: `IDLE DIALING RINGING CONNECTING ACTIVE HOLD DISCONNECTED FAILED`.

## Run the daemon locally

```bash
pip install -r requirements.txt
uvicorn api.daemon_server:app --host 0.0.0.0 --port 8090
# health:  http://127.0.0.1:8090/api/health
# ledger:  http://127.0.0.1:8090/api/ledger?limit=25
```

Environment variables:

- `PORT` — listen port (default `8090`; Render/Fly inject their own).
- `CORS_ORIGINS` — comma-separated allowed origins
  (default `https://supranode00.github.io` plus localhost).
- `OBSERVE_TOKEN` — secret required before any observed event can be
  recorded as verified (`CAPSULECRAFT_INGEST_TOKEN` is accepted as an
  alias; headers `X-Observe-Token` or `X-Capsulecraft-Token`). There is
  no default token. Set it in your host's secret store, never in git.
  A missing/wrong token does not reject the event — it is recorded
  UNVERIFIED.
- `LEDGER_PATH` — JSONL mirror path (default `logs/activeline_ledger.jsonl`).
- `LEDGER_DB_PATH` — SQLite ledger path
  (default `logs/capsulecraft_ledger.db`).
- `DATABASE_URL` — optional `mysql://user:pass@host:3306/db` MariaDB/MySQL
  backend via PyMySQL (env/secret store only). Implemented but **untested
  against a live MariaDB server**.

## Persistence, honestly

SQLite makes the ledger survive daemon *process* restarts, but only where
the filesystem persists: your own disk, a Render persistent disk, or a Fly
volume. **Render's free filesystem is ephemeral** — without a paid
persistent disk the database resets on redeploy/restart, exactly like the
JSONL file did. The MariaDB backend needs a database the daemon can
actually reach over the network; shared-hosting MariaDB (such as IONOS)
blocks external database connections, so a cloud daemon cannot write to
it directly. On first start with an empty database, an existing JSONL
ledger is imported once, preserving the hash chain.

## IONOS read-only bridge

`ionos_web/ionos_api_bridge.php` is a read-only HTTPS bridge for an IONOS
webspace that can reach its MariaDB service locally. Configure these
environment variables in the hosting control panel; do not commit them or
put real credentials in repository files:

- `MARIADB_HOST`, `MARIADB_PORT`, `MARIADB_DATABASE`, `MARIADB_USER`,
  `MARIADB_PASS`
- `IONOS_BRIDGE_TOKEN` — a separate high-entropy token sent as
  `X-Capsulecraft-Token`
- `CORS_ORIGINS` — comma-separated exact origins; defaults to this
  project's GitHub Pages origin

The bridge exposes authenticated `GET ?action=health` and
`GET ?action=ledger&limit=25` only. It rejects other origins, does not
allow wildcard CORS, and never accepts writes. Set a new MariaDB password
in the host's secret configuration; never reuse a password posted in chat.

## Deploy the cloud daemon

**Render:** New → Web Service → connect this repository. `render.yaml`
and the `Dockerfile` are auto-detected; `OBSERVE_TOKEN` is generated for
you — copy it from the Render dashboard for the Termux bridge.

**Fly.io:** `fly launch` (change `app` in `fly.toml` if the name is taken),
then `fly secrets set OBSERVE_TOKEN=<your-secret>` and `fly deploy`.

Then paste your daemon URL into the dashboard's uplink bar and click
**Connect Daemon**. Until a daemon is deployed, the Pages dashboard runs
in browser simulation mode and says so.

## Termux observe bridges (your own device only)

Manual bridge — pushes one state you observed on your own phone to your
own daemon. Nothing runs automatically and no telecom API is contacted:

```bash
DAEMON_URL=https://your-daemon.example.com \
OBSERVE_TOKEN=<token from your daemon host> \
bash scripts/termux_observe_bridge.sh ACTIVE
```

Automatic bridge — `scripts/android_telecom_bridge.sh` polls your own
device's call state via `termux-telephony-deviceinfo` and posts state
changes only (IDLE/RINGING/ACTIVE; never phone numbers or caller IDs,
never a fabricated latency). It requires the **Termux:API companion app**
plus `pkg install termux-api`. The Google Play Termux build has no
Termux:API companion — there the script prints `UNAVAILABLE`, exits 3,
and posts nothing; use the manual bridge instead.

```bash
DAEMON_URL=https://your-daemon.example.com \
OBSERVE_TOKEN=<token from your daemon host> \
bash scripts/android_telecom_bridge.sh          # poll loop
bash scripts/android_telecom_bridge.sh --once --dry-run   # test, no POST
```

## Watchdog workflow

`.github/workflows/daemon-watchdog.yml` runs every 15 minutes (and on
manual dispatch): it probes `GET /api/health` and `GET /api/verify-chain`
on your deployed daemon, asserts the chain is valid, and writes the
result to the job summary plus a downloadable artifact. It never commits
back to the repository. To enable it, add a repository secret
`DAEMON_HTTPS_URL` (Settings → Secrets and variables → Actions) set to
your daemon's `https://` base URL. Until then the probe is skipped with
a notice and the workflow still passes.

## Audit the ledger (cat / sed / awk)

```bash
sh scripts/audit_ledger.sh logs/activeline_ledger.jsonl
```

## Tests

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## Layout

```
api/daemon_server.py            FastAPI + WebSocket + REST daemon
api/storage_ledger.py           Persistent SQLite/MariaDB hash-chained ledger
docs/index.html                 GitHub Pages dashboard (standalone sim + uplink)
.github/workflows/deploy-pages.yml
.github/workflows/daemon-watchdog.yml
Dockerfile / render.yaml / fly.toml
scripts/audit_ledger.sh         POSIX ledger audit
scripts/termux_observe_bridge.sh    Manual one-state bridge
scripts/android_telecom_bridge.sh   Termux:API state polling bridge
tests/test_daemon.py
tests/test_storage_ledger.py
```
