#!/usr/bin/env bash
set -euo pipefail

# Usage:
#   ORCH_URL=https://orchestrator.example/run \
#   HDR_AUTH='-H Authorization: Bearer XYZ' \
#   ./tools/orch_closeout.sh "thesis-anchor-evidence" \
#       "Evidence anchored: manifestHash, splitHash, split addr, tx hash recorded in TRACEABILITY.md." \
#       "Approved" \
#       "Run Week-5 grids and insert figures into thesis."

topic="${1:-}"
brief="${2:-}"
decision="${3:-Approved}"
next_action="${4:-}"

if [[ -z "${ORCH_URL:-}" ]]; then
  echo "ORCH_URL env not set"; exit 1
fi

curl -sS -X POST "$ORCH_URL" ${HDR_AUTH:-} -H 'Content-Type: application/json' -d "$(jq -nc \
  --arg t "$topic" --arg b "$brief" --arg d "$decision" --arg n "$next_action" \
  '{topic:$t, brief:$b, decision:$d, next_action:$n}')"
echo
