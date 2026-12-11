"""Wire protocol and on-disk layout shared by the daemon and the MCP client.

Transport is a unix domain socket carrying newline-delimited JSON. Local-only by
construction: no TCP port is bound, so nothing is reachable off the workstation
and there is no port to collide with.
"""

from __future__ import annotations

import json
import os
import socket
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------- layout

def state_dir() -> Path:
    """Root for socket, pidfile, logs and retained failure artifacts."""
    override = os.environ.get("CGSE_STATE_DIR")
    base = Path(override) if override else Path.home() / ".cgse"
    return base


SOCK_NAME = "daemon.sock"
PID_NAME = "daemon.pid"
LOG_NAME = "daemon.log"
INCOMPLETE_DIR = "incomplete"
LAST_FAILURE = "last_failure.json"
# Short-term helper log. The ONE place the source share URL is kept — it is an
# account-linked identifier and does not belong in the work product.
LAST_SCRAPE = "last_scrape.json"


def sock_path() -> Path:
    return state_dir() / SOCK_NAME


def pid_path() -> Path:
    return state_dir() / PID_NAME


def log_path() -> Path:
    return state_dir() / LOG_NAME


def incomplete_dir() -> Path:
    return state_dir() / INCOMPLETE_DIR


def last_failure_path() -> Path:
    return state_dir() / LAST_FAILURE


def last_scrape_path() -> Path:
    return state_dir() / LAST_SCRAPE


def ensure_state_dir() -> Path:
    d = state_dir()
    d.mkdir(parents=True, exist_ok=True)
    incomplete_dir().mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------- stages

# Every failure names the stage it died in, so a caller can tell a page that
# would not boot from a payload that would not parse from a write that would not
# promote. These strings are part of the tool contract.
STAGES = (
    "daemon",      # daemon lifecycle itself
    "request",     # malformed/rejected request, incl. URL scope refusal
    "boot",        # browser context / page creation
    "navigate",    # page load of the share URL
    "load",        # inducing the client to fetch the conversation
    "extract",     # capturing the underlying payload
    "parse",       # payload -> turns
    "render",      # turns -> markdown
    "reconcile",   # completeness check
    "write",       # writing the uncommitted artifact
    "promote",     # atomic rename to the final path
)


class CgseError(Exception):
    """Carries the stage so the failure is never anonymous."""

    def __init__(self, stage: str, code: str, message: str, detail: Any = None):
        super().__init__(message)
        self.stage = stage
        self.code = code
        self.message = message
        self.detail = detail

    def to_response(self) -> dict:
        return {
            "ok": False,
            "stage": self.stage,
            "code": self.code,
            "error": self.message,
            "detail": self.detail,
        }


# ---------------------------------------------------------------- framing

def send_line(sock: socket.socket, obj: dict) -> None:
    sock.sendall((json.dumps(obj) + "\n").encode("utf-8"))


def recv_line(sock: socket.socket, timeout: float | None = None) -> dict | None:
    """Read one newline-terminated JSON object. None on clean EOF."""
    if timeout is not None:
        sock.settimeout(timeout)
    buf = bytearray()
    while True:
        try:
            chunk = sock.recv(65536)
        except socket.timeout as exc:
            raise CgseError("daemon", "timeout", "timed out waiting for daemon reply") from exc
        if not chunk:
            if not buf:
                return None
            break
        buf.extend(chunk)
        if b"\n" in buf:
            break
    line, _, _ = bytes(buf).partition(b"\n")
    if not line.strip():
        return None
    return json.loads(line.decode("utf-8"))


def daemon_alive() -> bool:
    """True when a daemon is bound to the socket and answering.

    Checked by connecting rather than by reading the pidfile: a stale pidfile
    outlives its process, and a liveness answer that can lie is worse than none.
    """
    p = sock_path()
    if not p.exists():
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(2.0)
            s.connect(str(p))
        return True
    except OSError:
        return False


def call(op: str, args: dict | None = None, timeout: float = 300.0) -> dict:
    """Single request/response round trip against the running daemon."""
    p = sock_path()
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect(str(p))
    except OSError as exc:
        raise CgseError(
            "daemon", "not_running",
            "no daemon is listening; call start first",
            {"socket": str(p)},
        ) from exc
    try:
        send_line(s, {"op": op, "args": args or {}})
        reply = recv_line(s, timeout=timeout)
        if reply is None:
            raise CgseError("daemon", "no_reply", "daemon closed the connection without replying")
        return reply
    finally:
        s.close()
