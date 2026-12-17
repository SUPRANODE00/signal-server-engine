#!/bin/sh
# Audit the append-only JSONL ledger with cat/sed/awk.
# Usage: sh scripts/audit_ledger.sh [path-to-ledger.jsonl]
LEDGER="${1:-logs/activeline_ledger.jsonl}"
cat "$LEDGER" \
  | sed -E 's/.*"event_id": "([^"]+)".*"node_id": "([^"]+)".*"state": "([^"]+)".*"source": "([^"]+)".*"connection_verified": (true|false).*/\1|\2|\4|\3|\5/' \
  | awk -F'|' '{ printf "%-12s | %-15s | %-38s | %-12s | Verified=%s\n", $1, $2, $3, $4, $5 }'
