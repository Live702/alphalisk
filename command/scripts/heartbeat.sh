#!/usr/bin/env bash
# Relocated to command/scripts/ (the verbs). Operates on the mailbox DATA dir at
# ../mailbox: inboxes to-codex/ to-claude/, plus archive/ logs/ status/.
# Invoke from anywhere, e.g.:  bash command/scripts/heartbeat.sh ...
# heartbeat.sh <who>   append a daily liveness line so silent listener failure is visible.
# e.g. cron: 0 8 * * * cd {root} && bash command/scripts/heartbeat.sh codex
set -euo pipefail
MB="$(cd "$(dirname "$0")/../mailbox" && pwd)"  # mailbox DATA dir (this script now lives in ../scripts)
who="${1:?who required}"
echo "$(date +%Y.%m.%d-%H.%M.%S) HEARTBEAT $who alive" >> "$MB/logs/heartbeat.log"
echo "heartbeat $who"
