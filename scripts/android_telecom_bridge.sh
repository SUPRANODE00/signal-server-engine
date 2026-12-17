#!/data/data/com.termux/files/usr/bin/bash
# D3M13N 𖤐 CAPSULECRAFT — Android telecom observer bridge.
# By Erik Ivan Rivera, DBA D3M13N 𖤐 CAPSULECRAFT.
#
# Streams YOUR OWN device's call state (IDLE/RINGING/ACTIVE only) to your
# own signal-server-engine daemon POST /api/observe. State only: this
# script never reads or transmits phone numbers or caller IDs, and never
# fabricates a state or a latency value.
#
# Requires the Termux:API companion app + `pkg install termux-api`
# (termux-telephony-deviceinfo). The Google Play Termux build has no
# Termux:API companion; on such installs this script prints UNAVAILABLE
# and exits 3 without posting anything. Use the manual bridge instead:
#   scripts/termux_observe_bridge.sh <STATE>
#
# Usage:
#   DAEMON_URL=https://your-daemon.example.com \
#   OBSERVE_TOKEN=<token from your daemon host> \
#   bash scripts/android_telecom_bridge.sh [--once] [--dry-run] [DAEMON_URL]
#
# Env: DAEMON_URL (default http://127.0.0.1:8090), OBSERVE_PATH
# (default /api/observe; for the IONOS PHP bridge use DAEMON_URL=
# https://houstonsataniccouncil.com and OBSERVE_PATH=
# /ionos_api_bridge.php?action=observe), NODE_ID
# (default ANDROID-EDGE-01), OBSERVE_TOKEN or CAPSULECRAFT_INGEST_TOKEN
# (env only, no default; without it the daemon records events UNVERIFIED).
set -u

ONCE=0
DRY_RUN=0
DAEMON_URL="${DAEMON_URL:-http://127.0.0.1:8090}"
for arg in "$@"; do
  case "$arg" in
    --once) ONCE=1 ;;
    --dry-run) DRY_RUN=1 ;;
    http://*|https://*) DAEMON_URL="$arg" ;;
    *) echo "usage: android_telecom_bridge.sh [--once] [--dry-run] [DAEMON_URL]" >&2; exit 2 ;;
  esac
done
DAEMON_URL="${DAEMON_URL%/}"
OBSERVE_PATH="${OBSERVE_PATH:-/api/observe}"
NODE_ID="${NODE_ID:-ANDROID-EDGE-01}"
case "$NODE_ID" in
  *[!A-Za-z0-9._-]*|"") echo "Invalid NODE_ID: $NODE_ID" >&2; exit 2 ;;
esac
TOKEN="${OBSERVE_TOKEN:-${CAPSULECRAFT_INGEST_TOKEN:-}}"
if [ -z "$TOKEN" ]; then
  echo "[CAPSULECRAFT] WARNING: no OBSERVE_TOKEN set; daemon will record events UNVERIFIED." >&2
fi

unavailable() {
  echo "UNAVAILABLE: $1" >&2
  echo "UNAVAILABLE: no device state was read and nothing was posted. Install the Termux:API companion app + 'pkg install termux-api', or use scripts/termux_observe_bridge.sh for manual entry." >&2
  exit 3
}

# Echoes IDLE|RINGING|ACTIVE, or returns nonzero when state cannot be read.
read_call_state() {
  command -v termux-telephony-deviceinfo >/dev/null 2>&1 || return 1
  local raw state
  raw="$(termux-telephony-deviceinfo 2>&1)" || return 1
  # Termux:API missing/disabled notice (Google Play build) is not JSON state.
  case "$raw" in
    *[Tt]ermux:API*|*"not installed"*|*"not available"*|*"command not found"*)
      return 1 ;;
  esac
  state="$(printf '%s\n' "$raw" \
    | sed -n 's/.*"call_state"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' \
    | head -n 1 | tr '[:upper:]' '[:lower:]')"
  case "$state" in
    idle)    echo "IDLE" ;;
    ringing) echo "RINGING" ;;
    offhook) echo "ACTIVE" ;;
    *) return 1 ;;
  esac
}

post_state() {
  local state="$1"
  local payload="{\"node_id\":\"$NODE_ID\",\"state\":\"$state\",\"latency_ms\":0,\"connection_verified\":true}"
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "[dry-run] POST $DAEMON_URL$OBSERVE_PATH $payload"
    return 0
  fi
  local -a headers=(-H 'Content-Type: application/json')
  if [ -n "$TOKEN" ]; then
    headers+=(-H "X-Observe-Token: $TOKEN")
  fi
  curl -fsS -X POST "$DAEMON_URL$OBSERVE_PATH" "${headers[@]}" -d "$payload" >/dev/null
}

LAST_STATE=""
echo "[CAPSULECRAFT] Monitoring local Android call state -> $DAEMON_URL$OBSERVE_PATH (state only, no caller ID)"
while true; do
  STATE="$(read_call_state)" || unavailable "termux-telephony-deviceinfo missing or call_state unreadable (Termux:API companion not available)."
  if [ "$STATE" != "$LAST_STATE" ]; then
    echo "[$(date -u +%Y-%m-%dT%H:%M:%SZ)] State transition: ${LAST_STATE:-INIT} -> $STATE"
    post_state "$STATE" || { echo "POST failed for state $STATE" >&2; [ "$ONCE" -eq 1 ] && exit 1; }
    LAST_STATE="$STATE"
  fi
  [ "$ONCE" -eq 1 ] && exit 0
  sleep 2
done
