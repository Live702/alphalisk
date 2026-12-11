#!/usr/bin/env bash
# ws-common.sh — shared helpers for the Workspace Manager.
# Locates the newest roster / workspaces files (command/instances, command/workspaces),
# parses their pipe-delimited tables, and builds a per-window boot plan.
# Source this; do not execute.

WS_SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_COMMAND_DIR="$(cd "$WS_SCRIPTS_DIR/.." && pwd)"
WS_REPO_ROOT="$(cd "$WS_COMMAND_DIR/.." && pwd)"

ws_roster_file()     { ls -1 "$WS_COMMAND_DIR"/instances/instances.md 2>/dev/null | tail -1; }
ws_workspaces_file() { ls -1 "$WS_COMMAND_DIR"/workspaces/workspaces.md 2>/dev/null | tail -1; }

# ws_tmux_name <n> <dir> : mint the deterministic tmux host name for an instance.
# The host is ephemeral and NOT stored (spec instancesv1 §2) — it is observed in the IPT;
# this rule lets any consumer rediscover "the host for instance n" without a stored column.
ws_tmux_name() {
  local label; label=$(basename "$2" | tr 'A-Z' 'a-z' | tr -cd 'a-z0-9')
  echo "tmux_viewer_${label}_$1"
}

# ws_rows <file> <header-first-cell> : print data rows of the fenced pipe-table,
# skipping the header row (first cell == header-first-cell) and any non-table prose.
ws_rows() {
  awk -v hdr="$2" '
    { line=$0; c=gsub(/\|/,"|",line); if (c < 3) next
      split($0, a, "|"); first=a[1]; gsub(/^[ \t]+|[ \t]+$/,"",first)
      if (first=="" || first==hdr) next
      print $0 }' "$1"
}

# ws_field <row> <colnum> : trimmed Nth pipe field
ws_field() { echo "$1" | awk -F'|' -v c="$2" '{v=$c; gsub(/^[ \t]+|[ \t]+$/,"",v); print v}'; }

# ws_instance_row <n> : roster row for instance n
ws_instance_row() {
  ws_rows "$(ws_roster_file)" "n" | while IFS= read -r r; do
    k="$(ws_field "$r" 1)"; [ "$k" = "$1" ] && { echo "$r"; return; }
  done
}

# ws_workspace_row <name> : workspaces row for a workspace
ws_workspace_row() {
  ws_rows "$(ws_workspaces_file)" "workspace" | while IFS= read -r r; do
    k="$(ws_field "$r" 1)"; [ "$k" = "$1" ] && { echo "$r"; return; }
  done
}

# ws_members <name> : space-separated member n's
ws_members() {
  local row; row="$(ws_workspace_row "$1")"; [ -n "$row" ] || return 1
  ws_field "$row" 3 | tr '+' ' '
}

# ws_proc_started <pid> : epoch seconds when the process started (empty if gone)
ws_proc_started() { date -d "$(ps -o lstart= -p "$1" 2>/dev/null)" +%s 2>/dev/null; }

# ws_codex_session <cwd> [limit_epoch] : resolve the codex session for a cwd.
# Echoes "sid|created_epoch|accessed_epoch". If limit_epoch is given, sessions CREATED
# after it are skipped (a process can't run a session created after it started) — this is
# the disqualifier that stops a newer same-cwd session being misattributed.
ws_codex_session() {
  local cwd="$1" limit="${2:-}" f ts created acc id uuid
  uuid='[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
  while IFS= read -r f; do
    head -c 4000 "$f" 2>/dev/null | grep -qF "\"cwd\":\"$cwd\"" || continue
    ts=$(basename "$f" | sed -E 's/^rollout-([0-9]{4}-[0-9]{2}-[0-9]{2})T([0-9]{2})-([0-9]{2})-([0-9]{2})-.*/\1 \2:\3:\4/')
    created=$(date -d "$ts" +%s 2>/dev/null)
    # disqualify only sessions created well AFTER the process started (a different, later
    # session). A resumed session is created before start; a fresh one a few seconds after —
    # so allow a startup grace window (180s) rather than a hard created<=start.
    if [ -n "$limit" ] && [ -n "$created" ] && [ "$created" -gt "$((limit + 180))" ]; then continue; fi
    id=$(basename "$f" | grep -oE "$uuid" | head -1)
    acc=$(stat -c %Y "$f" 2>/dev/null)
    echo "$id|${created:-}|${acc:-}"; return
  done < <(find "$HOME/.codex/sessions" -name 'rollout-*.jsonl' -printf '%T@ %p\n' 2>/dev/null | sort -rn | awk '{print $2}')
}

# ws_claude_session <cwd> [limit_epoch] : resolve the claude session for a cwd.
# Echoes "sid|created_epoch|accessed_epoch".
ws_claude_session() {
  local cwd="$1" limit="${2:-}" enc pd f created acc id
  enc=$(echo "$cwd" | sed 's#[/_.]#-#g'); pd="$HOME/.claude/projects/$enc"
  [ -d "$pd" ] || return
  while IFS= read -r f; do
    created=$(stat -c %W "$f" 2>/dev/null); [ "${created:-0}" = 0 ] && created=$(stat -c %Z "$f" 2>/dev/null)
    # disqualify only sessions created well AFTER the process started (a different, later
    # session). A resumed session is created before start; a fresh one a few seconds after —
    # so allow a startup grace window (180s) rather than a hard created<=start.
    if [ -n "$limit" ] && [ -n "$created" ] && [ "$created" -gt "$((limit + 180))" ]; then continue; fi
    id=$(basename "$f" .jsonl); acc=$(stat -c %Y "$f" 2>/dev/null)
    echo "$id|${created:-}|${acc:-}"; return
  done < <(ls -t "$pd"/*.jsonl 2>/dev/null)
}

# ws_boot_plan <workspace> : one TSV line per member ->
#   role \t agent \t dir \t title \t tmux-wrapper \t client-cmd
# tmux-wrapper is the control-plane session name (— for a self-waking driver).
# client-cmd is the BARE client invocation (no tmux) — the launcher composes the
# headless-create-then-attach itself. Resume when a session-id is known, else fresh.
ws_boot_plan() {
  local ws="$1" n irow agent role dir sid tmuxs name client
  for n in $(ws_members "$ws"); do
    irow="$(ws_instance_row "$n")"; [ -n "$irow" ] || continue
    agent="$(ws_field "$irow" 3)"; role="$(ws_field "$irow" 4)"; dir="$(ws_field "$irow" 5)"
    sid="$(ws_field "$irow" 2)"; name="$(ws_field "$irow" 10)"
    # host name is minted, not stored; a driver (command) self-wakes and needs none
    if [ "$role" = command ]; then tmuxs="—"; else tmuxs="$(ws_tmux_name "$n" "$dir")"; fi
    [ "$sid" = "—" ] && sid=""
    case "$agent" in
      claude) client="claude"; [ -n "$sid" ] && client="claude --resume $sid" ;;
      codex)  client="codex";  [ -n "$sid" ] && client="codex resume $sid" ;;
      *)      client="echo unknown agent $agent" ;;
    esac
    printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$role" "$agent" "$dir" "$name" "$tmuxs" "$client"
  done
}
