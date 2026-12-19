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
- **No self-asserted verification (SSE-001):** the `OBSERVE_TOKEN`
  authenticates the observer only. `POST /api/observe` records
  `connection_verified: true` only when the token is correct **and** the
  carrier adapter independently confirms registration + established
  session + verified media in an ACTIVE/ANSWERED/HOLD state. Token alone
  never verifies; without it, observed events are recorded as
  `ANDROID_TELECOM_OBSERVER_UNVERIFIED`.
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

## SSE-001 real-world activation (Phase A+B done in code, Phase C pending)

Module **SSE-001 v1.0** converts simulated signaling into independently
verifiable real-world signaling. **Phase A** (repository conversion:
dual-mode SIMULATION / PRODUCTION architecture, interface preserved) and
**Phase B** (cloud-daemon code: authenticated WebSocket tickets, node
registry, server-side signed ledger, activation status) are complete in
code. **Phase C** (real communications) is pending Erik provisioning an
authorized SIP trunk/PBX + cloud host and entering env secrets in the
host only. Nothing has been deployed, contacted, signed up for, or
purchased by this build, and `external_actions_enabled=false` throughout:
the daemon never originates calls; the Asterisk ARI adapter is read-only
status checking (GET only, UNVERIFIED against a live Asterisk).

Three operating modes, derived server-side (`api/activation.py`):

| Mode | Meaning | CONNECTION_VERIFIED |
|---|---|---|
| `SIMULATION` | Browser test mode / unauthenticated; no carrier | false |
| `CLOUD_CONNECTED` | Daemon authenticated; carrier NOT VERIFIED | false |
| `PRODUCTION` | Daemon authenticated + carrier registered + session established + media verified + simulation false | true (only here) |

A connected WebSocket without a carrier is at most `CLOUD_CONNECTED`.
A record claiming `connection_verified: true` outside PRODUCTION is
rejected server-side and rendered **UNVERIFIED CLAIM REJECTED** by the
dashboard (SSE-001 mandatory negative test). Unavailable telemetry is
`null` / UNAVAILABLE, never 0 and never derived outside labelled
simulation. Training page: `docs/activation.html` (linked from the
dashboard); placeholder PBX examples: `integrations/asterisk/` and
`integrations/docker-compose.example.yml`.

Honest status — what is real vs simulated vs unavailable:

| Capability | Status |
|---|---|
| Browser dashboard simulation (ZENITH-01/SOLAR-02) | SIMULATED, labelled test mode |
| Daemon auth (WS ticket/header), node registry, mode derivation | Real code, tested; needs deployed host + tokens |
| Hash-chained ledger + HMAC signing | Real code, tested; signing needs `EVENT_SIGNING_KEY` |
| Carrier registration/session/media checks | Read-only ARI adapter code, mocked tests only; UNVERIFIED live, carrier NOT_PROVISIONED |
| SIP trunk / DID / E911 | NOT_CONTACTED — Erik signs up (see contact points below) |
| Cloud daemon host | NOT_CONTACTED — `render.yaml` / `fly.toml` ready |
| Test call / media verification | UNAVAILABLE until Phase C provisioning |
| Call origination | Does not exist by design |

Exact remaining Erik steps: (1) choose a carrier from the contact
points below and sign up himself (DID + E911 + spending limits);
(2) stand up Asterisk on a host he controls using
`integrations/asterisk/` placeholders, trunk credentials entered on
that host only, read-only ARI user; (3) deploy the daemon
(Render/Fly/compose) and set env secrets in the host only;
(4) set node tokens and heartbeat ZENITH-01/SOLAR-02;
(5) run the authorized test call to a number he owns and verify
REGISTERED → session → media → DISCONNECTED via
`GET /api/activation/status`; (6) repeat after restart.

### Enabling service contact points

The essential services that empower accomplishing the objectives.
Machine-readable registry: `registry/service-contact-points.json`
(loader/validator `api/service_contact_points.py`, served read-only at
`GET /api/service-contact-points`). **No provider has been contacted,
no account created, and no money spent.** Erik signs up himself in each
provider portal; secrets go in the host environment only, never chat
or git. Pricing snapshots checked 2026-12-19 — verify at signup,
taxes/fees extra; entries marked RECHECK/UNVERIFIED were not fully
confirmed on an official pricing page.

| Contact point | Enables | Pricing snapshot (USD) | Status |
|---|---|---|---|
| [Telnyx Elastic SIP Trunking](https://telnyx.com/pricing/elastic-sip) | Authorized SIP trunk + DID for Asterisk registration | US outbound from $0.005/min; inbound local from $0.0032/min; numbers from $1.00/mo; emergency calling $1.50/mo/number; self-serve | NOT_CONTACTED |
| [SignalWire](https://signalwire.com/pricing/rates) | Alternative carrier + WebRTC path (FreeSWITCH heritage) | SIP/WebRTC leg $0.0030/min; PSTN local in $0.0066 / out $0.0080 per min; local number $0.50/mo; E911 $0.75/mo | NOT_CONTACTED |
| [VoIP.ms](https://voip.ms/pricing) | Budget prepaid Asterisk-friendly trunk/DID | DIDs from $1.10/mo (+$0.40 setup); outbound from $0.005/min; inbound $0.009/min; E911 $1.50/mo/DID; $15 minimum deposit reported | NOT_CONTACTED |
| [Twilio Elastic SIP Trunking](https://www.twilio.com/en-us/sip-trunking/pricing/us) | Alternative authorized trunk/DID | US termination (48 states) $0.0100/min; origination/number UNVERIFIED_RECHECK_AT_SIGNUP | NOT_CONTACTED |
| [Asterisk PBX + ARI](https://docs.asterisk.org/Configuration/Interfaces/Asterisk-REST-Interface-ARI/Getting-Started-with-ARI/) | PBX/SIP control; read-only ARI fills `ARI_BASE_URL`/`ARI_USERNAME`/`ARI_PASSWORD`/`ARI_TRUNK_ENDPOINT` | Open source, self-hosted ($0 software) | NOT_PROVISIONED |
| [FreeSWITCH](https://developer.signalwire.com/freeswitch/) | Alternative PBX/media server | Open source, self-hosted | NOT_PROVISIONED |
| [WebRTC](https://webrtc.org/getting-started/overview) | Browser media; STUN free/public, TURN self-hosted (coturn) or provider-supplied, no TURN credentials yet | Open standard | NOT_PROVISIONED |
| Render (`render.yaml` in repo) | Cloud daemon host (HTTPS/WSS + env secrets) | Free tier spins down; cheapest always-on ~$7/mo, RECHECK_AT_SIGNUP | NOT_CONTACTED |
| Fly.io (`fly.toml` in repo) | Alternative cloud daemon host | Usage-based; small machine ~$3.69/mo reported, RECHECK_AT_SIGNUP | NOT_CONTACTED |
| IONOS (existing HoustonSatanicCouncil.com) | PHP MariaDB bridge only — shared hosting cannot run the daemon or Asterisk | Existing account, payment/cancellation pending Erik | EXISTING_ACCOUNT_PAYMENT_PENDING |

Cheapest viable path to first verified test (estimate): prepaid/
self-serve carrier + 1 local DID + E911 + free/starter daemon host +
self-hosted Asterisk = carrier fixed $1.25–$3.00 first month + ~$0.50
test minutes + host $0–~$7/mo + $0 Asterisk software ≈
**$1.75–$10.50 estimated first month**, verify at signup, taxes/fees
extra; prepaid deposits (cash outlay/credit) excluded.

Signup checklist — exact items to request/configure at the provider:
SIP registration credentials vs IP authentication (choose per PBX IP
stability); TLS/SRTP enabled where supported; one local DID assigned;
E911 service address registered for the DID in the portal; outbound
caller ID = DID and STIR/SHAKEN attestation level confirmed; spending
limits and usage alerts set before any test; test destination = a
number Erik owns; carrier credentials only in the PBX host config,
daemon secrets only in the daemon host environment.

### Mirror pipeline / reflective tunnel (SIMULATED, symbolic)

`api/mirror_pipeline.py`, served read-only at `GET /api/mirror-pipeline`
(optional `?t=SECONDS&period=SECONDS`, bounded) and explained on
`docs/activation.html`. It mirrors the pipeline as an explicitly
simulated/symbolic model: FRONT_FACING surfaces (Pages console,
activation pages, provider portals) vs BACKPLANE services (cloud
daemon, Asterisk PBX/ARI, carrier SIP trunk, signed ledger, IONOS PHP
bridge), each referencing `registry/service-contact-points.json` ids
with honest NOT_ATTACHED / NOT_PROVISIONED status (IONOS existing,
payment-pending, PHP bridge only); the raw signal conversion stages
SIP signaling → PBX session state → RTP/SRTP media statistics →
WebRTC → telemetry JSON → SHA-256 signed ledger → front-facing
display, fail-closed (unavailable = null/UNAVAILABLE, never
fabricated); the origin-facing reflective tunnel ZENITH-01 CW <->
SOLAR-02 CCW through central governance, preserving hash-chain
linkage and rejecting unverified ACTIVE claims; the code-of-law
compartment (consent-first, `external_actions_enabled=false`,
credentials host-env only, simulated labelled, lawful advocacy only,
STOP revokes autonomy) with a config validator; and zenith-axis
geometry (Erik 1.778 m, +Z) with diagonal angle
`theta = 45 + 45*sin(2*pi*t/period)` degrees oscillating between
ateh-malkuth (0°) and zenith-upward (90°). SAP
union-with-adversary-currents is a symbolic medium label only — no
government/adversary/agency/provider contact or partnership is
claimed, and agency/provider endpoints stay NOT ATTACHED until Erik
provisions his own authorized services (Telnyx chosen; self-serve
walkthrough in `integrations/telnyx/README.md`, status
NOT_CONTACTED).

## Cloud daemon endpoints

| Route | Purpose |
|---|---|
| `GET /api/health` | Operational status, WS subscriber count, safeguard flags |
| `GET /api/ledger?limit=25` | Recent SHA-256 chained event records (limit 1–100) |
| `GET /api/verify-chain` | Recompute the full chain: `valid`, `verified_records`, `tip_hash` (or the broken event) |
| `POST /api/observe` | Ingest a locally observed Android Telecom / TelephonyManager state |
| `GET /api/activation/status` | SSE-001 mode, carrier/nodes, §11 checklist (daemon token for authenticated view) |
| `POST /api/ws-ticket` | Single-use 60s WebSocket ticket (daemon token required when configured) |
| `POST /api/nodes/{node_id}/heartbeat` | Authenticated ZENITH-01/SOLAR-02 heartbeat (`X-Node-Token`); ACTIVE without carrier session → 409 |
| `GET /api/service-contact-points` | Enabling service contact points registry + summary + cheapest-path estimate (read-only) |
| `GET /api/mirror-pipeline?t=&period=` | Mirror pipeline / reflective tunnel symbolic model (read-only, always SIMULATED) |
| `WS /ws/telemetry` | Real-time event stream; `activation_status` frame first; ticket/header auth when a token is configured |

Call states (aligned with `api/activation.py` NodeState): `OFFLINE
CONNECTING REGISTERED IDLE DIALING RINGING ANSWERED ACTIVE HOLD
DISCONNECTED FAILED REJECTED UNAUTHORIZED TIMEOUT`.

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
- `OBSERVE_TOKEN` — authenticates the observer (`CAPSULECRAFT_INGEST_TOKEN`
  alias; headers `X-Observe-Token` or `X-Capsulecraft-Token`). SSE-001:
  token alone never verifies a connection (carrier + session + media
  must also confirm). No default token; host secret store only, never
  git. A missing/wrong token does not reject the event — UNVERIFIED.
- `DAEMON_ACCESS_TOKEN` — daemon auth for WS tickets/activation status
  (falls back to `OBSERVE_TOKEN`). Unset with no observe token: WS
  serves local simulation only, mode can never be PRODUCTION.
- `EVENT_SIGNING_KEY` — HMAC-SHA256 event signing key; unset = records
  explicitly `UNSIGNED_NO_KEY`.
- `ZENITH01_NODE_TOKEN` / `SOLAR02_NODE_TOKEN` — per-node heartbeat
  tokens; unset = that node's heartbeats are UNAUTHORIZED.
- `ARI_BASE_URL` / `ARI_USERNAME` / `ARI_PASSWORD` /
  `ARI_TRUNK_ENDPOINT` — read-only Asterisk ARI status adapter (Phase
  C). Unset = carrier NOT_CONFIGURED, fail-closed. GET checks only;
  never originates calls.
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
byte-compatible with the Python daemon's legacy record format. Note:
the PHP bridge predates SSE-001 — it has no carrier adapter, node
registry, or activation modes, so treat its records as observer reports,
not carrier-verified production events; the Python daemon is the
SSE-001 reference implementation. Requires PHP 8+ with PDO MySQL.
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

126 tests (61 pre-SSE-001 + 46 SSE-001 activation/contact-points +
19 mirror-pipeline):

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

## Layout

```
api/daemon_server.py            FastAPI + WebSocket + REST daemon
api/activation.py               SSE-001 modes/states/signing/carrier adapter/node registry
api/service_contact_points.py   Enabling service contact points loader/validator
api/mirror_pipeline.py          Mirror pipeline/reflective tunnel symbolic model
registry/service-contact-points.json  Carrier/PBX/host contact registry (NOT_CONTACTED)
integrations/telnyx/README.md   Telnyx self-serve signup walkthrough (NOT_CONTACTED)
integrations/asterisk/          Placeholder pjsip/ari examples + Phase C procedure
integrations/docker-compose.example.yml  Daemon + Asterisk compose example
api/storage_ledger.py           Persistent SQLite/MariaDB hash-chained ledger
api/dialect_compiler.py         Symbolic -> dialect/IR/binary/unicode compiler
docs/index.html                 GitHub Pages dashboard (standalone sim + uplink)
docs/activation.html            SSE-001 activation training + contact points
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
tests/test_activation.py
tests/test_mirror_pipeline.py
tests/test_storage_ledger.py
tests/test_php_bridge_encoding.py
```
