"""The MCP layer: a thin, stateless client to the daemon.

Nothing durable lives here. The MCP server is launched and killed by whichever
agent client is running; the daemon and its warm browser outlive it. That split
is the whole design — `start` and `stop` are about the daemon's life, not this
process's.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .protocol import (
    CgseError, call, daemon_alive, ensure_state_dir, log_path, pid_path, sock_path,
)

mcp = FastMCP("cgse")

START_WAIT_S = 30.0


def _fmt(reply: dict) -> str:
    """One JSON blob back to the caller. Machine-readable, and the failure
    stage is always present so the model can tell where it died."""
    return json.dumps(reply, indent=2, ensure_ascii=False)


def _err(exc: CgseError) -> str:
    return _fmt(exc.to_response())


def _spawn_daemon() -> dict:
    """Launch the daemon detached so it survives this MCP process."""
    ensure_state_dir()
    python = sys.executable
    env = dict(os.environ)
    env.setdefault("PYTHONUNBUFFERED", "1")
    # Run from the package parent so `-m cgse.daemon` resolves.
    pkg_parent = str(Path(__file__).resolve().parent.parent)
    logfh = open(log_path(), "a", encoding="utf-8")
    proc = subprocess.Popen(
        [python, "-m", "cgse.daemon"],
        cwd=pkg_parent,
        env={**env, "PYTHONPATH": pkg_parent + os.pathsep + env.get("PYTHONPATH", "")},
        stdout=logfh, stderr=logfh, stdin=subprocess.DEVNULL,
        start_new_session=True,
    )
    deadline = time.time() + START_WAIT_S
    while time.time() < deadline:
        if daemon_alive():
            return {"spawned_pid": proc.pid}
        if proc.poll() is not None:
            raise CgseError("daemon", "spawn_failed",
                            f"daemon exited immediately with code {proc.returncode}; see the log",
                            {"log": str(log_path())})
        time.sleep(0.3)
    raise CgseError("daemon", "spawn_timeout",
                    f"daemon did not answer within {START_WAIT_S:.0f}s",
                    {"log": str(log_path())})


@mcp.tool()
def start(warm_browser: bool = True) -> str:
    """Start the cgse daemon (idempotent). Optionally pre-warm the browser.

    The daemon is a single long-lived process holding a headless Chromium. It
    survives this agent session; call stop to release it.
    """
    try:
        if daemon_alive():
            reply = call("status")
            reply.setdefault("data", {})["already_running"] = True
            if warm_browser and reply.get("data", {}).get("browser") == "cold":
                warm = call("warm", timeout=120)
                reply["data"]["warm"] = warm
            return _fmt(reply)
        info = _spawn_daemon()
        reply = call("status")
        reply.setdefault("data", {}).update(info)
        if warm_browser:
            reply["data"]["warm"] = call("warm", timeout=120)
        return _fmt(reply)
    except CgseError as exc:
        return _err(exc)


@mcp.tool()
def stop() -> str:
    """Stop the daemon and close its browser cleanly, releasing all resources.

    Cheap to call. Intended for exactly the case of freeing the machine up —
    before other heavy work, at the end of a session — and re-startable at any time.
    """
    try:
        if not daemon_alive():
            return _fmt({"ok": True, "stage": "daemon", "data": {"state": "already stopped"}})
        reply = call("stop", timeout=30)
        deadline = time.time() + 20
        while time.time() < deadline and daemon_alive():
            time.sleep(0.3)
        reply.setdefault("data", {})["stopped"] = not daemon_alive()
        return _fmt(reply)
    except CgseError as exc:
        return _err(exc)


@mcp.tool()
def status() -> str:
    """Report daemon and browser state, including whether it is busy.

    Answers immediately even while an export is running — it reads daemon state
    and never touches the browser.
    """
    try:
        if not daemon_alive():
            return _fmt({"ok": True, "stage": "daemon",
                         "data": {"state": "cold", "daemon": "not running",
                                  "hint": "call start"}})
        return _fmt(call("status", timeout=15))
    except CgseError as exc:
        return _err(exc)


@mcp.tool()
def flush() -> str:
    """Hard reset: tear the browser down and reinitialize it, keeping the daemon.

    The escape hatch for a wedged browser when a failed export did not recover
    the daemon to a usable idle state.
    """
    try:
        if not daemon_alive():
            return _fmt(CgseError("daemon", "not_running",
                                  "no daemon to flush; call start").to_response())
        return _fmt(call("flush", timeout=120))
    except CgseError as exc:
        return _err(exc)


@mcp.tool()
def export(url: str, root: str = "", out_path: str = "", theme: str = "",
           author_root: str = "") -> str:
    """Export a public ChatGPT share link to a markdown baf.

    url         a https://chatgpt.com/share/<id> link. Share links only —
                private conversation URLs and other hosts are refused.
    root        YOUR current write path (the effort directory you are working
                in). Required unless out_path is absolute.
    out_path    optional override: a directory, or a full path ending .md.
    theme       optional filename theme; defaults to a slug of the title.
    author_root optional root path recorded in the header Author field.

    Returns the promoted path plus a reconciliation report. If completeness
    cannot be established the export FAILS and no file is promoted — the
    incomplete attempt is retained and reachable via last_failure.
    """
    try:
        if not daemon_alive():
            return _fmt(CgseError("daemon", "not_running",
                                  "no daemon running; call start first").to_response())
        args = {"url": url}
        if root:
            args["root"] = root
        if out_path:
            args["out_path"] = out_path
        if theme:
            args["theme"] = theme
        if author_root:
            args["author_root"] = author_root
        return _fmt(call("export", args, timeout=240))
    except CgseError as exc:
        return _err(exc)


@mcp.tool()
def last_failure(include_content: bool = False, max_chars: int = 20000) -> str:
    """Retrieve the most recent failed or incomplete export for inspection.

    The failed attempt is never destroyed and never promoted. It is retained
    under the daemon state directory with an UNCOMMITTED marker in its name so
    it cannot be mistaken for a finished export.
    """
    try:
        if not daemon_alive():
            from .protocol import last_failure_path
            p = last_failure_path()
            if not p.exists():
                return _fmt({"ok": True, "stage": "daemon", "data": {"last_failure": None}})
            return _fmt({"ok": True, "stage": "daemon",
                         "data": {"last_failure": json.loads(p.read_text(encoding="utf-8")),
                                  "note": "read from disk; daemon is not running"}})
        return _fmt(call("last_failure",
                         {"include_content": include_content, "max_chars": max_chars},
                         timeout=30))
    except CgseError as exc:
        return _err(exc)
    except (OSError, ValueError) as exc:
        return _fmt(CgseError("daemon", "unreadable", str(exc)).to_response())


@mcp.tool()
def where() -> str:
    """Report the daemon's state paths — socket, pidfile, log, retained artifacts."""
    from .protocol import incomplete_dir, last_failure_path, last_scrape_path, state_dir
    return _fmt({"ok": True, "stage": "daemon", "data": {
        "state_dir": str(state_dir()),
        "socket": str(sock_path()),
        "pidfile": str(pid_path()),
        "log": str(log_path()),
        "incomplete_dir": str(incomplete_dir()),
        "last_failure_record": str(last_failure_path()),
        "last_scrape_log": str(last_scrape_path()),
    }})


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
