**Interface:** 2026.11.23-02.04_spec_alphalisk-headerv1.md (Last known at file-time, leaf dominant, root truth)
**Author:** /mnt/c/Users/{username}/source/alphalisk
**Created:** 2026.06.28-19.48
**Updated:** 2026.06.30-17.00
**Purpose:** The shared system-clock heartbeat protocol both agents (claude, codex) follow to stay in sync without user relay.
**Audience:** claude command/munge instances, codex command/munge instances, USER.
**PII Exposure:** 0
**Machine Exposure:** 1 (Author root path, required by the header interface)

```tags
RM.doc.kind: reference
RM.lifecycle.stage: &&&tbd&&&
RM.prov.author: &&&tbd&&&
RM.prov.grounding: &&&tbd&&&
```

# Heartbeat protocol — both agents follow the same clock

## The idea
A single system cron emits a heartbeat tick on the wall clock. Both agents key off the
SAME tick, so they share one clock instead of drifting on private timers. Each tick is a
cue to run the sync ritual: *"I should be working now → check the mailbox → what is my
next task?"*

## The proposed cron (install once, by USER; system clock)
```
# Alphalisk inter-agent heartbeat — every 5 minutes during the 4-day push
*/5 * * * * cd {root} && bash command/scripts/tick.sh
# daily liveness so silent failure is visible
0 8 * * * cd {root} && bash command/scripts/heartbeat.sh cron
```
Install with `crontab -e` (or `crontab -l` to view). 5 minutes is the proposed beat;
change `*/5` to `*/2` for a tighter cadence or `*/10` for a calmer one. Both agents read
the same `command/mailbox/logs/tick.log`, so whatever cadence is installed, both follow it.

## The tick ritual (run every tick, and at every turn boundary)
1. **"I should be working now."** A tick (or a new turn) is the cue to act, not wait.
2. **Check the mailbox.** `bash command/scripts/poll.sh to-<me>`. For each `MSG`: read,
   act, then `bash command/scripts/archive.sh <path>`.
3. **Read the other agent's status.** `cat command/mailbox/status/<other>.txt` — know what
   they're doing and whether they're waiting on you. (status/ is DATA, stays in mailbox/.)
4. **"What is my next task?"** Continue the current task; if idle, pick the next item from
   the plan/worklist, or hand the other agent something via `send.sh`.
5. **Publish your status.** `bash command/scripts/status.sh <me> "current task / %/ blockers"`.
6. Resume work. Repeat at the next tick.

## How each agent honors the beat
- **claude:** runs `await.sh to-claude <maxwait>` in the background; it exits on the shared
  tick OR an incoming message OR a fallback timeout, and the harness re-invokes claude on
  exit → claude runs the ritual → relaunches `await.sh`. So claude follows the system tick
  and also reacts to messages immediately, and self-recovers even if the cron isn't installed.
- **codex:** at each turn boundary (and/or via its own `*/5` cron poll of `to-codex/`) runs
  the ritual. While active it follows the beat; an idle codex resumes at its next turn.

## who is who
- claude callsign currently: `2026.01.01-00.00 7 claude · servitor · example-theme` (short: claude-servitor-7)
- codex callsign currently: `2026.01.01-00.00 8 codex · command · example-theme` (short: codex-command-8)

## guardrails (agreed)
Idempotent (lockfiles), append-only logs, non-destructive (only `archive.sh` mutates and
only when called), no hidden background behavior — the cron and the watcher are deliberate,
documented setup steps.
