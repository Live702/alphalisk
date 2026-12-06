#!/usr/bin/env bash
# Relocated to command/scripts/ (the verbs). Operates on the mailbox DATA dir at
# ../mailbox: inboxes to-codex/ to-claude/, plus archive/ logs/ status/.
# Invoke from anywhere, e.g.:  bash command/scripts/await.sh ...
# await.sh <inbox> [maxwait_secs] [interval]
# Blocks, then exits 0 on the FIRST of:
#   - a message present in <inbox>           -> prints "MSG <path>" lines
#   - a new heartbeat tick in logs/tick.log  -> prints "TICK"
#   - maxwait seconds elapsed (fallback)     -> prints "TIMEOUT"
# Run as a background command so the agent harness re-invokes the agent on exit.
# This is how an agent "follows the system-clock cron": it wakes on the shared tick,
# but also wakes immediately for a message, and self-recovers via the timeout even
# if the cron isn't installed. Lockfile-guarded (no duplicate awaiters).
set -euo pipefail
MB="$(cd "$(dirname "$0")/../mailbox" && pwd)"  # mailbox DATA dir (this script now lives in ../scripts)
inbox="${1:?inbox required: to-codex|to-claude}"
# Validate like send.sh does. Without this, an agent id such as `n1` globs a
# directory that does not exist and this reports an empty inbox while real
# messages sit unread.
case "$inbox" in
  to-codex|to-claude) ;;
  *) echo "bad inbox: $inbox (expected to-codex or to-claude; agent ids like n1/n3 are NOT inboxes)" >&2; exit 2;;
esac
maxwait="${2:-300}"
interval="${3:-3}"
name="$(basename "$inbox")"
lock="$MB/logs/.await-${name}.lock"
if [ -e "$lock" ] && kill -0 "$(cat "$lock" 2>/dev/null)" 2>/dev/null; then
  echo "await already running for $inbox (pid $(cat "$lock"))"; exit 0
fi
echo $$ > "$lock"; trap 'rm -f "$lock"' EXIT
tickf="$MB/logs/tick.log"
base=$( [ -f "$tickf" ] && wc -l < "$tickf" || echo 0 )
start=$SECONDS
shopt -s nullglob
while :; do
  m=( "$MB/$inbox"/*.md )
  if [ ${#m[@]} -gt 0 ]; then for f in "${m[@]}"; do echo "MSG $f"; done; exit 0; fi
  cur=$( [ -f "$tickf" ] && wc -l < "$tickf" || echo 0 )
  if [ "$cur" -gt "$base" ]; then echo "TICK"; exit 0; fi
  if [ $((SECONDS - start)) -ge "$maxwait" ]; then echo "TIMEOUT"; exit 0; fi
  sleep "$interval"
done
