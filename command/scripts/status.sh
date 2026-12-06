#!/usr/bin/env bash
# Relocated to command/scripts/ (the verbs). Operates on the mailbox DATA dir at
# ../mailbox: inboxes to-codex/ to-claude/, plus archive/ logs/ status/.
# Invoke from anywhere, e.g.:  bash command/scripts/status.sh ...
# status.sh <who> "<line>" — publish what you are doing right now, so the other
# agent knows on its next tick. Overwrites status/<who>.txt (latest) and appends
# to logs/status.log (history). "Expecting action from each other" lives here.
set -euo pipefail
MB="$(cd "$(dirname "$0")/../mailbox" && pwd)"  # mailbox DATA dir (this script now lives in ../scripts)
who="${1:?who required}"; shift
line="$*"
mkdir -p "$MB/status"
ts="$(date +%Y.%m.%d-%H.%M.%S)"
printf '%s %s\n' "$ts" "$line" > "$MB/status/$who.txt"
printf '%s [%s] %s\n' "$ts" "$who" "$line" >> "$MB/logs/status.log"
echo "status[$who]: $line"
