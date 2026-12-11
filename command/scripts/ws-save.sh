#!/usr/bin/env bash
# ws-save.sh <workspace> — capture each member's CURRENT session-id from its live process
# and write it back into the instance roster IN PLACE.
#   codex : read the rollout file the tmux pane's codex process holds open (authoritative).
#   claude: newest <id>.jsonl in the cwd's ~/.claude/projects/<encoded-cwd>/ dir.
# The in-place roster rewrite is the user-sanctioned live-state update for the session-id
# column (and only that column).
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/ws-common.sh"
ws="${1:?usage: ws-save.sh <workspace>}"
roster="$(ws_roster_file)"; [ -n "$roster" ] || { echo "no roster file"; exit 1; }
row="$(ws_workspace_row "$ws")"; [ -n "$row" ] || { echo "no such workspace: $ws"; exit 1; }

uuid_re='[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'

for n in $(ws_members "$ws"); do
  irow="$(ws_instance_row "$n")"; [ -n "$irow" ] || continue
  agent="$(ws_field "$irow" 3)"; dir="$(ws_field "$irow" 5)"; role="$(ws_field "$irow" 4)"
  old="$(ws_field "$irow" 2)"; newid=""
  # host name is minted, not stored; a driver (command) self-wakes and needs none
  if [ "$role" = command ]; then tmuxs="—"; else tmuxs="$(ws_tmux_name "$n" "$dir")"; fi
  case "$agent" in
    codex)
      # Resolve via the LIVE process so we never mis-pick a newer same-cwd session.
      # Prefer the tmux wrapper's codex; else a live codex whose cwd matches. Use its start
      # time as the created<=start disqualifier. If no live process backs this member,
      # do NOT change the pinned id (avoid corrupting a registered instance).
      cpid=""
      if [ "$tmuxs" != "—" ] && tmux has-session -t "$tmuxs" 2>/dev/null; then
        pp=$(tmux list-panes -t "$tmuxs" -F '#{pane_pid}' 2>/dev/null | head -1)
        cpid=$(pgrep -P "$pp" 2>/dev/null | head -1); [ -z "$cpid" ] && cpid="$pp"
      else
        for p in $(pgrep -f 'bin/codex' 2>/dev/null || true); do
          [ "$(readlink "/proc/$p/cwd" 2>/dev/null)" = "$dir" ] && { cpid="$p"; break; }
        done
      fi
      if [ -z "$cpid" ]; then echo "n$n ($agent): no live process — leaving pinned ($old)"; continue; fi
      newid=$(ws_codex_session "$dir" "$(ws_proc_started "$cpid")" | cut -d'|' -f1)
      ;;
    claude)
      newid=$(ws_claude_session "$dir" | cut -d'|' -f1)
      ;;
  esac
  if [ -z "$newid" ]; then echo "n$n ($agent): could not capture id"; continue; fi
  if [ "$newid" = "$old" ]; then echo "n$n ($agent): unchanged ($newid)"; continue; fi
  # rewrite ONLY the session-id field of row n (second field == a uuid, or a — placeholder for a fresh instance)
  sed -i -E "s#^([[:space:]]*$n[[:space:]]*\|[[:space:]]*)($uuid_re|—)#\1$newid#" "$roster"
  echo "n$n ($agent): $old -> $newid"
done
