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
- **Hash chain survives restarts:** the daemon restores its event counter
  and previous hash from the existing JSONL ledger on startup.

## Cloud daemon endpoints

| Route | Purpose |
|---|---|
| `GET /api/health` | Operational status, WS subscriber count, safeguard flags |
| `GET /api/ledger?limit=25` | Recent SHA-256 chained event records (limit 1–100) |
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
  recorded as verified. Set it in your host's secret store, never in git.
- `LEDGER_PATH` — JSONL ledger path (default `logs/activeline_ledger.jsonl`).

## Deploy the cloud daemon

**Render:** New → Web Service → connect this repository. `render.yaml`
and the `Dockerfile` are auto-detected; `OBSERVE_TOKEN` is generated for
you — copy it from the Render dashboard for the Termux bridge.

**Fly.io:** `fly launch` (change `app` in `fly.toml` if the name is taken),
then `fly secrets set OBSERVE_TOKEN=<your-secret>` and `fly deploy`.

Then paste your daemon URL into the dashboard's uplink bar and click
**Connect Daemon**. Until a daemon is deployed, the Pages dashboard runs
in browser simulation mode and says so.

## Termux observe bridge (your own device only)

`scripts/termux_observe_bridge.sh` pushes one state you observed on your
own phone to your own daemon. Nothing runs automatically and no telecom
API is contacted by the script:

```bash
DAEMON_URL=https://your-daemon.example.com \
OBSERVE_TOKEN=<token from your daemon host> \
bash scripts/termux_observe_bridge.sh ACTIVE
```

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
docs/index.html                 GitHub Pages dashboard (standalone sim + uplink)
.github/workflows/deploy-pages.yml
Dockerfile / render.yaml / fly.toml
scripts/audit_ledger.sh         POSIX ledger audit
scripts/termux_observe_bridge.sh
tests/test_daemon.py
```
