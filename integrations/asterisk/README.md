# Asterisk integration (SSE-001 Phase C scaffolding)

By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.

**Status: NOT_PROVISIONED.** Nothing here has been deployed, no carrier
has been contacted, no account created, and no call placed. These are
placeholder examples for when Erik provisions an authorized SIP trunk
and a PBX host himself (see `registry/service-contact-points.json` and
the enabling service contact points section in the repo README).

`external_actions_enabled=false` everywhere. The daemon's Asterisk ARI
adapter (`api/activation.py`, `AsteriskAriAdapter`) is **read-only**: it
issues GET status checks only (endpoint state, channel list, bridge
list) and **never originates calls** or calls any call-control endpoint.
It is UNVERIFIED against a live Asterisk.

## Files

- `pjsip.conf.example` — trunk registration + endpoint placeholders
  (`REPLACE_ME` only). Copy to the PBX host's Asterisk config directory
  and fill real values **on that host only** — never in git or chat.
- `ari.conf.example` — read-only ARI user placeholder. The ARI user the
  daemon uses must be read-only; give it no originate permissions.
- `../docker-compose.example.yml` — daemon + Asterisk services with env
  placeholders, for a host Erik controls.

## Daemon environment it fills

Set in the daemon host environment only (never git/chat):

- `ARI_BASE_URL` — e.g. `https://pbx.example.com:8089/ari` (example only)
- `ARI_USERNAME` / `ARI_PASSWORD` — the read-only ARI user
- `ARI_TRUNK_ENDPOINT` — PJSIP endpoint name (or `TECH/name`) whose
  registration state proves SIP registration

With `ARI_BASE_URL` unset the daemon reports `NOT_CONFIGURED` /
`CARRIER_UNAVAILABLE` and mode can never be PRODUCTION (fail-closed).

## Registration check steps (after Erik provisions)

1. On the PBX host, confirm the trunk registration:
   `asterisk -rx "pjsip show registrations"` and
   `asterisk -rx "pjsip show endpoint REPLACE_ME_TRUNK_ENDPOINT"`.
2. Confirm ARI answers read-only status:
   `curl -u REPLACE_ME_ARI_USER:REPLACE_ME https://REPLACE_ME_PBX_HOST:8089/ari/endpoints/PJSIP/REPLACE_ME_TRUNK_ENDPOINT`
   (run on a trusted host; do not paste real credentials into chat).
3. Check the daemon: `GET /api/activation/status` with the daemon token
   should report `carrier.registered=true` and checklist
   `sip_registered=PASS`. Mode is still only CLOUD_CONNECTED until a
   session and media are verified.

## Test-call procedure (authorized destination only)

1. Prerequisites: carrier trunk registered, DID assigned, E911 address
   registered at the provider, spending limits/alerts set, daemon and
   PBX running, node tokens configured.
2. The test destination must be **a number Erik owns** (e.g. his own
   phone). No other destinations.
3. Place the test call from Erik's own endpoint/PBX tooling — **not**
   from the daemon, which has no call origination by design.
4. Observe: daemon activation status should move
   REGISTERED → session established → media verified (bridged Up
   channel) → PRODUCTION only while all checks pass; node heartbeats
   may then claim ANSWERED/ACTIVE with the carrier session id.
5. Hang up and confirm the state returns to DISCONNECTED/IDLE and
   `connection_verified` returns to false. Disconnecting infrastructure
   must change the displayed state.
6. Repeat once after a restart (SSE-001 final examination).

## Boundaries

- No call origination from the daemon, ever.
- Read-only ARI user; least privilege.
- Real credentials live only in the PBX host config and daemon host
  environment. Rotate anything ever pasted into chat/screenshots.
- `external_actions_enabled=false`.
