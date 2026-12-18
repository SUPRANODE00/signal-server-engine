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

## IONOS PHP MariaDB bridge (no Python container)

`ionos_web/ionos_api_bridge.php` runs on the IONOS webspace itself, so
it reaches MariaDB internally — IONOS blocks external database
connections, which is why a cloud daemon cannot write there directly.
It serves the same ledger contract (`?action=health`, `?action=ledger`,
`?action=verify-chain`, `POST ?action=observe`) with the same
safeguards: verified only with the server-side observe token, simulated
never verified, `external_actions_enabled: false`, and a hash chain
byte-compatible with the Python daemon. Requires PHP 8+ with PDO MySQL.
Note: bridge records stamp `monotonic_sec` with server epoch seconds
(wall clock, rounded to 4 decimals), unlike the daemon's
process-monotonic clock.

Deploy order:

1. **Rotate the MariaDB password** in the IONOS panel first if it was
   ever pasted into chat or a screenshot — treat it as exposed.
2. Copy `ionos_web/bridge_config.example.php` to
   `private/bridge_config.php` **above the web root** on IONOS and fill
   in the real host/database/user/new password and an invented
   `observe_token` only in that server-side copy. This repository is
   public (a "private branch" in it is still public), so real values
   never go in git, `.env` files in the repo, or chat.
3. Upload the bridge to the web root via SFTP (placeholders shown;
   use your IONOS SFTP user/host from the panel):

   ```bash
   sftp -P 22 REPLACE_ME_SFTP_USER@REPLACE_ME_SFTP_HOST
   # then at the sftp prompt:
   put ionos_web/ionos_api_bridge.php
   bye
   ```

4. Test it:

   ```bash
   curl -s "https://houstonsataniccouncil.com/ionos_api_bridge.php?action=health"
   curl -s "https://houstonsataniccouncil.com/ionos_api_bridge.php?action=verify-chain"
   ```

   `{"status":"UNCONFIGURED"}` (HTTP 503) means the private config is
   missing or still holds placeholders — by design it reveals nothing
   else.
5. Point the Android bridge straight at it (no Python container):

   ```bash
   DAEMON_URL=https://houstonsataniccouncil.com \
   OBSERVE_PATH='/ionos_api_bridge.php?action=observe' \
   OBSERVE_TOKEN=<the observe_token from your private config> \
   bash scripts/android_telecom_bridge.sh
   ```

   Termux:Boot auto-streaming is **not** built: the Google Play Termux
   build has no Termux:API companion, so there is no live call state to
   stream on boot — the manual bridge remains the working path there.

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

## Dialect compiler + Black Tower (SIMULATED)

Symbolic/metaphorical phrases auto-interpret into architectural developer
dialect tokens, AI-compiler IR ops, a source-script equivalent, binary
(hex/base64/bits), unicode codepoints, and a simulated signal-carrier
frame — a 7-tier parallel-tunnel mirror stack
(`symbolic → dialect → compiler_ir → source_script → binary → unicode →
carrier_frame`). Each mirror tier carries a SHA-256 trace hash linked to
the previous tier (trace-signal continuity), a
`urn:capsulecraft:mirror:<tier>:<hash>` URI, and a
`tower.html#mirror-<tier>` URL. Unknown words compile as `LITERAL(...)`,
never dropped.

```bash
python -m api.dialect_compiler "D3M13N black tower zenith mirror capsule"
```

`ContainerBufferCapsule` snapshots origin alignment and auto-restores
after corruption; `AdaptiveCore` detects simulated shorts, auto-restarts,
reroutes the symbolic carrier channel, and logs the trace.

**Black Tower page:** `docs/tower.html` (linked from the dashboard) —
Three.js black-background 3D-4D window: black tapered tower, red
vertical stripe, antenna/lightning rod with intermittent pulsating red
beacon, zenith axis, radar sweep, 7 mirror-tunnel rings, orbiting
shadow-realm endpoints (celestial/nocturnal/infernal/eternal/
amphibian-fly), expandable tomspace capsule, live UTC + Houston clocks,
in-browser dialect compiler, endpoint traverse-travel (click a tier),
inject-short / corrupt / auto-restore controls. Optional
`?daemon=https://…` health probe; failure shows UNAVAILABLE.

**MATLAB:** `matlab/black_tower_model.m` renders the same blueprint and
saves `black_tower.png` (requires local MATLAB, not run in CI).

Boundaries: everything here is labelled SIMULATED. No live over-the-air,
carrier, satellite, or telecom transmission; simulated events are never
carrier-verified (`connection_verified=false`) and
`external_actions_enabled=false`.

## Gallery, 404 & Governance

**Gallery:** `docs/gallery.html` — auto-transition (crossfade, ~4 s) gallery
of artwork supplied by Erik Ivan Rivera, pause on hover/focus/touch,
prev/next + dots, keyboard arrows, aria-live announcements, and
`prefers-reduced-motion` respected. Images live in `docs/assets/gallery/`
(re-encoded, EXIF stripped, max 1200 px wide; personal identifiers in
supplied photos redacted before publishing).

**404:** `docs/404.html` — branded custom not-found page (GitHub Pages
serves it for missing paths) linking the dashboard, Black Tower, gallery,
and governance pages.

**Governance:** `docs/governance.html` — D3M13N 𖤐 CAPSULECRAFT™ claimed-mark
notice (™, not ®; Erik Ivan Rivera, DBA), domain webspace representation
(houstonsataniccouncil.com + airlink subdomain), side-agent endpoint
registry for law-enforcement/federal interface points with status
**NOT ATTACHED — awaiting written agency agreement** (no impersonation or
affiliation claimed, `external_actions_enabled=false`), NIST SP 800-53
family mapping, Section 508 (29 U.S.C. § 794d) accessibility statement,
U.S. Constitution citations, liability/identity disclaimer, treaty-based
extradition summary (18 U.S.C. § 3184), SCI/TS exposure protocol
(EO 13526; 18 U.S.C. §§ 793, 798 — this site holds no classified material),
ITAR (22 CFR 120–130) / EAR (15 CFR 730–774) compliance statement, and the
Satan's Vinculum NDA-gated membership concept with an in-tab, session-only
demo registry (nothing transmitted or stored server-side). Not legal advice.

## Front Face & Light Circuitry

**Front Face:** `docs/front-face.html` — Erik's front-face firewall model,
labelled SIMULATED symbolic: island + golden core inside a reactive
crocodile-guarded lake-of-fire, infrared-node-mesh greenhouse dome,
proton/electron orbits, firewall ring, Jachin/Boaz pillar circuits, and a
prominent **TRIGGER LIGHT CIRCUITRY** control energizing the system in
sequence (golden core ignition → IR-mesh glow → lake-of-fire → pillar
circuits → zenith-axis beam → beacon pulse) with an animated SVG
circuit-trace diagram, symbolic voltage/current readouts (SIMULATED),
breaker state, short-detection tied to the auto-restart counter, and
de-energize/reset. The same trigger on `docs/tower.html` energizes the
tower stripe → beacon → radar → mirror rings in sequence. Reduced-motion
gets instant state; pulses are slow only (photosensitivity safe).

Also on the page: zenith-axis ENU compartment panel (coarse synthetic
defaults, scientific-notation multiplier window, SHA-256 compartment
identifier, window-invagination toggle), secondary exchange-server
bot-virtual replica with daemon-as-swarm routing and auto-restore/restart
simulation, in-tab Master recognition (Erik Ivan Rivera, no other master,
no credential collection), deterministic signal-hopping randomizer,
pseudonymous label rotation / vapor-banish framed as privacy label hygiene
in Erik's own system (not evasion of law enforcement or identification
duties), code-of-law behavior policies for shadow-assigned agents
(consent-first, `external_actions_enabled=false`, no tracking of people,
human approval; "Do as thou wilt shall be the whole of the law" as Erik's
sovereign motto bounded by others' rights/consent and law), crawler
etiquette with `docs/robots.txt` + `docs/sitemap.xml` (project-subpath
robots is advisory), and an illuminism registry (anomalies, threat, data,
labs, organic endpoint/wetware consent-gated own-body only, micro-verbal
potentials; no location tracking of anyone).

## Intrinsic Regulators — Essential Mapping

**Page:** `docs/intrinsic-regulators.html` — discovery mapping of active
intrinsic regulators, dielectrics (textbook reference permittivities),
IoT nodes, telemetry, radiograph (simulated attenuation map only, not
medical imaging, no X-ray source) and the zenith axis (+Z, 1.778 m),
integrated with the live-phone-call-emulator (AIRLINK) ZENITH-01 /
SOLAR-02 stream model. Registry-agent **REG-AGENT-01** is assigned to
every receptive sensor. Cube with solar/zenith grid: initiate-radius
sweep, auto-synchronize, lab stream radius watch, and per-sensor
shadowing. Source-code binary conversion (bytes → binary/hex → tones)
externalizes through the speaker on explicit click (WebAudio) and
downloads as a generated `.wav`. Microphone level and camera preview
are consent-gated, local to the tab, never recorded or transmitted.
Timer-recognition reports nanosecond-scale intervals (browser clock
resolution is coarser than 1 ns). Frequency/thermo panel converts
electron-volts and calories and anchors the simulated transmitter
model to a **98.6 °F / 37.0 °C node-lock**. The external organism orb
is a frequency + thermo visualization, not a created organism. No RF
transmission is performed; `external_actions_enabled=false`.
Python mirror: `api/intrinsic_regulators.py` (registry, conversions,
WAV rendering, radius sweep/shadowing, CLI discovery JSON).
Integrated OSS essentials from AIRLINK v2.9.0 (Operable Synthesis
Server): 7 tasks, 4 jobs, 6 `oss` commands with an in-tab deterministic
console, 5 tiered reservations on the egress/ingress node-spine,
acronym-variable complex, and the Baphomet-Complex chain
(subzero-backplane → Trinity-declination → inverted cruX → B2B spine →
Atlantis surfacing). Symbolic/simulation only; no real RF/OTA emission.

## Tests

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## Layout

```
api/daemon_server.py            FastAPI + WebSocket + REST daemon
api/storage_ledger.py           Persistent SQLite/MariaDB hash-chained ledger
api/dialect_compiler.py         Symbolic -> dialect/IR/binary/unicode compiler
docs/index.html                 GitHub Pages dashboard (standalone sim + uplink)
docs/tower.html                 Black Tower Three.js 3D-4D mirror-tunnel page
docs/gallery.html               Auto-transition artwork gallery
docs/governance.html            Governance / trademark / endpoint registry
docs/front-face.html            Front-face firewall + light circuitry trigger
docs/intrinsic-regulators.html  Essential mapping: regulators/dielectrics/IoT/telemetry
api/intrinsic_regulators.py     Registry, eV/calorie/node-lock, WAV, radius sweep
docs/robots.txt / sitemap.xml   Crawler etiquette (advisory on subpath)
docs/404.html                   Branded custom 404 (GitHub Pages)
docs/assets/gallery/            Gallery images (EXIF stripped, redacted)
matlab/black_tower_model.m      MATLAB tower blueprint (saves PNG locally)
.github/workflows/deploy-pages.yml
.github/workflows/daemon-watchdog.yml
Dockerfile / render.yaml / fly.toml
scripts/audit_ledger.sh         POSIX ledger audit
scripts/termux_observe_bridge.sh    Manual one-state bridge
scripts/android_telecom_bridge.sh   Termux:API state polling bridge
ionos_web/ionos_api_bridge.php      IONOS PHP MariaDB bridge (PDO)
ionos_web/bridge_config.example.php Placeholder config template
.env.example                    Placeholder local daemon env template
tests/test_daemon.py
tests/test_storage_ledger.py
tests/test_php_bridge_encoding.py
```
