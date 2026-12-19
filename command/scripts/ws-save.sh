#!/usr/bin/env bash
# ws-save.sh <workspace> — pin each member's current session-id into the instance roster,
# taking the id only from live process evidence in that member's own tmux session.
#   host  : the tmux session minted by ws_tmux_name for the member (every role, command too).
#   claude: ~/.claude/sessions/<pid>.json of a live pid in the pane tree, naming that pid,
#           its start time and the member's dir as cwd.
#   codex : `codex resume <id>` on a live codex command line in the pane tree, or the
#           rollout file it holds open; the process cwd must be the member's dir. A fresh
#           codex whose thread runs in the app-server daemon shows neither; its id is then
#           taken only if no other live codex shares the dir and exactly one rollout for
#           the dir began during the process's lifetime (see ws_resolve_session).
# Paths are compared by device and inode, so case aliases of one folder match.
# Missing, dead or ambiguous evidence keeps that member's pin and is reported; the exit
# status is then 2. A malformed or duplicated member row refuses every write (exit 3).
# The whole workspace is resolved before anything is written. The write holds flock on
# the roster's folder, checks the file is unchanged since it was read, changes only the
# session-id column of the resolved rows, and replaces the file from a temp copy with mv.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/ws-common.sh"
ws="${1:?usage: ws-save.sh <workspace>}"
roster="$(ws_roster_file)"; [ -n "$roster" ] || { echo "no roster file" >&2; exit 1; }
row="$(ws_workspace_row "$ws")"; [ -n "$row" ] || { echo "no such workspace: $ws" >&2; exit 1; }

exec 9<"$(dirname "$roster")"
flock -w 30 9 || { echo "roster is locked by another writer; nothing written" >&2; exit 4; }
hash0=$(sha256sum "$roster" | cut -d' ' -f1)

plan=(); failed=0; refuse=0
for n in $(ws_members "$ws"); do
  rows=$(ws_rows "$roster" "n" | awk -F'|' -v n="$n" '{k=$1; gsub(/^[ \t]+|[ \t]+$/,"",k)} k==n')
  count=$(printf '%s' "$rows" | grep -c '' || true)
  if [ "$count" -eq 0 ]; then echo "n$n: no roster row — FAILED, nothing to pin" >&2; failed=1; continue; fi
  if [ "$count" -gt 1 ]; then echo "n$n: $count roster rows — REFUSED" >&2; refuse=1; continue; fi
  nf=$(printf '%s\n' "$rows" | awk -F'|' '{print NF}')
  if [ "$nf" -ne 10 ]; then echo "n$n: roster row has $nf columns, expected 10 — REFUSED" >&2; refuse=1; continue; fi
  agent="$(ws_field "$rows" 3)"; dir="$(ws_field "$rows" 5)"; old="$(ws_field "$rows" 2)"
  host="$(ws_tmux_name "$n" "$dir")"
  if ! tree=$(ws_pane_tree "$host"); then
    echo "n$n ($agent): no tmux session $host — FAILED, keeping pin ($old)" >&2; failed=1; continue
  fi
  if ! newid=$(ws_resolve_session "$agent" "$dir" $tree); then
    echo "n$n ($agent): $newid — FAILED, keeping pin ($old)" >&2; failed=1; continue
  fi
  if [ "$newid" = "$old" ]; then echo "n$n ($agent): unchanged ($newid)"; continue; fi
  plan+=("$n" "$old" "$newid")
done

if [ "$refuse" -ne 0 ]; then echo "malformed roster rows; nothing written" >&2; exit 3; fi
if [ "${#plan[@]}" -gt 0 ]; then
  python3 -I - "$roster" "$hash0" "${plan[@]}" <<'PY'
import hashlib, os, shutil, sys, tempfile, time
roster, hash0, items = sys.argv[1], sys.argv[2], sys.argv[3:]
digest = lambda: hashlib.sha256(open(roster, 'rb').read()).hexdigest()
if digest() != hash0: sys.exit(print('roster changed while resolving; nothing written', file=sys.stderr) or 5)
lines = open(roster, encoding='utf-8').read().split('\n')
for i in range(0, len(items), 3):
    n, old, new = items[i:i + 3]
    hits = [j for j, l in enumerate(lines) if l.count('|') == 9 and l.split('|')[0].strip() == n]
    if len(hits) != 1: sys.exit(print(f'n{n}: row not found exactly once; nothing written', file=sys.stderr) or 3)
    cells = lines[hits[0]].split('|')
    if cells[1].strip() != old: sys.exit(print(f'n{n}: pin is no longer {old}; nothing written', file=sys.stderr) or 5)
    lead = cells[1][:len(cells[1]) - len(cells[1].lstrip())]
    trail = cells[1][len(cells[1].rstrip()):]
    cells[1] = lead + new + trail
    lines[hits[0]] = '|'.join(cells)
fd, tmp = tempfile.mkstemp(dir=os.path.dirname(roster), prefix='.instances.', suffix='.tmp')
with os.fdopen(fd, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines)); f.flush(); os.fsync(f.fileno())
shutil.copymode(roster, tmp)
time.sleep(float(os.environ.get('WS_SAVE_TEST_DELAY', '0')))   # test hook: widen the race window
if digest() != hash0:
    os.unlink(tmp); sys.exit(print('roster changed during the write; nothing written', file=sys.stderr) or 5)
os.replace(tmp, roster)
PY
  for ((i=0; i<${#plan[@]}; i+=3)); do echo "n${plan[i]}: ${plan[i+1]} -> ${plan[i+2]}"; done
fi
[ "$failed" -eq 0 ] || exit 2
