"""Invocation without MCP: python -m seed.cli <stage> [--root R] [--confirm WIPE|FORCE].

Useful for telling a fault in the flow from a fault in the MCP wiring, and
for running the protocol from a plain shell.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import flow
from .flow import SeedStop

STAGES = ("gate", "survey", "inventory", "wipe", "config", "verify", "declare", "userdecide", "run", "force")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="seed", description="Run a stage of the Seed Flow.")
    ap.add_argument("stage", choices=STAGES)
    ap.add_argument("--root", default=os.getcwd())
    ap.add_argument("--confirm", default="")
    ap.add_argument("--agent", default="")
    ap.add_argument("--model", default="")
    ap.add_argument("--session-id", default="")
    ap.add_argument("--theme", default="seed")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    try:
        if a.stage == "gate":
            out = flow.gate(root)
        elif a.stage == "survey":
            out = flow.survey(root)
        elif a.stage == "inventory":
            out = flow.inventory(root, flow.gate(root)["prior_labels"])
        elif a.stage == "wipe":
            out = flow.wipe(root, a.confirm)
        elif a.stage == "config":
            out = flow.config(root, flow.gate(root)["prior_roots"])
        elif a.stage == "verify":
            out = flow.verify(root, flow.gate(root)["prior_labels"])
        elif a.stage == "declare":
            out = flow.declare(root, a.agent, a.model, a.session_id, a.theme)
        elif a.stage == "userdecide":
            labels = []
            try:
                labels = flow.gate(root)["prior_labels"]
            except SeedStop:
                pass
            out = flow.userdecide(root, labels, None, flow.verify(root, labels))
        elif a.stage == "force":
            out = flow.force(root, a.confirm, a.agent, a.model, a.session_id)
        else:
            out = flow.run(root, a.confirm, a.agent, a.model, a.session_id)
        print(json.dumps({"ok": True, "stage": a.stage, "data": out}, indent=2, ensure_ascii=False, default=str))
        return 0
    except SeedStop as exc:
        print(json.dumps(exc.to_response(), indent=2, ensure_ascii=False, default=str))
        return 1


if __name__ == "__main__":
    sys.exit(main())
