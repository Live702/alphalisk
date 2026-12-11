#!/usr/bin/env bash
# ws-supervise.sh <workspace> [idle_secs]
# Event-driven fleet supervisor DETECTOR. It does not judge — it wakes the driver.
#
# pipe-panes each servitor pane into one tagged, timestamped stream, then BLOCKS,
# exiting (so the claude harness re-invokes the driver) on the FIRST of:
#   PERM <pane>  : a pane rendered an approval prompt  -> driver reads it, approves if reasonable
#   IDLE <pane>  : an un-muted pane emitted nothing for idle_secs -> driver reads tail, judges why
# A codex pane emits the "Working (Xs)" tick every second while active, so cessation
# of output == it stopped. Muted panes (already handed to 'awaiting user') don't trip
# IDLE, but ANY new output un-mutes them. On wake the driver acts, updates the mute
# file, and re-arms. Non-destructive; only reads panes + appends to its own stream log.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; source "$here/ws-common.sh"
ws="${1:?usage: ws-supervise.sh <workspace> [idle_secs]}"
idle="${2:-25}"
LOGS="$WS_COMMAND_DIR/mailbox/logs"; mkdir -p "$LOGS"
stream="$LOGS/supervise-$ws.stream"; : > "$stream"
mutef="$LOGS/supervise-$ws.awaiting"; [ -f "$mutef" ] || : > "$mutef"

declare -A MUTE; while IFS= read -r m; do [ -n "$m" ] && MUTE[$m]=1; done < "$mutef"

panes=()
for n in $(ws_members "$ws"); do
  irow="$(ws_instance_row "$n")"; [ -n "$irow" ] || continue
  [ "$(ws_field "$irow" 4)" = command ] && continue        # skip the self-waking driver
  s="$(ws_tmux_name "$n" "$(ws_field "$irow" 5)")"
  tmux has-session -t "$s" 2>/dev/null || continue
  panes+=("$s")
  tmux pipe-pane -t "$s" "stdbuf -oL sed 's|^|$s |' >> '$stream'"
done
[ ${#panes[@]} -gt 0 ] || { echo "SUPERVISE: no live servitor panes for $ws"; exit 0; }

declare -A last; now=$(date +%s); for p in "${panes[@]}"; do last[$p]=$now; done
mlist="${!MUTE[*]}"; echo "SUPERVISE armed: ${#panes[@]} panes (idle=${idle}s) muted=[${mlist:-none}]"

exec 3< <(tail -n0 -F "$stream" 2>/dev/null)
while :; do
  if IFS= read -r -t 2 -u 3 line; then
    p="${line%% *}"; last[$p]=$(date +%s)
    [ -n "${MUTE[$p]:-}" ] && unset 'MUTE[$p]'            # new output => active again
    printf '%s' "$line" | grep -q 'Would you like to run' && { echo "PERM $p"; exit 0; }
  fi
  now=$(date +%s)
  for p in "${panes[@]}"; do
    [ -n "${MUTE[$p]:-}" ] && continue
    [ $((now - last[$p])) -ge "$idle" ] || continue
    # No NEW piped output for idle_secs — but codex updates its "Working (Xs)" spinner
    # as an in-place TUI redraw that pipe-pane does NOT emit as lines. So confirm the
    # real state by capturing the pane before declaring anything.
    pane="$(tmux capture-pane -p -t "$p" 2>/dev/null)"
    if printf '%s' "$pane" | grep -qE 'Working \(|esc to interrupt'; then last[$p]=$now; continue; fi   # still active
    printf '%s' "$pane" | grep -q 'Would you like to run' && { echo "PERM $p"; exit 0; }               # awaiting approval
    echo "IDLE $p"; exit 0                                                                              # genuinely stopped
  done
done
