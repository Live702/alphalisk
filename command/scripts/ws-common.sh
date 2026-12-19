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

# ---------------------------------------------------------------- process-evidence resolver
# Used by ws-save.sh. A session id is taken only from a live process inside the member's
# own tmux pane tree; there is no fallback to "newest transcript for this cwd".

# ws_samefile <a> <b> : true when both paths exist and are the same file or folder
# (device and inode), so /mnt/c/users/x and /mnt/c/Users/X compare equal.
ws_samefile() {
  [ -e "$1" ] && [ -e "$2" ] || return 1
  [ "$(stat -Lc '%d:%i' -- "$1")" = "$(stat -Lc '%d:%i' -- "$2")" ]
}

# ws_pane_tree <tmux-session> : every pane pid of that exact session plus all descendants
ws_pane_tree() {
  local panes
  panes=$(tmux list-panes -s -t "=$1" -F '#{pane_pid}' 2>/dev/null) || return 1
  [ -n "$panes" ] || return 1
  ps -e -o pid=,ppid= | awk -v roots="$panes" '
    BEGIN { n=split(roots, r, /[ \n]+/); for (i=1;i<=n;i++) if (r[i]!="") { want[r[i]]=1; q[++t]=r[i] } }
    { kids[$2]=kids[$2] " " $1 }
    END { while (h<t) { p=q[++h]; print p; m=split(kids[p], k, " "); for (j=1;j<=m;j++) if (!(k[j] in want)) { want[k[j]]=1; q[++t]=k[j] } } }'
}

# ws_resolve_session <agent> <dir> <pid>... : print exactly one session id from process
# evidence and return 0, or print the reason it could not and return 1.
#   claude: ~/.claude/sessions/<pid>.json for a live pid in the tree whose record names
#           that pid and its start time, and whose cwd is the same folder as <dir>.
#   codex : `codex resume <id>` on a live codex command line in the tree, or the
#           rollout-*-<id>.jsonl that process holds open; its cwd must be <dir>.
#           A fresh codex that runs its thread in the app-server daemon shows neither,
#           so then the id is accepted only when it is provably unique: no other live
#           codex outside the tree has <dir> as its cwd, and exactly one rollout's
#           session_meta names <dir> as cwd with a timestamp inside this process's
#           lifetime. Anything else fails.
ws_resolve_session() {
  python3 -I - "$@" <<'PY'
import json, os, re, sys
agent, root, pids = sys.argv[1], sys.argv[2], [p for p in sys.argv[3:] if p.isdigit()]
UUID = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
home = os.path.expanduser('~')
def same(a, b):
    try: return os.path.samefile(a, b)
    except OSError: return False
def start_ticks(pid):
    try: return open(f'/proc/{pid}/stat').read().rsplit(')', 1)[1].split()[19]
    except OSError: return None
if not os.path.isdir(root):
    sys.exit(print(f'root {root} does not exist') or 1)
ids, notes, fresh = set(), [], []
for pid in pids:
    if start_ticks(pid) is None: continue          # gone since the tree was read
    if agent == 'claude':
        rec_path = f'{home}/.claude/sessions/{pid}.json'
        if not os.path.exists(rec_path): continue
        try: rec = json.load(open(rec_path))
        except (OSError, ValueError) as e: notes.append(f'pid {pid}: unreadable record ({e})'); continue
        sid = str(rec.get('sessionId', ''))
        if str(rec.get('pid')) != pid: notes.append(f'pid {pid}: record names pid {rec.get("pid")}'); continue
        if 'procStart' in rec and str(rec['procStart']) != start_ticks(pid):
            notes.append(f'pid {pid}: record start time does not match the live process'); continue
        if not same(str(rec.get('cwd', '')), root): notes.append(f'pid {pid}: record cwd {rec.get("cwd")} is not {root}'); continue
        if not UUID.match(sid): notes.append(f'pid {pid}: record has no valid sessionId'); continue
        ids.add(sid)
    elif agent == 'codex':
        try: argv = open(f'/proc/{pid}/cmdline', 'rb').read().decode(errors='replace').split('\0')
        except OSError: continue
        if not any(os.path.basename(a) == 'codex' for a in argv[:2]): continue
        found = set()
        for i, a in enumerate(argv[:-1]):
            if a == 'resume' and UUID.match(argv[i + 1]): found.add(argv[i + 1])
        try: fds = os.listdir(f'/proc/{pid}/fd')
        except OSError: fds = []
        for fd in fds:
            try: target = os.readlink(f'/proc/{pid}/fd/{fd}')
            except OSError: continue
            m = re.search(r'/rollout-[^/]*-([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.jsonl$', target)
            if m and target.startswith(f'{home}/.codex/sessions/'): found.add(m.group(1))
        if 'app-server' in argv: continue
        if not same(f'/proc/{pid}/cwd', root):
            notes.append(f'pid {pid}: codex cwd is not {root}'); continue
        if found: ids |= found
        else: fresh.append(pid)
    else:
        sys.exit(print(f'unknown agent {agent}') or 1)
if agent == 'codex' and not ids and fresh:
    # fresh codex: no resume id and no rollout fd. Prove a unique rollout or fail.
    hz, btime = os.sysconf('SC_CLK_TCK'), None
    for l in open('/proc/stat'):
        if l.startswith('btime '): btime = int(l.split()[1])
    started = min(btime + int(start_ticks(p)) / hz for p in fresh if start_ticks(p))
    others = []
    for p in filter(str.isdigit, os.listdir('/proc')):
        if p in pids: continue
        try: av = open(f'/proc/{p}/cmdline', 'rb').read().decode(errors='replace').split('\0')
        except OSError: continue
        if 'app-server' in av or not any(os.path.basename(a) == 'codex' for a in av[:2]): continue
        if same(f'/proc/{p}/cwd', root): others.append(p)
    if others:
        notes.insert(0, f'fresh codex, and other live codex pids {",".join(sorted(others, key=int))} share {root}')
    else:
        from datetime import datetime
        cands = []
        base = f'{home}/.codex/sessions'
        for dp, _, fs in os.walk(base):
            for fn in fs:
                if not (fn.startswith('rollout-') and fn.endswith('.jsonl')): continue
                fp = os.path.join(dp, fn)
                try:
                    if os.path.getmtime(fp) < started - 5: continue
                    meta = json.loads(open(fp, encoding='utf-8', errors='replace').readline())
                except (OSError, ValueError): continue
                pl = meta.get('payload') or {}
                if meta.get('type') != 'session_meta' or not UUID.match(str(pl.get('id', ''))): continue
                try: ts = datetime.fromisoformat(str(pl.get('timestamp', '')).replace('Z', '+00:00')).timestamp()
                except ValueError: continue
                if ts >= started - 2 and same(str(pl.get('cwd', '')), root): cands.append(pl['id'])
        if len(cands) == 1: ids.add(cands[0])
        else: notes.insert(0, f'fresh codex: {len(cands)} rollouts for {root} started in its lifetime'
                                + (f' ({", ".join(sorted(cands))})' if cands else ''))
if len(ids) == 1:
    print(ids.pop()); sys.exit(0)
why = 'no live process evidence' if not ids else 'ambiguous: ' + ', '.join(sorted(ids))
print('; '.join([why] + notes)); sys.exit(1)
PY
}
