#!/usr/bin/env bash
# Relocated to command/scripts/ (the verbs). Operates on the mailbox DATA dir at
# ../mailbox: inboxes to-codex/ to-claude/, plus archive/ logs/ status/.
# Invoke from anywhere, e.g.:  bash command/scripts/send.sh ...
# send.sh <dest> <from> "<subject>" [bodyfile]
#   dest    : to-codex | to-claude   (the recipient's inbox)
#   from    : short sender id, e.g. claude-munge-7 / codex-command-8
#   subject : quoted subject line
#   bodyfile: optional path to a file holding the body; if omitted, body is read from stdin
# Writes a timestamped message file into the recipient's inbox. Append-only log. Non-destructive.
set -euo pipefail
MB="$(cd "$(dirname "$0")/../mailbox" && pwd)"  # mailbox DATA dir (this script now lives in ../scripts)
dest="${1:?dest required: to-codex|to-claude}"
from="${2:?from required}"
subject="${3:?subject required}"
bodyfile="${4:-}"
case "$dest" in to-codex|to-claude) ;; *) echo "bad dest: $dest" >&2; exit 2;; esac
ts="$(date +%Y.%m.%d-%H.%M.%S)"
f="$MB/$dest/${ts}_${from}_$$.md"
{
  echo "to: ${dest#to-}"
  echo "from: $from"
  echo "subject: $subject"
  echo "date: $ts"
  echo ""
  if [ -n "$bodyfile" ] && [ -f "$bodyfile" ]; then cat "$bodyfile"; else cat; fi
} > "$f"
echo "$(date +%H:%M:%S) SENT $dest $(basename "$f")" >> "$MB/logs/mailbox.log"
echo "sent -> $f"
