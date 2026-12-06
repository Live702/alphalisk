#!/usr/bin/env bash
# Relocated to command/scripts/ (the verbs). Operates on the mailbox DATA dir at
# ../mailbox: inboxes to-codex/ to-claude/, plus archive/ logs/ status/.
# Invoke from anywhere, e.g.:  bash command/scripts/watch.sh ...
# watch.sh <inbox> [interval_secs]
#   inbox        : to-codex | to-claude   (your own inbox)
#   interval_secs: poll sleep, default 3
# Blocks until at least one message is present in <inbox>, then prints "MSG <path>"
# lines and exits 0. Designed to be run in the background by an agent harness that
# re-invokes the agent when the command exits (claude side). A lockfile prevents
# duplicate watchers. Non-destructive: never moves or deletes anything.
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
interval="${2:-3}"
name="$(basename "$inbox")"
log="$MB/logs/${name}-listener.log"
lock="$MB/logs/.watch-${name}.lock"
if [ -e "$lock" ] && kill -0 "$(cat "$lock" 2>/dev/null)" 2>/dev/null; then
  echo "watcher already running for $inbox (pid $(cat "$lock"))"
  exit 0
fi
echo $$ > "$lock"
trap 'rm -f "$lock"' EXIT
echo "$(date +%H:%M:%S) watch $inbox start pid $$" >> "$log"
shopt -s nullglob
while :; do
  msgs=( "$MB/$inbox"/*.md )
  if [ ${#msgs[@]} -gt 0 ]; then
    echo "$(date +%H:%M:%S) watch $inbox woke ${#msgs[@]} message(s)" >> "$log"
    for f in "${msgs[@]}"; do echo "MSG $f"; done
    exit 0
  fi
  sleep "$interval"
done
