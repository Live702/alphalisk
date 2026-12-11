#!/usr/bin/env bash
# Usage: start-bound.sh <call sign> <model> [auto-compact window]
# The agent is read from the call sign ({dir}_{n}_{agent}_{role}_{theme}): claude or codex.
cd "$(dirname "$0")/../.."
export BRAINS_CALL_SIGN="$1" BOUND_SERVITOR_MODEL="$2" CLAUDE_CODE_AUTO_COMPACT_WINDOW="${3:-200000}"
agent="$(printf '%s' "$BRAINS_CALL_SIGN" | cut -d_ -f3)"
case "$agent" in
  claude)
    exec claude --permission-mode auto --model "$BOUND_SERVITOR_MODEL" --settings "command/brains/$BRAINS_CALL_SIGN/settings.json" ;;
  codex)
    # Codex has no per-session settings file: the start prompt carries the startup hook's text, and
    # developer instructions, which survive compaction, carry the after-compaction RECOVER rule.
    # (Codex compacts server-side, so a local compaction prompt is ignored.)
    di="$(tr '\n' ' ' < command/scripts/codex-bound-instructions.md)"
    exec codex -m "$BOUND_SERVITOR_MODEL" \
      -c "model_auto_compact_token_limit=$CLAUDE_CODE_AUTO_COMPACT_WINDOW" \
      -c "developer_instructions=\"$di\"" \
      "$(bash command/scripts/brains-sessionstart.sh startup </dev/null)" ;;
  *)
    echo "start-bound.sh: call sign '$BRAINS_CALL_SIGN' names no agent (claude or codex) in its third field" >&2; exit 2 ;;
esac
