"""Thin CLI over the same daemon the MCP layer drives.

Exists so the tool can be exercised and debugged without an MCP client in the
loop — the daemon, not the MCP process, is where the behaviour lives, and being
able to hit it directly is what makes a failure diagnosable.
"""

from __future__ import annotations

import argparse
import json
import sys

from .protocol import CgseError, call, daemon_alive


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cgse", description="ChatGPT share-link exporter")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("start", help="start the daemon and warm the browser")
    sub.add_parser("stop", help="stop the daemon")
    sub.add_parser("status", help="daemon + browser state")
    sub.add_parser("flush", help="hard-reset the browser")

    lf = sub.add_parser("last-failure", help="inspect the retained failed attempt")
    lf.add_argument("--content", action="store_true", help="include the artifact body")

    ex = sub.add_parser("export", help="export a share link")
    ex.add_argument("url")
    ex.add_argument("--root", default="", help="caller's current write path")
    ex.add_argument("--out", dest="out_path", default="", help="dir or full .md path")
    ex.add_argument("--theme", default="")
    ex.add_argument("--author-root", dest="author_root", default="")

    args = ap.parse_args(argv)

    try:
        if args.cmd == "start":
            from .mcp_server import _spawn_daemon
            if not daemon_alive():
                _spawn_daemon()
            _print(call("status"))
            _print(call("warm", timeout=120))
        elif args.cmd == "stop":
            if not daemon_alive():
                _print({"ok": True, "data": {"state": "already stopped"}})
            else:
                _print(call("stop", timeout=30))
        elif args.cmd == "status":
            if not daemon_alive():
                _print({"ok": True, "data": {"state": "cold", "daemon": "not running"}})
            else:
                _print(call("status", timeout=15))
        elif args.cmd == "flush":
            _print(call("flush", timeout=120))
        elif args.cmd == "last-failure":
            _print(call("last_failure", {"include_content": args.content}, timeout=30))
        elif args.cmd == "export":
            payload = {"url": args.url}
            for k in ("root", "out_path", "theme", "author_root"):
                v = getattr(args, k, "")
                if v:
                    payload[k] = v
            reply = call("export", payload, timeout=240)
            _print(reply)
            return 0 if reply.get("ok") else 1
    except CgseError as exc:
        _print(exc.to_response())
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
