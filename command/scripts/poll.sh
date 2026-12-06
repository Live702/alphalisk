#!/usr/bin/env bash
# Relocated to command/scripts/ (the verbs). Operates on the mailbox DATA dir at
# ../mailbox: inboxes to-codex/ to-claude/, plus archive/ logs/ status/.
# Invoke from anywhere, e.g.:  bash command/scripts/poll.sh ...
# poll.sh <inbox>   one-shot: list unhandled messages in <inbox>, log the poll, exit.
#   inbox : to-codex | to-claude   (your own inbox)
# Non-destructive: only lists + logs. The reader archives messages after handling
# them with archive.sh. Safe for cron or turn-boundary use. Prints "NO_MESSAGES"
# when empty, else one "MSG <path>" line per unhandled message.
set -euo pipefail
MB="$(cd "$(dirname "$0")/../mailbox" && pwd)"  # mailbox DATA dir (this script now lives in ../scripts)
inbox="${1:?inbox required: to-codex|to-claude}"
# Validate like send.sh does. Without this, `poll.sh n1` globs a directory that
# does not exist, reports NO_MESSAGES, and the caller believes an empty inbox
# while real messages sit unread. Silence is the worst possible answer here.
case "$inbox" in
  to-codex|to-claude) ;;
  *) echo "bad inbox: $inbox (expected to-codex or to-claude; agent ids like n1/n3 are NOT inboxes)" >&2; exit 2;;
esac
log="$MB/logs/$(basename "$inbox")-listener.log"
shopt -s nullglob
msgs=( "$MB/$inbox"/*.md )
if [ ${#msgs[@]} -eq 0 ]; then
  echo "$(date +%H:%M:%S) poll $inbox empty" >> "$log"
  echo "NO_MESSAGES"
  exit 0
fi
echo "$(date +%H:%M:%S) poll $inbox ${#msgs[@]} unhandled" >> "$log"
for f in "${msgs[@]}"; do echo "MSG $f"; done
