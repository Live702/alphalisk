"""Offline fixture suite for the Seed Flow, on a throwaway root.

These fixtures ASSERT WHAT EACH STAGE MUST FIND. A stage that silently stops
finding something looks exactly like a stage that passed, so every expected
finding is stated here and the suite fails when one disappears.

Run: python tests/test_offline.py   (any python; no MCP needed)
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from seed import flow  # noqa: E402
from seed.flow import SeedStop  # noqa: E402

PRIOR = "/mnt/c/Users/acct/source/context/2026.09.29-11.06_Prior_2"
FAKE_LAUNCHER = """#!/usr/bin/env python3
import sys, json
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    m = json.loads(line)
    if m.get("id") == 1:
        print(json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"serverInfo": {"name": "fake", "version": "0"}}}), flush=True)
    elif m.get("id") == 2:
        print(json.dumps({"jsonrpc": "2.0", "id": 2, "result": {"tools": [{"name": "ping"}]}}), flush=True)
"""


def header(author: str, extra: str = "") -> str:
    return ("**Interface:** x\n" f"**Author:** {author}\n" "**Created:** 2026.07.01-12.28\n"
            "**Updated:** 2026.09.30-14.57\n**Purpose:** p\n**Audience:** a\n"
            "**PII Exposure:** 0\n**Machine Exposure:** 2 (Author root path and instance dir)\n" + extra)


def build_root(tmp: Path, own: bool = False) -> Path:
    root = tmp / "2026.10.01-12.02_Fresh"
    cmd = root / "command"
    (cmd / "global").mkdir(parents=True)
    (root / "CLAUDE.md").write_text("Treat `command/global/CLAUDE.md` as the root Claude.\n")
    (cmd / "global" / "CLAUDE.md").write_text("**Interface:** x\n# CLAUDE.md\n\n**Version:** Alphalisk 9.9 (test)\n")
    (cmd / "global" / "pre2026.08.21").mkdir()
    (cmd / "global" / "pre2026.08.21" / "old.md").write_text("old\n")
    mb = cmd / "mailbox"
    for d in ("to-claude", "to-codex", "archive", "logs", "status", "pre2026.06.30", "_archive"):
        (mb / d).mkdir(parents=True)
    (mb / "to-claude" / "msg1.md").write_text("hi\n")
    (mb / "logs" / "mailbox.log").write_text("log\n")
    (mb / "pre2026.06.30" / "send.sh").write_text("#\n")
    (mb / "_archive" / "x.md").write_text("x\n")
    (mb / "README.md").write_text("readme\n")
    (mb / "PROTOCOL.md").write_text("protocol\n")
    inst = cmd / "instances"
    inst.mkdir()
    dir_col = str(root) if own else PRIOR
    (inst / "instances.md").write_text(
        header(PRIOR) + "\n# instances.md\n\n```\nn | session-id | agent | role | dir | model | created | accessed | verified | names\n"
        f"1 | abc | claude | command | {dir_col} | m | 2026.09.29-23.10 | 2026.09.30-14.57 | 2026.09.30-14.57 | 2026.09.30-14.57 Prior-2 1 claude · command · seed\n```\n\nNotes:\n- 2026.09.29: registry fully wiped for the Prior_2 seed; structure retained.\n")
    (inst / "pre2026.08.31-17.49_instances.md").write_text("scrap\n")
    ws = cmd / "workspaces"
    ws.mkdir()
    (ws / "workspaces.md").write_text(
        header(PRIOR) + "\n# workspaces.md\n\n```\nworkspace | driver-n | members | mailbox-root | notes\nfoo | 1 | 1+2 | mb | n\n```\n\nNotes:\n- 2026.09.29: workspace entries fully wiped for the Prior_2 seed.\n")
    for d in ("bundles", "brains"):
        (cmd / d).mkdir()
    (cmd / "bundles" / "report.md").write_text("bundle\n")
    (cmd / "brains" / "sub").mkdir()
    (cmd / "brains" / "sub" / "v.txt").write_text("v\n")
    (cmd / "testimonials").mkdir()
    (cmd / "testimonials" / "t.md").write_text("t\n")
    fake = cmd / "mcp" / "fake"
    (fake / "bin").mkdir(parents=True)
    (fake / "pkg" / "__pycache__").mkdir(parents=True)
    (fake / "pkg" / "__pycache__" / "m.cpython-312.pyc").write_bytes(b"\0\0")
    launcher = fake / "bin" / "fake-mcp"
    launcher.write_text(FAKE_LAUNCHER)
    launcher.chmod(launcher.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    (root / ".claude").mkdir()
    (root / ".claude" / "scheduled_tasks.lock").write_text("{}\n")
    (root / ".claude" / "settings.json").write_text(json.dumps({"permissions": {"allow": [
        "Read", f"Bash(find {PRIOR}/*)", "Bash(cp ./*)", "Bash(cp ./*)", "Bash(find /opt/elsewhere/*)",
    ]}}, indent=2) + "\n")
    (root / ".mcp.json").write_text(json.dumps({"mcpServers": {"fake": {
        "command": f"{PRIOR}/command/mcp/fake/bin/fake-mcp", "args": [], "env": {}}}}, indent=2) + "\n")
    (root / "leftover.txt").write_text(f"transcript from {PRIOR} mentioning Prior-2\n")
    return root


results = []


def run(name, fn):
    try:
        fn()
        results.append((name, "PASS", ""))
    except AssertionError as exc:
        results.append((name, "FAIL", str(exc)))
    except Exception as exc:  # noqa: BLE001
        results.append((name, "FAIL", f"{type(exc).__name__}: {exc}"))


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="seed-test-"))
    try:
        root = build_root(tmp)
        no_exclude: list[int] = flow.self_ancestry()

        def t_label():
            assert flow.dir_label(Path("/x/2026.09.29-11.06_Host_2")) == "Host-2"
            assert flow.dir_label(Path("/x/2026.08.18-16.04_Docs-push-3")) == "Docs-push-3"
            assert flow.dir_label(root) == "Fresh"
            assert flow.scrub("/mnt/c/Users/acct/source/x") == "/mnt/c/Users/{username}/source/x"
        run("dir_label and scrub", t_label)

        g = {}

        def t_gate():
            g.update(flow.gate(root))
            assert g["verdict"] == "inherited", g
            assert g["registry_rows"] == 1
            assert "Prior_2" in g["prior_labels"] and "Prior-2" in g["prior_labels"], g["prior_labels"]
            assert "2026.09.29-11.06_Prior_2" in g["prior_labels"]
        run("gate: inherited copy", t_gate)

        def t_gate_reject():
            own = build_root(tmp / "own", own=True)
            try:
                flow.gate(own)
                assert False, "gate must REJECT a root that owns its ledger"
            except SeedStop as exc:
                assert exc.code == "root-owns-ledger", exc.code
                assert exc.data["owning_lines"], "owning lines must be surfaced"
        run("gate: rejects a live root", t_gate_reject)

        def t_survey():
            s = flow.survey(root, no_exclude)
            assert "Alphalisk 9.9" in s["version"], s["version"]
            assert s["processes"]["foreign_agents"] == []
        run("survey: version stamp, no foreign process", t_survey)

        def t_wipe_refuses():
            try:
                flow.wipe(root, "", no_exclude)
                assert False, "wipe must refuse without the confirm token"
            except SeedStop as exc:
                assert exc.code == "unconfirmed"
            assert (root / "command" / "mailbox" / "to-claude" / "msg1.md").exists(), "refused wipe must touch nothing"
        run("wipe: refuses unconfirmed", t_wipe_refuses)

        inv = {}

        def t_inventory():
            inv.update(flow.inventory(root, g["prior_labels"]))
            assert inv["mailbox"]["to-claude"] == 1 and inv["mailbox"]["logs"] == 1, inv["mailbox"]
            assert sorted(inv["mailbox_scrap_dirs"]) == ["_archive", "pre2026.06.30"]
            assert inv["ledgers"]["instances"]["entries"] == 1
            assert inv["ledgers"]["instances"]["pre_siblings"] == ["pre2026.08.31-17.49_instances.md"]
            assert inv["ledgers"]["workspaces"]["entries"] == 1
            assert inv["dirs"] == {"bundles": 1, "brains": 1}, inv["dirs"]
            assert any(c.endswith("__pycache__") for c in inv["caches"]) and ".claude/scheduled_tasks.lock" in inv["caches"], inv["caches"]
            assert len(inv["settings_abs_rules"]) == 2, inv["settings_abs_rules"]
            assert inv["mcp_servers"]["fake"]["absolute"] and not inv["mcp_servers"]["fake"]["exists"]
            assert inv["prior_label_hits"].get("leftover.txt") == 1, inv["prior_label_hits"]
            assert "command/instances/instances.md" in inv["prior_label_hits"]
        run("inventory: finds every inherited thing", t_inventory)

        def t_verify_before():
            v = flow.verify(root, g["prior_labels"], no_exclude)
            assert not v["ok"]
            for name in ("mailbox-empty", "ledger-instances", "ledger-workspaces", "dirs-empty", "caches-gone", "settings-json", "mcp-fake"):
                assert name in v["failing"], (name, v["failing"])
        run("verify: fails before the wipe, naming each check", t_verify_before)

        w = {}

        def t_wipe():
            w.update(flow.wipe(root, "WIPE", no_exclude))
            mb = root / "command" / "mailbox"
            assert not (mb / "pre2026.06.30").exists() and not (mb / "_archive").exists()
            assert (mb / "README.md").exists() and (mb / "PROTOCOL.md").exists()
            for d in ("to-claude", "to-codex", "archive", "logs", "status"):
                assert (mb / d).is_dir() and not any((mb / d).iterdir()), d
            text = (root / "command" / "instances" / "instances.md").read_text()
            assert flow.ledger_rows(text, "n") == [], "entry lines must be gone"
            assert f"**Author:** {flow.scrub(str(root))}" in text, text[:300]
            assert "fully wiped for the Fresh seed" in text
            assert "n | session-id" in text, "header row must survive"
            assert not (root / "command" / "instances" / "pre2026.08.31-17.49_instances.md").exists()
            wtext = (root / "command" / "workspaces" / "workspaces.md").read_text()
            assert flow.ledger_rows(wtext, "workspace") == []
            assert not any((root / "command" / "bundles").iterdir()) and (root / "command" / "bundles").is_dir()
            assert not any((root / "command" / "brains").iterdir())
            assert not (root / ".claude" / "scheduled_tasks.lock").exists()
            assert not (root / "command" / "mcp" / "fake" / "pkg" / "__pycache__").exists()
            assert (root / "command" / "testimonials" / "t.md").exists(), "testimonials are outside the wipe"
            assert (root / "command" / "global" / "pre2026.08.21" / "old.md").exists(), "pre* under global/ is USER's"
            assert (root / "leftover.txt").exists(), "root files outside command/ are USER's"
            assert w["registry_rows_removed"] and w["removed"], w
        run("wipe: removes exactly what the flow names", t_wipe)

        cfg = {}

        def t_config():
            cfg.update(flow.config(root, g["prior_roots"]))
            s = cfg["settings"]
            assert s["changed"] and s["deduped"] == 1, s
            assert [f"Bash(find {PRIOR}/*)", "Bash(find ./*)"] in s["rewritten"], s["rewritten"]
            assert s["unresolved"] == ["Bash(find /opt/elsewhere/*)"], s["unresolved"]
            allow = json.loads((root / ".claude" / "settings.json").read_text())["permissions"]["allow"]
            assert allow == ["Read", "Bash(find ./*)", "Bash(cp ./*)", "Bash(find /opt/elsewhere/*)"], allow
            m = cfg["mcp"]
            assert m["changed"] and m["rewritten"][0][2] == "command/mcp/fake/bin/fake-mcp", m
            assert sorted(d[1] for d in m["dropped"]) == ["args", "env"]
            srv = json.loads((root / ".mcp.json").read_text())["mcpServers"]["fake"]
            assert srv == {"command": "command/mcp/fake/bin/fake-mcp"}, srv
        run("config: relativizes, dedupes, reports the unresolvable", t_config)

        v = {}

        def t_verify_after():
            v.update(flow.verify(root, g["prior_labels"], no_exclude))
            # the unresolved /opt rule is an absolute path the flow could not rewrite: VERIFY must say so
            assert "settings-json" in v["failing"], v["failing"]
            mcp_check = next(c for c in v["checks"] if c["check"] == "mcp-fake")
            assert mcp_check["status"] == "PASS", mcp_check
            assert mcp_check["detail"]["roundtrip"]["tools"] == ["ping"]
            grep = next(c for c in v["checks"] if c["check"] == "prior-label-grep")
            assert grep["status"] == "PASS", grep
            assert v["residuals"] == {"leftover.txt": 1}, v["residuals"]
            # clear the unresolvable rule as USER would, then VERIFY must pass outright
            sp = root / ".claude" / "settings.json"
            d = json.loads(sp.read_text()); d["permissions"]["allow"].remove("Bash(find /opt/elsewhere/*)")
            sp.write_text(json.dumps(d, indent=2) + "\n")
            v.clear(); v.update(flow.verify(root, g["prior_labels"], no_exclude))
            assert v["ok"], v["failing"]
        run("verify: passes after the wipe, residual outside named", t_verify_after)

        def t_verify_catches_regression():
            (root / ".claude" / "stray.lock").write_text("x")
            vv = flow.verify(root, g["prior_labels"], no_exclude)
            assert vv["failing"] == ["caches-gone"], vv["failing"]
            (root / ".claude" / "stray.lock").unlink()
        run("verify: a reintroduced lock is found", t_verify_catches_regression)

        d = {}

        def t_declare():
            d.update(flow.declare(root, agent="claude", model="fable-5.1", session_id="sid-1", spawnstamp="2026.10.01-13.00"))
            assert d["n"] == 1 and d["dir_label"] == "Fresh"
            assert d["declaration_line"] == "2026.10.01-13.00 Fresh 1 claude · command · seed", d
            assert d["prefix_line"] == "from 2026.10.01-13.00_Fresh_1_claude_command_seed|", d
            text = (root / "command" / "instances" / "instances.md").read_text()
            rows = flow.ledger_rows(text, "n")
            assert len(rows) == 1 and rows[0][1].startswith("1 | sid-1 | claude | command |"), rows
            assert "**Updated:** 2026.10.01-13.00" in text
            try:
                flow.declare(root, agent="claude", session_id="sid-2")
                assert False, "a second declare must refuse a non-empty registry"
            except SeedStop as exc:
                assert exc.code == "registry-not-empty"
            try:
                flow.gate(root)
                assert False, "after declare the root owns its ledger: gate must REJECT"
            except SeedStop as exc:
                assert exc.code == "root-owns-ledger"
        run("declare: registers n=1, then the root is live", t_declare)

        def t_userdecide():
            items = flow.userdecide(root, g["prior_labels"], cfg, v)
            joined = "\n".join(items)
            assert "Dir label minted as `Fresh`" in joined
            assert "Bash(find /opt/elsewhere/*)" in joined, "unresolved rule must be handed up"
            assert "command/testimonials/" in joined
            assert "command/global/pre2026.08.21" in joined
            assert "`leftover.txt` sits at root outside command/" in joined
            assert "VERIFY grep still returns the prior label in `leftover.txt`" in joined
            assert all(i.rstrip().endswith("?") for i in items), [i for i in items if not i.rstrip().endswith("?")]
        run("userdecide: every unowned decision is a question", t_userdecide)

        def t_run_stops_on_live_root():
            r = flow.run(root, "WIPE")
            assert not r["ready"] and r["stop"]["stage"] == "gate" and r["stop"]["code"] == "root-owns-ledger", r.get("stop")
        run("run: stops at the gate on a live root", t_run_stops_on_live_root)

        def t_run_full():
            fresh = build_root(tmp / "full")
            r = flow.run(fresh, "WIPE", agent="claude", model="m", session_id="sid-9", exclude=no_exclude)
            assert "stop" in r and r["stop"]["stage"] == "verify", r.get("stop")  # the /opt rule stays unresolvable
            assert r["stages"]["verify"]["failing"] == ["settings-json"], r["stages"]["verify"]["failing"]
            sp = fresh / ".claude" / "settings.json"
            dd = json.loads(sp.read_text()); dd["permissions"]["allow"].remove("Bash(find /opt/elsewhere/*)")
            sp.write_text(json.dumps(dd, indent=2) + "\n")
            r2 = flow.run(fresh, "WIPE", agent="claude", model="m", session_id="sid-9", exclude=no_exclude)
            # the first run already wiped and re-authored the ledgers; with nothing inherited left,
            # a re-entry lands where the record says and completes
            assert r2["ready"], r2.get("stop")
            assert r2["stages"]["wipe"] == {"skipped": "nothing inherited; registry and mailbox empty"}, r2["stages"]["wipe"]
        run("run: pipeline stops at verify and reports every stage", t_run_full)

        def t_run_full_clean():
            clean = build_root(tmp / "clean")
            sp = clean / ".claude" / "settings.json"
            dd = json.loads(sp.read_text()); dd["permissions"]["allow"].remove("Bash(find /opt/elsewhere/*)")
            sp.write_text(json.dumps(dd, indent=2) + "\n")
            r = flow.run(clean, "WIPE", agent="claude", model="m", session_id="sid-9", exclude=no_exclude)
            assert r["ready"] and r["say"] == "ready", r.get("stop")
            assert r["stages"]["declare"]["n"] == 1
            assert any("leftover.txt" in i for i in r["stages"]["userdecide"])
        run("run: a clean inherited copy ends ready", t_run_full_clean)

        def t_force_refuses_unconfirmed():
            own = build_root(tmp / "force-unconfirmed", own=True)
            try:
                flow.force(own, "WIPE", exclude=no_exclude)
                assert False, "force must refuse any token but FORCE"
            except SeedStop as exc:
                assert exc.code == "unconfirmed", exc.code
            assert (own / "command" / "mailbox" / "to-claude" / "msg1.md").exists(), "refused force must touch nothing"
        run("force: refuses without its own token", t_force_refuses_unconfirmed)

        def t_force_not_a_root():
            bare = tmp / "not-a-root"
            bare.mkdir()
            r = flow.force(bare, "FORCE", exclude=no_exclude)
            assert r["stop"]["code"] == "not-a-root", r.get("stop")
        run("force: still refuses a directory that is not a root", t_force_not_a_root)

        def t_force_live_root():
            own = build_root(tmp / "force-own", own=True)
            sp = own / ".claude" / "settings.json"
            dd = json.loads(sp.read_text()); dd["permissions"]["allow"].remove("Bash(find /opt/elsewhere/*)")
            sp.write_text(json.dumps(dd, indent=2) + "\n")
            try:
                flow.gate(own)
                assert False, "fixture must be a root the gate rejects"
            except SeedStop as exc:
                assert exc.code == "root-owns-ledger"
            r = flow.force(own, "FORCE", agent="claude", model="m", session_id="sid-f", exclude=no_exclude)
            assert r["forced"] and r["ready"] and r["say"] == "ready", r.get("stop")
            assert [b["stage"] for b in r["bypassed"]] == ["gate"], r["bypassed"]
            assert r["bypassed"][0]["code"] == "root-owns-ledger" and r["bypassed"][0]["owning_lines"]
            assert r["stages"]["gate"]["verdict"] == "forced"
            assert r["stages"]["wipe"]["registry_rows_removed"], "the owning line must be wiped"
            text = (own / "command" / "instances" / "instances.md").read_text()
            rows = flow.ledger_rows(text, "n")
            assert len(rows) == 1 and rows[0][1].startswith("1 | sid-f | claude | command |"), rows
            assert "fully wiped for the Fresh seed" in text
            assert r["stages"]["declare"]["prefix_line"].endswith("_Fresh_1_claude_command_seed|")
            assert (own / "command" / "testimonials" / "t.md").exists(), "force wipes the same surfaces, no more"
            assert (own / "leftover.txt").exists()
            assert any("leftover.txt" in i for i in r["stages"]["userdecide"])
        run("force: wipes a root the gate rejects and ends ready", t_force_live_root)

        def t_force_stops_on_failed_verify():
            own = build_root(tmp / "force-verify", own=True)
            r = flow.force(own, "FORCE", agent="claude", model="m", session_id="sid-f", exclude=no_exclude)
            assert not r["ready"] and r["stop"]["stage"] == "verify", r.get("stop")
            assert r["stages"]["verify"]["failing"] == ["settings-json"], r["stages"]["verify"]["failing"]
            assert "declare" not in r["stages"], "a failed VERIFY must block the declaration under force too"
            assert flow.ledger_rows((own / "command" / "instances" / "instances.md").read_text(), "n") == []
        run("force: a failed VERIFY still blocks the declaration", t_force_stops_on_failed_verify)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    failed = 0
    for name, status, detail in results:
        print(f"{status} {name}" + (f": {detail}" if detail else ""))
        failed += status == "FAIL"
    print(f"\n{len(results) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
