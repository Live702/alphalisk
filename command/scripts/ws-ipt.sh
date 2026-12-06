#!/usr/bin/env bash
# ws-ipt.sh — generate the Instance Process Table.
#
# The ground-truth view of the live process layer for LLM-instance management.
# Every tmux (server/client) and agent-client (codex/claude) process, with its
# created time, the OS process name, and the tmux ownership / view edges:
#
#   last owned  : (server row)  host agent pids running inside the server's panes
#   last viewed : (client row)  the agent pid in the session this client attaches to
#
# Ownership is server-side by design: tmux decouples a process's lifetime from
# any client, so the SERVER owns the pane host and a client only *views* the
# session the server renders. Rows with neither edge are dangling — a bare
# codex/claude not booted into any workspace.
#
# Discipline this table serves: you own what you spawn (you know its created
# time because you caused it); anything that predates your spawn or appears
# between awareness ticks is unknown until interrogated (over tmux if it is on
# the server; by its own cwd/args if, like a dangling row, it is not).
#
# Usage: bash ws-ipt.sh
set -u

# ---- snapshot every process once: pid -> ppid, comm, created ----
# ps column order fixes parsing: lstart is always 5 whitespace tokens
# (DoW Mon DD HH:MM:SS YYYY); comm goes LAST because it may contain a space
# ("tmux: server"). So pid=$1 ppid=$2 lstart=$3..$7 comm=$8..NF. Date is
# formatted here in bash (PAR avoids bash's readonly-ish PPID builtin).
declare -A PAR COMM CREATED
while IFS='|' read -r pid ppid comm lstart; do
  PAR[$pid]="$ppid"; COMM[$pid]="$comm"
  CREATED[$pid]="$(date -d "$lstart" +%Y.%m.%d-%H.%M.%S 2>/dev/null)"
done < <(ps -eo pid=,ppid=,lstart=,comm= | awk '{
    pid=$1; ppid=$2; ls=$3" "$4" "$5" "$6" "$7;
    comm=$8; for(i=9;i<=NF;i++) comm=comm" "$i;
    print pid"|"ppid"|"comm"|"ls }')

# ---- children map, for descendant walks ----
declare -A KIDS
for p in "${!PAR[@]}"; do KIDS[${PAR[$p]}]+=" $p"; done

is_agent() { [ "${COMM[$1]:-}" = codex ] || [ "${COMM[$1]:-}" = claude ]; }

# host_of <root_pid> : echo the agent pid(s) at/under root (the codex/claude a
# tmux pane actually hosts, reached through the node launcher chain).
host_of() {
  local root="$1" q=("$1") cur hosts=""
  while [ ${#q[@]} -gt 0 ]; do
    cur="${q[0]}"; q=("${q[@]:1}")
    is_agent "$cur" && hosts+="${hosts:+ }$cur"
    for k in ${KIDS[$cur]:-}; do q+=("$k"); done
  done
  echo "$hosts"
}

# ---- tmux edges (only if a server is up) ----
declare -A SESSION_HOST OWNED VIEWED
SERVER_PID=""
for p in "${!COMM[@]}"; do [ "${COMM[$p]}" = "tmux: server" ] && SERVER_PID="$p"; done

if [ -n "$SERVER_PID" ]; then
  while IFS='|' read -r session pane_pid; do
    [ -n "$session" ] || continue
    h="$(host_of "$pane_pid")"
    SESSION_HOST[$session]="$h"
    [ -n "$h" ] && OWNED[$SERVER_PID]+="${OWNED[$SERVER_PID]:+ }$h"
  done < <(tmux list-panes -a -F '#{session_name}|#{pane_pid}' 2>/dev/null)

  while IFS='|' read -r cpid csession; do
    [ -n "$cpid" ] || continue
    VIEWED[$cpid]="${SESSION_HOST[$csession]:-}"
  done < <(tmux list-clients -F '#{client_pid}|#{client_session}' 2>/dev/null)
fi

# ---- select table rows: tmux (server/client) + agent clients ----
rows=()
for p in "${!COMM[@]}"; do
  case "${COMM[$p]}" in
    codex|claude|"tmux: server"|"tmux: client") rows+=("$p") ;;
  esac
done
IFS=$'\n' rows=($(sort -n <<<"${rows[*]}")); unset IFS

# ---- emit ----
printf '%-6s | %-19s | %-15s | %-11s | %-11s\n' pid created "os process name" "last owned" "last viewed"
printf '%-6s-+-%-19s-+-%-15s-+-%-11s-+-%-11s\n' "------" "-------------------" "---------------" "-----------" "-----------"
for p in "${rows[@]}"; do
  printf '%-6s | %-19s | %-15s | %-11s | %-11s\n' \
    "$p" "${CREATED[$p]:-}" "${COMM[$p]}" "${OWNED[$p]:-}" "${VIEWED[$p]:-}"
done
