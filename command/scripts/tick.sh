#!/usr/bin/env bash
# Relocated to command/scripts/ (the verbs). Operates on the mailbox DATA dir at
# ../mailbox: inboxes to-codex/ to-claude/, plus archive/ logs/ status/.
# Invoke from anywhere, e.g.:  bash command/scripts/tick.sh ...
# tick.sh — the shared heartbeat. Appends one tick line to logs/tick.log.
# This is the cron target both agents key off, so they share ONE system clock.
set -euo pipefail
MB="$(cd "$(dirname "$0")/../mailbox" && pwd)"  # mailbox DATA dir (this script now lives in ../scripts)
echo "$(date +%Y.%m.%d-%H.%M.%S) TICK" >> "$MB/logs/tick.log"
