#!/usr/bin/env bash
# ws-link.sh <workspace> — re-establish servator comms for a workspace.
# Ensures mailbox dirs exist, then sends each servitor member a one-line handshake
# (separate-Enter rule) asking it to reply on the mailbox. Run from the driver after
# the windows are up (ws-open.ps1). Does NOT background await.sh — it prints the command
# so the driver (whose harness self-wakes) arms it.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/ws-common.sh"
ws="${1:?usage: ws-link.sh <workspace>}"
row="$(ws_workspace_row "$ws")"; [ -n "$row" ] || { echo "no such workspace: $ws"; exit 1; }
driver="$(ws_field "$row" 2)"; mbroot="$(ws_field "$row" 4)"
MB="$WS_REPO_ROOT/$mbroot"
mkdir -p "$MB/to-claude" "$MB/to-codex" "$MB/archive" "$MB/logs" "$MB/status"

sent=0
for n in $(ws_members "$ws"); do
  [ "$n" = "$driver" ] && continue
  irow="$(ws_instance_row "$n")"; [ -n "$irow" ] || { echo "skip n$n (not in roster)"; continue; }
  role="$(ws_field "$irow" 4)"; dir="$(ws_field "$irow" 5)"; name="$(ws_field "$irow" 10)"
  # host name is minted, not stored; a driver (command) self-wakes and needs none
  if [ "$role" = command ]; then tmuxs="—"; else tmuxs="$(ws_tmux_name "$n" "$dir")"; fi
  [ "$tmuxs" = "—" ] && { echo "skip n$n ($name): no tmux session"; continue; }
  if ! tmux has-session -t "$tmuxs" 2>/dev/null; then
    echo "WARN n$n ($name): tmux '$tmuxs' not up — launch it first (ws-open.ps1)"; continue
  fi
  echo "handshake -> n$n ($name) @ $tmuxs"
  tmux send-keys -t "$tmuxs" "deckhand (ws-link) here. Reply: echo \"$name up\" | bash $WS_SCRIPTS_DIR/send.sh to-claude $name \"$name up\""
  sleep 1
  tmux send-keys -t "$tmuxs" Enter
  sent=$((sent+1))
done

echo
echo "$sent handshake(s) sent. Arm the driver's self-wake to receive replies (run backgrounded):"
echo "  bash $WS_SCRIPTS_DIR/await.sh to-claude 300"
