#!/usr/bin/env bash
# Relocated to command/scripts/ (the verbs). Operates on the mailbox DATA dir at
# ../mailbox: inboxes to-codex/ to-claude/, plus archive/ logs/ status/.
# Invoke from anywhere, e.g.:  bash command/scripts/archive.sh ...
# archive.sh <message-file> [message-file ...]
# Move handled message(s) into archive/. Call this AFTER you have read and acted
# on a message. The only mutation in the toolkit; never called automatically by a
# watcher or poller.
set -euo pipefail
MB="$(cd "$(dirname "$0")/../mailbox" && pwd)"  # mailbox DATA dir (this script now lives in ../scripts)
[ $# -ge 1 ] || { echo "usage: archive.sh <file> [file...]" >&2; exit 2; }
for f in "$@"; do
  mv "$f" "$MB/archive/"
  echo "$(date +%H:%M:%S) ARCHIVED $(basename "$f")" >> "$MB/logs/mailbox.log"
  echo "archived $(basename "$f")"
done
