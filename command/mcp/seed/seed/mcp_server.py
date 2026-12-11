"""The MCP layer: one tool per stage of the Seed Flow, plus `run` and `force`.

Stateless and thin. Every tool takes `root` (defaults to the directory this
server was launched in, which is the root the agent client is standing in)
and returns one JSON blob with the stage named, so the model can tell where
it stopped. The destructive stage, `wipe`, needs the literal confirm token
and re-runs the gate and the process survey before it touches anything.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from . import flow
from .flow import SeedStop

mcp = FastMCP("seed")


def _root(root: str) -> Path:
    return Path(root or os.getcwd()).resolve()


def _fmt(stage: str, data) -> str:
    return json.dumps({"ok": True, "stage": stage, "data": data}, indent=2, ensure_ascii=False, default=str)


def _stop(exc: SeedStop) -> str:
    return json.dumps(exc.to_response(), indent=2, ensure_ascii=False, default=str)


@mcp.tool()
def gate(root: str = "") -> str:
    """GATE: may this root be seeded at all? Reads the dir column of every
    registry line. REJECTS a root that owns its ledger (live state), reports
    `empty` when registry and mailbox are both empty, `inherited` otherwise.
    Also returns the prior root(s) and the grep labels derived from them.
    Read only."""
    try:
        return _fmt("gate", flow.gate(_root(root)))
    except SeedStop as exc:
        return _stop(exc)


@mcp.tool()
def survey(root: str = "") -> str:
    """SURVEY: the global CLAUDE.md version stamp, and every claude, codex or
    tmux process alive on this root other than the caller's own ancestry (by
    pid, never by name substring). STOPS if any is found. Read only."""
    try:
        return _fmt("survey", flow.survey(_root(root)))
    except SeedStop as exc:
        return _stop(exc)


@mcp.tool()
def inventory(root: str = "", labels: list[str] | None = None) -> str:
    """INVENTORY: counts of everything the wipe owns — mailbox, ledger entry
    lines and pre* siblings, scratch dirs, caches/locks/pids, absolute-path
    permission rules, MCP commands tested on disk, and a grep of the whole
    root for the prior label(s). `labels` defaults to gate's prior_labels.
    Read only."""
    try:
        r = _root(root)
        labels = labels if labels is not None else flow.gate(r)["prior_labels"]
        return _fmt("inventory", flow.inventory(r, labels))
    except SeedStop as exc:
        return _stop(exc)


@mcp.tool()
def wipe(root: str = "", confirm: str = "") -> str:
    """WIPE (destructive): mailbox scrap and contents, ledger entry lines and
    pre* siblings (headers re-authored to this root, Updated stamped, wipe note
    appended), bundles/brains emptied, every __pycache__,
    *.pyc, *.lock, *.pid deleted. Nothing is parked. Requires confirm='WIPE';
    re-runs GATE and SURVEY first and refuses on either STOP. Returns every
    path removed."""
    try:
        return _fmt("wipe", flow.wipe(_root(root), confirm))
    except SeedStop as exc:
        return _stop(exc)


@mcp.tool()
def config(root: str = "", prior_roots: list[str] | None = None) -> str:
    """CONFIG: rewrite absolute-path permission rules in .claude/settings.json
    to their ./ form, dedupe, validate; rewrite each .mcp.json command to the
    relative launcher path inside this root, drop empty args/env, validate.
    Writes only when something changed. Rules with no relative form are
    reported, never guessed."""
    try:
        r = _root(root)
        prior = prior_roots if prior_roots is not None else flow.gate(r)["prior_roots"]
        return _fmt("config", flow.config(r, prior))
    except SeedStop as exc:
        return _stop(exc)


@mcp.tool()
def verify(root: str = "", labels: list[str] | None = None) -> str:
    """VERIFY: every INVENTORY count is zero or the retained skeleton; ledger
    Authors name this root; settings valid with no absolute rules; each MCP
    launcher answers initialize + tools/list under a timeout with a serverInfo
    and a non-empty tool list (bytecode writing disabled); the prior-label
    grep returns only wipe notes inside the wiped surfaces (hits outside them
    are residuals for USERDECIDE); only the caller's own pid is alive here.
    Three outcomes per check are not needed here: each either ran and passed
    or ran and failed, and the failing names are listed."""
    try:
        r = _root(root)
        labels = labels if labels is not None else flow.gate(r)["prior_labels"]
        return _fmt("verify", flow.verify(r, labels))
    except SeedStop as exc:
        return _stop(exc)


@mcp.tool()
def declare(root: str = "", agent: str = "", model: str = "", session_id: str = "",
            theme: str = "seed") -> str:
    """DECLARE: register n = 1 in the now-empty registry (refuses otherwise)
    and mint the Declaration Line with theme `seed`. The session id is
    resolved first-party from the calling agent's process the way ws-common
    does, unless given. Returns the spawn name and the `from …|` prefix line
    the agent must emit."""
    try:
        return _fmt("declare", flow.declare(_root(root), agent, model, session_id, theme))
    except SeedStop as exc:
        return _stop(exc)


@mcp.tool()
def userdecide(root: str = "") -> str:
    """USERDECIDE: every decision the seed met and did not own, one line each,
    phrased as a question USER can rule on with a word — judgment calls,
    inherited items outside the wipe, grep residuals, exposure tokens per
    file, stores and processes found alive. Nothing on it is acted on. Read
    only."""
    try:
        r = _root(root)
        g = None
        try:
            g = flow.gate(r)
        except SeedStop:
            pass
        labels = g["prior_labels"] if g else []
        v = flow.verify(r, labels)
        return _fmt("userdecide", flow.userdecide(r, labels, None, v))
    except SeedStop as exc:
        return _stop(exc)


@mcp.tool()
def run(root: str = "", confirm: str = "", agent: str = "", model: str = "",
        session_id: str = "") -> str:
    """The whole Seed Flow in order: GATE → SURVEY → INVENTORY → WIPE → CONFIG
    → VERIFY → DECLARE → USERDECIDE, stopping at the first STOP and reporting
    every stage that ran. Requires confirm='WIPE' for the wipe stage. Ends
    with `ready` only when VERIFY passed and the registry carries the seed."""
    return json.dumps(flow.run(_root(root), confirm, agent, model, session_id),
                      indent=2, ensure_ascii=False, default=str)


@mcp.tool()
def force(root: str = "", confirm: str = "", agent: str = "", model: str = "",
          session_id: str = "") -> str:
    """FORCE ('force oath as seed', destructive): the whole Seed Flow with the
    GATE and SURVEY stops BYPASSED. A root that owns its ledger is wiped
    anyway; a live instance or tmux server on it is recorded under `bypassed`,
    not obeyed. Then CONFIG → VERIFY → DECLARE → USERDECIDE exactly as `run`;
    a failed VERIFY still blocks the declaration. Requires confirm='FORCE'.
    Refuses only a directory that is not a root at all."""
    try:
        return json.dumps(flow.force(_root(root), confirm, agent, model, session_id),
                          indent=2, ensure_ascii=False, default=str)
    except SeedStop as exc:
        return _stop(exc)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
