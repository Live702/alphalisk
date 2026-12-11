#!/usr/bin/env bash
# ws-status.sh <workspace> — live state of a workspace's members + mailbox depth.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/ws-common.sh"
ws="${1:?usage: ws-status.sh <workspace>}"
row="$(ws_workspace_row "$ws")"; [ -n "$row" ] || { echo "no such workspace: $ws"; exit 1; }
driver="$(ws_field "$row" 2)"; members="$(ws_field "$row" 3)"; mbroot="$(ws_field "$row" 4)"

echo "workspace: $ws   driver: n$driver   members: $members"
echo
printf "%-3s %-7s %-9s %-38s %-9s %s\n" "n" "agent" "role" "session-id" "alive" "where"
for n in $(echo "$members" | tr '+' ' '); do
  irow="$(ws_instance_row "$n")"
  [ -n "$irow" ] || { printf "%-3s (not in roster)\n" "$n"; continue; }
  agent="$(ws_field "$irow" 3)"; role="$(ws_field "$irow" 4)"
  sid="$(ws_field "$irow" 2)"; dir="$(ws_field "$irow" 5)"
  # host name is minted, not stored; a driver (command) self-wakes and needs none
  if [ "$role" = command ]; then tmuxs="—"; else tmuxs="$(ws_tmux_name "$n" "$dir")"; fi
  if [ "$tmuxs" != "—" ] && [ -n "$tmuxs" ]; then
    if tmux has-session -t "$tmuxs" 2>/dev/null; then alive="yes"; else alive="no"; fi
    where="tmux:$tmuxs"
  else
    alive="self-wake"; where="(driver)"
  fi
  printf "%-3s %-7s %-9s %-38s %-9s %s\n" "$n" "$agent" "$role" "$sid" "$alive" "$where"
done

echo
echo "mailbox ($mbroot):"
for d in to-claude to-codex; do
  dir="$WS_REPO_ROOT/$mbroot/$d"
  cnt=$( { ls -1 "$dir"/*.md 2>/dev/null || true; } | wc -l | tr -d ' ' )
  printf "  %-10s %s unhandled\n" "$d:" "$cnt"
done
