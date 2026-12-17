#!/data/data/com.termux/files/usr/bin/bash
# Push ONE locally observed call-state to your own daemon. Nothing runs
# automatically and no carrier/telecom API is contacted by this script;
# you supply the state you observed on your own device.
#
# Usage:
#   DAEMON_URL=https://your-daemon.example.com \
#   OBSERVE_TOKEN=<token from your daemon host> \
#   bash termux_observe_bridge.sh ACTIVE
#
# States: IDLE DIALING RINGING CONNECTING ACTIVE HOLD DISCONNECTED FAILED
# Without OBSERVE_TOKEN the daemon records the event as UNVERIFIED.
set -euo pipefail
STATE="${1:?usage: termux_observe_bridge.sh <STATE>}"
: "${DAEMON_URL:?set DAEMON_URL to your deployed daemon base URL}"
case "$STATE" in
  IDLE|DIALING|RINGING|CONNECTING|ACTIVE|HOLD|DISCONNECTED|FAILED) ;;
  *) echo "Invalid state: $STATE" >&2; exit 2 ;;
esac
curl -sS -X POST "${DAEMON_URL%/}/api/observe" \
  -H 'Content-Type: application/json' \
  ${OBSERVE_TOKEN:+-H "X-Observe-Token: $OBSERVE_TOKEN"} \
  -d "{\"node_id\":\"ANDROID-EDGE-01\",\"state\":\"$STATE\",\"latency_ms\":0,\"connection_verified\":true}"
echo
