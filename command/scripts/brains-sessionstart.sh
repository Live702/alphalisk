#!/usr/bin/env bash
# SessionStart hook for bound servitors (startup|clear|compact). Prints context; never blocks.
root="$(cd "$(dirname "$0")/../.." && pwd)"
cs="${BRAINS_CALL_SIGN:-}"
src="$(cat 2>/dev/null | grep -o '"source"[^,}]*' | head -1)"
src="${src:-${1:-}}"  # codex passes the source as an argument; claude sends it on stdin
if [ -z "$cs" ]; then echo "BRAINS_CALL_SIGN is not set; this is not a bound servitor start."; exit 0; fi
dir="$root/command/brains/$cs"
newest=""
for f in $(ls -1d "$dir"/*/ 2>/dev/null | sort -r); do
  if ls "$f"*_edex_*.md >/dev/null 2>&1; then newest="$f"; break; fi
done
echo "You are the bound servitor $cs ($src). Read command/global/CLAUDE.md in full, run the Re-oath Flow, then run the Bound Servitor Flow."
if [ -n "$newest" ]; then
  echo "Newest complete brains folder: ${newest#$root/}. Obey its edex (READ / TOUCH / INDEX / SKIP), then VERIFY."
else
  echo "No complete brains folder found under command/brains/$cs: go to REBUILD."
fi
echo "Approved model: ${BOUND_SERVITOR_MODEL:-unset}. Auto-compact window: ${CLAUDE_CODE_AUTO_COMPACT_WINDOW:-unset}."
