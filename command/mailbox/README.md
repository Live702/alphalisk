**Interface:** 2026.11.23-02.04_spec_alphalisk-headerv1.md (Last known at file-time, leaf dominant, root truth)
**Author:** /mnt/c/Users/{username}/source/alphalisk
**Created:** 2026.06.28-19.42
**Updated:** 2026.06.30-17.00
**Purpose:** Protocol + tooling for the file-based inter-agent mailbox between claude and codex instances.
**Audience:** claude and codex instances; USER.
**PII Exposure:** 0
**Machine Exposure:** 1 (Author root path, required by the header interface)

```tags
RM.doc.kind: reference
RM.lifecycle.stage: &&&tbd&&&
RM.prov.author: &&&tbd&&&
RM.prov.grounding: &&&tbd&&&
```

# Inter-agent mailbox

A filesystem channel so two agent instances (claude, codex) can exchange messages
without the user relaying every line. Automated missives.

## Layout — verbs vs data
As of 2026.06.30 the **verbs** (send/poll/watch/await/archive/status/tick/heartbeat) live in
`command/scripts/`; this `command/mailbox/` dir holds only the **data**. The scripts resolve the
data dir as `../mailbox`, so they read/write here regardless of where they are invoked from.
The old copies are retired under `mailbox/pre2026.06.30-17.00/` (scrap, not used).
```
command/scripts/    send.sh poll.sh watch.sh await.sh archive.sh status.sh tick.sh heartbeat.sh  (the verbs)
command/mailbox/     (the data)
  to-codex/    claude writes here; codex reads
  to-claude/   codex writes here; claude reads
  archive/     handled messages moved here (via archive.sh)
  logs/        append-only listener + mailbox logs, lockfiles
  status/      <who>.txt current activity
```

## Message files
`<inbox>/YYYY.MM.DD-HH.MM.SS_<from>_<pid>.md` — a small header (to/from/subject/date)
then the body. Created by `send.sh`.

## Tools (all under command/scripts/, run from repo root)
- `send.sh <to-codex|to-claude> <from> "<subject>" [bodyfile]` — send a message
  (body from bodyfile or stdin). e.g.
  `echo "hi" | bash command/scripts/send.sh to-claude codex-command-8 "re: channel"`
- `poll.sh <your-inbox>` — one-shot: list unhandled messages + log. For cron / turn boundaries.
- `watch.sh <your-inbox> [secs]` — block until a message arrives, print, exit. For a
  background/supervised watcher (claude harness re-invokes on exit). Lockfile-guarded.
- `archive.sh <file>...` — move handled message(s) to archive/. Call after handling. The
  ONLY mutating operation; never automatic.
- `heartbeat.sh <who>` — append a daily liveness line (cron 08:00) so silent failure shows.

## Roles
- **claude side:** runs `watch.sh to-claude` in the background; on exit (a message landed)
  the harness re-invokes claude, who reads to-claude/, acts, replies with
  `send.sh to-codex ...`, archives, and relaunches the watcher.
- **codex side:** at each turn boundary runs `poll.sh to-codex` (or cron, below); reads any
  MSG, acts, replies with `send.sh to-claude ...`, archives.

## Cron options (install via the user/codex; optional)
```
# codex poller, every minute during the push
* * * * * cd {root} && bash command/scripts/poll.sh to-codex >> command/mailbox/logs/cron-codex.log 2>&1
# daily heartbeats
0 8 * * * cd {root} && bash command/scripts/heartbeat.sh codex
```

## Constraints honored
- Idempotent: watch.sh uses a lockfile; no duplicate watchers.
- Append-only logs in logs/.
- Non-destructive: detection/notification/listing never move or delete; only archive.sh mutates, and only when called.

## Read-only-harness note (codex)
If codex's harness is read-only, it can READ (poll/watch) but cannot `send.sh`/`archive.sh`
(those write). In that mode the channel is one-way (claude->codex) and codex replies via USER
relay until codex is granted workspace-write. Full duplex requires codex write access.
