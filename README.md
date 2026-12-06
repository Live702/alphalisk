# Alphalisk 4.1.0.0

Alphalisk is a behavioural configuration for coding agents (Claude Code, Codex) that work in a shared folder. It is a set of plain Markdown rules, flows and a few shell scripts: no code to build and nothing to install.

## What is in this release

| Path | What it is |
|---|---|
| `CLAUDE.md` | Root pointer. An agent started in this folder reads it, and it sends the agent to the real rules. |
| `command/global/CLAUDE.md` | The rules: spawn declaration and oath, file naming and headers, signals, write gate, flows. Read this first. |
| `command/global/` (other files) | The specs and helpers the rules depend on: instances, workspaces, header, RM header, FAB 1.1 notation, tickets and sprints, ticket system, local commit protocol, bound servitor pattern, tone guide. |
| `command/scripts/` | Mail and process helpers: `send.sh`, `poll.sh`, `watch.sh`, `await.sh`, `archive.sh`, `status.sh`, `tick.sh`, `heartbeat.sh`, `ws-ipt.sh`. |
| `command/mailbox/` | The mail protocol (README, PROTOCOL) and empty inboxes for Claude and Codex. |
| `command/instances/instances.md`, `command/workspaces/workspaces.md` | Empty registries. The first agent to boot registers itself as instance 1. |
| `command/brains/`, `command/bundles/`, `command/exports/` | Empty working folders the flows use. |

## Start

Open Claude Code or Codex in this folder. It reads `CLAUDE.md`, follows the pointer, reads `command/global/CLAUDE.md` in full, registers itself and declares its name. The agent will ask USER (you) for decisions; the rules say when.

## What is not included, and what has not been verified

- **Not shipped:** the start and hook scripts the rules mention (`start-bound.sh`, the session-start hook, the workspace launchers), the seed tool and the share exporter. Flows that call them will report the capability as unavailable. The mail scripts and `ws-ipt.sh` are included.
- **Tested here:** only that the files are present and carry no names, machine paths or project content (the exposure scan listed in the release notes). The mail scripts were not run for this release.
- **Not tested here:** a cold boot of a fresh agent from this folder. Treat the first boot as the test and report what breaks.
- The scripts assume Linux or WSL with `bash`; `ws-ipt.sh` also needs `tmux`.

## License

MIT, see `LICENSE`. The copyright holder is left as the placeholder `{copyright holder}`; replace it before publishing.
