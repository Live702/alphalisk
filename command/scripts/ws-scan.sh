#!/usr/bin/env bash
# ws-scan.sh — READ-ONLY. Discover every live agent instance on this machine and diff it
# against the instance roster. For each live claude/codex process it resolves:
#   agent, pid, session-id, session-created, session-accessed, process-created,
#   tmux-wrapper, cwd, and whether it is registered (its n) or NEW.
# Deterministic, no writes. The canonical "who is alive right now" tool.
#
#   session-id resolution: codex = rollout whose embedded cwd matches AND was created at/before
#   the process started (a process cannot run a session created after it — this disqualifier
#   stops a newer same-cwd session being misattributed); claude = newest jsonl in project dir.
#
# BOUNDARY (known agents only): resolvers exist for codex and claude. Enumerating processes is
# trivial (pgrep); the codified value is the per-agent identity resolution + the created<=start
# disqualifier + tmux-wrapper mapping + roster diff. A new agent type needs its own resolver.
# NOTE: the "tmux" column is the control-plane WRAPPER for a servitor, not an instance.
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/ws-common.sh"

fmt() { [ -n "${1:-}" ] && date -d "@$1" +'%m-%d %H:%M' 2>/dev/null || echo "-"; }

# all descendant pids (incl self) of a pid
descendants() { local pid=$1 c; echo "$pid"; for c in $(pgrep -P "$pid" 2>/dev/null || true); do descendants "$c"; done; }

# pid -> tmux session, by walking each session's pane subtree
declare -A PID2TMUX
if command -v tmux >/dev/null 2>&1; then
  while IFS= read -r s; do
    [ -n "$s" ] || continue
    while IFS= read -r pp; do
      [ -n "$pp" ] || continue
      for p in $(descendants "$pp"); do PID2TMUX[$p]="$s"; done
    done < <(tmux list-panes -s -t "$s" -F '#{pane_pid}' 2>/dev/null || true)
  done < <(tmux ls -F '#{session_name}' 2>/dev/null || true)
fi

# roster session-id -> n
declare -A SID2N
if [ -n "$(ws_roster_file)" ]; then
  while IFS= read -r r; do
    n=$(ws_field "$r" 1); sid=$(ws_field "$r" 2); [ -n "$sid" ] && [ "$sid" != "—" ] && SID2N[$sid]="$n"
  done < <(ws_rows "$(ws_roster_file)" "n")
fi

declare -A SEEN
ROWS=()
scan_agent() { # <agent> <pids...>
  local agent="$1"; shift
  local pid cwd started res sid created acc tmuxs key reg
  for pid in "$@"; do
    cwd=$(readlink "/proc/$pid/cwd" 2>/dev/null) || continue
    [ -n "$cwd" ] || continue
    started=$(ws_proc_started "$pid")
    case "$agent" in
      codex)  res=$(ws_codex_session  "$cwd" "$started") ;;
      claude) res=$(ws_claude_session "$cwd" "$started") ;;
    esac
    [ -n "$res" ] || continue
    IFS='|' read -r sid created acc <<< "$res"
    [ -n "$sid" ] || continue
    key="$agent:$sid"; [ -n "${SEEN[$key]:-}" ] && continue; SEEN[$key]=1
    tmuxs="${PID2TMUX[$pid]:-—}"
    reg="${SID2N[$sid]:-NEW}"; [ "$reg" != "NEW" ] && reg="n$reg"
    ROWS+=("$reg|$agent|$pid|$sid|$created|$acc|$started|$tmuxs|$cwd")
  done
}
scan_agent codex  $(pgrep -f 'bin/codex' 2>/dev/null || true)
scan_agent claude $(pgrep -f 'claude'    2>/dev/null || true)

# --- report ---
printf "%-5s %-6s %-6s %-38s %-12s %-12s %-12s %-26s %s\n" \
  "reg" "agent" "pid" "session-id" "sess-creat" "sess-acces" "proc-creat" "tmux-wrapper" "cwd"
printf -- "%.0s-" {1..160}; echo
new=0; regd=0
for want in reg new; do
  for row in "${ROWS[@]}"; do
    IFS='|' read -r reg agent pid sid created acc started tmuxs cwd <<< "$row"
    if [ "$want" = reg ] && [ "$reg" = NEW ]; then continue; fi
    if [ "$want" = new ] && [ "$reg" != NEW ]; then continue; fi
    printf "%-5s %-6s %-6s %-38s %-12s %-12s %-12s %-26s %s\n" \
      "$reg" "$agent" "$pid" "$sid" "$(fmt "$created")" "$(fmt "$acc")" "$(fmt "$started")" "$tmuxs" "$cwd"
    [ "$reg" = NEW ] && new=$((new+1)) || regd=$((regd+1))
  done
done
echo
echo "live instances: $((regd+new))   registered: $regd   NEW (unregistered): $new"
[ "$new" -gt 0 ] && echo "NEW rows are candidates for a roster line (would need n + role assigned)."
