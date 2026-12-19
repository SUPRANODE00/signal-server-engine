# Telnyx signup walkthrough (SSE-001 Phase C)

By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.

**Status: NOT_CONTACTED / NOT_PROVISIONED.** Erik chose Telnyx as the
carrier contact point on 2026-12-19. No account has been created, no
provider contacted, no money spent, and no call placed by this software
or by Muse. **Erik performs every step below himself, in the Telnyx
portal only.** Identity, payment, E911 address, and credentials are
entered there (and later in the PBX/daemon host configs) — never in
chat, never in git, never in this repository.

`external_actions_enabled=false` everywhere. The daemon never
originates calls; it only reads PBX/carrier state (read-only ARI) and
records what the infrastructure proves.

Only verified URL used here:
<https://telnyx.com/pricing/elastic-sip> (official Elastic SIP Trunking
pricing page, snapshot checked 2026-12-19). Portal navigation labels
below are described generically; any specific label marked UNVERIFIED
must be confirmed on screen at signup, because portals change.

## Pricing snapshot (2026-12-19, recheck at signup)

From `registry/service-contact-points.json` (`telnyx-elastic-sip`):

| Item | Snapshot (USD) |
|---|---|
| US outbound | from $0.005/min |
| Inbound local | from $0.0032/min |
| Inbound toll-free | from $0.015/min |
| Number | from $1.00/mo |
| Emergency calling | $1.50/mo per number |

Verify every figure at signup; taxes/fees extra. Estimated fixed first
month for 1 local DID + E911 at snapshot prices: about $2.50 plus test
minutes. Any prepaid balance/deposit requirement shown at signup is
cash outlay/credit, not consumed cost.

## Stop conditions (read first)

- **No money => hold at the registry.** If the payment method cannot
  cover the DID + E911 + a small test balance, stop before entering
  payment. Do not enter a payment method Erik cannot cover, do not
  borrow, and do not let a trial convert silently. The registry entry
  stays NOT_CONTACTED and the system stays honestly SIMULATED — that
  is a valid state, not a failure.
- Stop if identity verification asks for anything Erik is not willing
  to provide to Telnyx directly. Never route identity documents or
  credentials through chat or this repo.
- Stop if spending limits/alerts cannot be set before buying the DID.
- The test destination is only ever **a number Erik owns**. No other
  destinations, no exceptions.

## Step-by-step (Erik, in the Telnyx portal)

1. **Create the account.** Start from the pricing page above and follow
   its self-serve signup route into the Telnyx portal (Mission
   Control). Enter name/email/password in the portal only. Verify the
   email address Telnyx sends to. Enable multi-factor authentication
   if offered (UNVERIFIED label: account/security settings).
2. **Identity + payment (portal only).** Complete any identity
   verification Telnyx requires and add the payment method in the
   portal's billing area (UNVERIFIED label). Set a low balance /
   auto-recharge ceiling first if the portal offers one; if it does
   not, plan to top up manually in small amounts only.
3. **Spending limits and alerts before anything billable.** In billing
   settings (UNVERIFIED label), set usage/balance alerts at a low
   threshold (for example a few dollars) so a misconfiguration cannot
   run up a bill silently. Confirm the alert email is one Erik reads.
4. **Create the Elastic SIP Trunking connection.** In the portal's
   voice/SIP area (UNVERIFIED label: Elastic SIP Trunking /
   SIP Connections), create a new SIP connection for Asterisk.
   - Choose **credential-based authentication** (SIP registration
     username/password) — correct for a PBX without a static public
     IP. Choose IP authentication only if the PBX host has a static
     public IP Erik controls.
   - Generate a strong SIP password in the portal. It will be typed
     once into the Asterisk `pjsip.conf` **on the PBX host only**.
   - Note the SIP domain/hostname Telnyx shows for registration. That
     value goes into `pjsip.conf` placeholders (table below), on the
     PBX host only.
   - Enable **TLS transport and SRTP** if the connection settings offer
     them (UNVERIFIED availability); if enabled, use the matching TLS
     transport block in `integrations/asterisk/pjsip.conf.example`.
5. **Outbound profile.** Create/assign an outbound voice profile
   (UNVERIFIED label) limited to the destinations Erik needs — US
   only is enough for the SSE-001 test — and attach it to the SIP
   connection. Confirm outbound caller ID will be the DID bought in
   step 6, and ask/check in the portal what **STIR/SHAKEN attestation**
   level outbound calls will carry; do not claim an attestation level
   the portal does not show.
6. **Buy one Houston DID.** In the portal's numbers area (UNVERIFIED
   label), search Houston-area numbers (area codes Erik chooses, e.g.
   713/281/832/346), buy **one** local number, and assign it to the SIP
   connection from step 4 so inbound calls route to Asterisk.
7. **Register the E911 address.** For that DID, register the emergency
   service address in the portal (values entered there only) and
   confirm emergency calling shows active for the number before any
   test call. Snapshot fee: $1.50/mo per number.
8. **Record what was created — without secrets.** Erik may report back
   only non-secret facts: account created (yes/no), trunk connection
   name, authentication type (credential vs IP), DID area code, E911
   active (yes/no), TLS/SRTP on/off, spending alert threshold. Never
   the SIP password, portal password, payment details, or E911 address
   in chat.

## Value mapping (where each portal value goes)

All real values are entered on the PBX/daemon hosts only. The repo
keeps `REPLACE_ME` placeholders.

| Telnyx portal value | Goes into | Placeholder it replaces |
|---|---|---|
| SIP registration username | Asterisk `pjsip.conf` on PBX host (`auth` username, endpoint `from_user`, registration `client_uri`) | `REPLACE_ME_SIP_USERNAME` |
| SIP registration password | Asterisk `pjsip.conf` on PBX host (`auth` password) only | `REPLACE_ME_SIP_PASSWORD` |
| SIP domain/hostname for registration | Asterisk `pjsip.conf` (`from_domain`, AOR contact, registration `server_uri`/`client_uri`) | `REPLACE_ME_CARRIER_SIP_DOMAIN` |
| Carrier signaling host(s) for inbound identify | Asterisk `pjsip.conf` `identify` match (tighten to Telnyx-published signaling addresses shown at provisioning) | `REPLACE_ME_CARRIER_SIGNALING_HOST` |
| Chosen PJSIP endpoint name (Erik names it) | `pjsip.conf` section names + daemon host env `ARI_TRUNK_ENDPOINT` | `REPLACE_ME_TRUNK_ENDPOINT` (and auth/AOR/registration/identify names) |
| Inbound dialplan context (Erik defines it) | `pjsip.conf` endpoint `context` | `REPLACE_ME_INBOUND_CONTEXT` |
| DID (Erik's new Houston number) | Asterisk dialplan/caller-ID config on PBX host; outbound caller ID in Telnyx portal | — (never committed to git) |
| Read-only ARI user (created in Asterisk `ari.conf`, not Telnyx) | Daemon host env `ARI_USERNAME` / `ARI_PASSWORD`; PBX URL in `ARI_BASE_URL` | see `integrations/asterisk/ari.conf.example` |

Daemon host env secrets (`DAEMON_ACCESS_TOKEN`, `OBSERVE_TOKEN`,
`EVENT_SIGNING_KEY`, `ZENITH01_NODE_TOKEN`, `SOLAR02_NODE_TOKEN`,
`ARI_*`) are generated/set in the daemon host environment only; Telnyx
supplies none of them.

## Verification sequence (after provisioning)

Follow SSE-001 order; each step must pass before the next is claimed:

1. **Registration.** On the PBX host:
   `asterisk -rx "pjsip show registrations"` shows the Telnyx trunk
   registered. If not, fix credentials/transport — do not proceed.
2. **Daemon sees the carrier.** `GET /api/activation/status` with the
   daemon token reports `carrier.registered=true` and checklist
   `sip_registered` passing. Mode is still at most CLOUD_CONNECTED:
   registration alone is not a call.
3. **Inbound test.** From a phone Erik owns, call the new DID. The
   PBX session should appear in daemon status (session established;
   media verified only with a bridged, answered channel).
4. **Outbound test.** From Erik's own endpoint/PBX tooling (never the
   daemon — it cannot originate), call a number Erik owns. Confirm
   caller ID is the DID and audio works both ways.
5. **Media statistics.** Confirm measured jitter/packet-loss values
   (not null, not fabricated) reach telemetry; unavailable stays
   UNAVAILABLE.
6. **PRODUCTION only then.** The console may show PRODUCTION /
   CONNECTION_VERIFIED: TRUE only while daemon + carrier + session +
   media all verify and simulation is false. Hang up and confirm the
   state returns to DISCONNECTED/IDLE and verification drops — then
   repeat once after a restart (SSE-001 final examination).

## Boundaries

- Erik signs up, pays, and verifies identity himself, in Telnyx only.
- No credentials, payment details, identity documents, or E911 address
  in chat or git, ever. Rotate anything ever exposed.
- Test calls only to/from numbers Erik owns.
- `external_actions_enabled=false`; the daemon never originates calls
  and this walkthrough contacts no one.
- Until step 2 above passes on real infrastructure, every status
  stays NOT_CONTACTED / NOT_PROVISIONED / NOT_ATTACHED and the system
  stays labelled SIMULATED.
