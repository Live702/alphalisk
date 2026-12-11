"""The Seed Flow, stage by stage. Pure logic; no MCP, no daemon.

Each public function is one named stage of the flow in
command/global/CLAUDE.md (Seed Flow). A stage that the flow terminates with
STOP raises SeedStop naming the stage and the reason; the caller surfaces it
and declares nothing. Nothing here parks state: a seed wipes, it does not
archive. Nothing here acts on a USERDECIDE item: that list is handed up.

Reading is free. The only functions that write are `wipe`, `config`,
`declare` and `force`, and each says what it wrote.

`force` is the "force oath as seed" path: the same wipe, config, verify and
declare, with the GATE and SURVEY stops bypassed and recorded rather than
obeyed. It needs its own confirm token, FORCE, and refuses only a directory
that is not a root at all.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
from datetime import datetime
from pathlib import Path

HOME = Path.home()
STAMP_RE = re.compile(r"^(\d{4}\.\d{2}\.\d{2}-\d{2}\.\d{2})_(.+)$")
WIPE_NOTE_RE = re.compile(r"^- \d{4}\.\d{2}\.\d{2}.*wiped", re.IGNORECASE)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# An absolute path inside a permission rule: a token rooted at '/' or at a
# drive letter, standing at the start of the rule or after a space, quote or
# paren. '*/tool.exe' is not absolute; '/opt/x/*' is, wherever it points.
ABS_PATH_RE = re.compile(r"(?:(?<=[\s(\"'])|^)(/[^\s\"')]+|[A-Za-z]:\\[^\s\"')]+)")

MAILBOX_SUBDIRS = ("to-claude", "to-codex", "archive", "logs", "status")
MAILBOX_KEEP = ("README.md", "PROTOCOL.md")
EMPTY_DIRS = ("bundles", "brains")
LEDGERS = (("instances", "n"), ("workspaces", "workspace"))
CACHE_NAMES = ("__pycache__",)
CACHE_SUFFIXES = (".pyc", ".lock", ".pid")
SKIP_DIRS = {".git", "__pycache__", "node_modules"}
TEXT_SCAN_MAX = 5 * 1024 * 1024
MCP_TIMEOUT_S = 30


class SeedStop(Exception):
    """A STOP in the flow: the stage, a code, a sentence, and the evidence."""

    def __init__(self, stage: str, code: str, message: str, data: dict | None = None):
        super().__init__(message)
        self.stage, self.code, self.message, self.data = stage, code, message, data or {}

    def to_response(self) -> dict:
        return {"ok": False, "stage": self.stage, "code": self.code,
                "message": self.message, "data": self.data}


# ---------------------------------------------------------------- helpers

def now_stamp() -> str:
    return datetime.now().strftime("%Y.%m.%d-%H.%M")


def dir_label(root: Path) -> str:
    """Mint the declaration dir label from the root basename: drop the leading
    stamp, keep [A-Za-z0-9-], fold everything else to '-'. 2026.09.29-11.06_Host_2
    becomes Host-2, which is the precedent in the registry."""
    base = root.name
    m = STAMP_RE.match(base)
    raw = m.group(2) if m else base
    return re.sub(r"[^A-Za-z0-9-]+", "-", raw).strip("-") or "root"


def scrub(path: str) -> str:
    """Scrub the account segment of a path the way the header interface wants."""
    s = re.sub(r"^(/mnt/[A-Za-z]/Users/)[^/]+/", r"\1{username}/", path)
    s = re.sub(r"^(/home/)[^/]+/", r"\1{username}/", s)
    return re.sub(r"^([A-Za-z]:\\Users\\)[^\\]+\\", r"\1{username}\\", s)


def _norm(p: str) -> str:
    try:
        return str(Path(p).resolve()).rstrip("/")
    except OSError:
        return p.rstrip("/")


def _read_text(p: Path) -> tuple[str, bool]:
    raw = p.read_bytes()
    return raw.decode("utf-8", errors="replace").replace("\r\n", "\n"), b"\r\n" in raw


def _write_text(p: Path, text: str, crlf: bool) -> None:
    if crlf:
        text = text.replace("\n", "\r\n")
    p.write_bytes(text.encode("utf-8"))


def _is_text(p: Path) -> bool:
    try:
        if p.stat().st_size > TEXT_SCAN_MAX:
            return False
        with p.open("rb") as fh:
            return b"\0" not in fh.read(8192)
    except OSError:
        return False


def _walk_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            yield Path(dirpath) / f


def _count_files(d: Path) -> int:
    return sum(1 for _ in _walk_files(d)) if d.is_dir() else 0


def ledger_rows(text: str, header_first: str) -> list[tuple[int, str]]:
    """Entry rows of the fenced pipe table: (line index, line)."""
    rows, infence = [], False
    for i, ln in enumerate(text.split("\n")):
        if ln.startswith("```"):
            infence = not infence
            continue
        if not infence or ln.count("|") < 3:
            continue
        first = ln.split("|")[0].strip()
        if first == "" or first == header_first:
            continue
        rows.append((i, ln))
    return rows


def _field(row: str, col: int) -> str:
    parts = row.split("|")
    return parts[col - 1].strip() if len(parts) >= col else ""


def _header_value(text: str, key: str) -> str | None:
    for ln in text.split("\n")[:15]:
        if ln.startswith(f"**{key}:**"):
            return ln[len(f"**{key}:**"):].strip()
    return None


def _set_header(lines: list[str], key: str, value: str) -> bool:
    for i, ln in enumerate(lines[:15]):
        if ln.startswith(f"**{key}:**"):
            lines[i] = f"**{key}:** {value}"
            return True
    return False


# ---------------------------------------------------------------- processes

def _proc_comm(pid: int) -> str:
    try:
        return (Path(f"/proc/{pid}/comm").read_text()).strip()
    except OSError:
        return ""


def _proc_ppid(pid: int) -> int:
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
    except (OSError, ValueError, IndexError):
        return 0


def _proc_cwd(pid: int) -> str:
    try:
        return os.readlink(f"/proc/{pid}/cwd")
    except OSError:
        return ""


def _proc_start_epoch(pid: int) -> int:
    try:
        btime = next(int(l.split()[1]) for l in Path("/proc/stat").read_text().split("\n")
                     if l.startswith("btime"))
        ticks = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
        return btime + ticks // os.sysconf("SC_CLK_TCK")
    except (OSError, ValueError, StopIteration, IndexError):
        return 0


def self_ancestry(pid: int | None = None) -> list[int]:
    """This process and everything above it. The agent that launched the MCP
    server is in here, which is what 'other than yourself' means."""
    pid = pid or os.getpid()
    out = []
    while pid > 1 and pid not in out:
        out.append(pid)
        pid = _proc_ppid(pid)
    return out


def caller_agent(pid: int | None = None) -> tuple[int, str] | None:
    for p in self_ancestry(pid):
        c = _proc_comm(p)
        if c in ("claude", "codex"):
            return p, c
    return None


def live_processes(root: Path, exclude: list[int]) -> dict:
    """Every claude/codex process rooted here, and every tmux server, by pid.
    Never by name substring."""
    rootn = _norm(str(root))
    agents, tmux = [], []
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        pid = int(entry)
        comm = _proc_comm(pid)
        if comm in ("claude", "codex"):
            cwd = _proc_cwd(pid)
            if cwd == rootn or cwd.startswith(rootn + "/"):
                agents.append({"pid": pid, "comm": comm, "cwd": cwd,
                               "self": pid in exclude})
        elif comm == "tmux: server":
            tmux.append({"pid": pid, "cwd": _proc_cwd(pid)})
    foreign = [a for a in agents if not a["self"]]
    return {"agents": agents, "foreign_agents": foreign, "tmux_servers": tmux}


def resolve_session(root: Path, agent_pid: int, comm: str) -> dict:
    """The pinned resume handle, resolved the way ws-common.sh does it:
    newest session for this cwd, disqualifying any created more than 180 s
    after the process started."""
    start = _proc_start_epoch(agent_pid)
    if comm == "claude":
        enc = re.sub(r"[/_.]", "-", str(root))
        pd = HOME / ".claude" / "projects" / enc
        cands = sorted(pd.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True) if pd.is_dir() else []
        for f in cands:
            try:
                out = subprocess.run(["stat", "-c", "%W %Y", str(f)], capture_output=True, text=True, check=True).stdout.split()
                created, accessed = int(out[0]), int(out[1])
            except (subprocess.CalledProcessError, ValueError, IndexError):
                continue
            if created == 0:
                created = int(f.stat().st_ctime)
            if start and created > start + 180:
                continue
            return {"session_id": f.stem, "created_epoch": created, "accessed_epoch": accessed}
    elif comm == "codex":
        sd = HOME / ".codex" / "sessions"
        cands = sorted(sd.rglob("rollout-*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True) if sd.is_dir() else []
        needle = f'"cwd":"{root}"'
        for f in cands:
            try:
                if needle not in f.open("rb").read(4000).decode("utf-8", "replace"):
                    continue
            except OSError:
                continue
            m = re.match(r"rollout-(\d{4}-\d{2}-\d{2})T(\d{2})-(\d{2})-(\d{2})-", f.name)
            created = int(datetime.strptime(f"{m.group(1)} {m.group(2)}:{m.group(3)}:{m.group(4)}", "%Y-%m-%d %H:%M:%S").timestamp()) if m else 0
            if start and created and created > start + 180:
                continue
            sid = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", f.name)
            return {"session_id": sid.group(0) if sid else f.stem, "created_epoch": created,
                    "accessed_epoch": int(f.stat().st_mtime)}
    return {}


# ---------------------------------------------------------------- GATE

def _require_root(stage: str, root: Path) -> None:
    """A directory with no root pointer beside a command/ tree is not a root.
    This is not a gate on the root's state; it is the check that the tool is
    aimed at a root at all, and nothing bypasses it."""
    if not (root / "CLAUDE.md").is_file() or not (root / "command").is_dir():
        raise SeedStop(stage, "not-a-root",
                       "No root CLAUDE.md pointer beside a command/ tree here; this is not a configured root.",
                       {"root": str(root)})


def _registry_facts(root: Path) -> dict:
    """What the gate reads, without ruling on it: the registry rows, the lines
    whose dir is this root, the mailbox file count, and the prior roots with
    their grep labels. Shared by `gate` (which rules) and `force` (which records)."""
    reg = root / "command" / "instances" / "instances.md"
    rows = ledger_rows(_read_text(reg)[0], "n") if reg.is_file() else []
    rootn = _norm(str(root))
    dirs = [_field(r, 5) for _, r in rows]
    own = [r for (_, r), d in zip(rows, dirs) if _norm(d) == rootn]
    mailbox = root / "command" / "mailbox"
    mb_files = 0
    if mailbox.is_dir():
        for d in list(MAILBOX_SUBDIRS) + [p.name for p in mailbox.iterdir() if p.is_dir() and (p.name.startswith("pre") or p.name == "_archive")]:
            mb_files += _count_files(mailbox / d)
    prior_roots = sorted({d for d in dirs if d and _norm(d) != rootn})
    for name, _ in LEDGERS:
        p = root / "command" / name / f"{name}.md"
        if p.is_file():
            a = _header_value(_read_text(p)[0], "Author") or ""
            if a and Path(a).name != root.name:
                prior_roots.append(a)
    prior_roots = sorted(set(prior_roots))
    return {"rows": rows, "own": own, "mailbox_files": mb_files,
            "prior_roots": prior_roots, "prior_labels": prior_labels(root, prior_roots)}


def gate(root: Path) -> dict:
    """Told to oath as seed? Read the dir column of every registry line."""
    _require_root("gate", root)
    f = _registry_facts(root)
    if f["own"]:
        raise SeedStop("gate", "root-owns-ledger",
                       "This root owns its mailbox and ledger; the state is live, not inherited. "
                       "Seeding here is a wipe of a working root.",
                       {"owning_lines": f["own"]})
    verdict = "empty" if not f["rows"] and f["mailbox_files"] == 0 else "inherited"
    return {"verdict": verdict, "registry_rows": len(f["rows"]), "mailbox_files": f["mailbox_files"],
            "prior_roots": f["prior_roots"], "prior_labels": f["prior_labels"]}


def prior_labels(root: Path, prior_roots: list[str]) -> list[str]:
    """Grep patterns for the prior root: its basename, the part after the
    stamp, and the minted label. Short tokens are dropped: a bare '2' matches
    everything and proves nothing."""
    out = set()
    for r in prior_roots:
        base = Path(r).name
        if base == root.name:
            continue
        m = STAMP_RE.match(base)
        for tok in (base, m.group(2) if m else "", dir_label(Path(base))):
            if len(tok) >= 4 and tok != root.name and tok != dir_label(root):
                out.add(tok)
    return sorted(out)


# ---------------------------------------------------------------- SURVEY

def survey(root: Path, exclude: list[int] | None = None) -> dict:
    exclude = exclude if exclude is not None else self_ancestry()
    gl = root / "command" / "global" / "CLAUDE.md"
    pointer = root / "CLAUDE.md"
    if not pointer.is_file():
        raise SeedStop("survey", "no-root-pointer", "No root CLAUDE.md pointer; this root is unconfigured.")
    if not gl.is_file():
        raise SeedStop("survey", "no-global-claude", "command/global/CLAUDE.md is missing.")
    version = _header_value(_read_text(gl)[0], "Version") or next(
        (ln for ln in _read_text(gl)[0].split("\n") if ln.startswith("**Version:**")), "")
    procs = live_processes(root, exclude)
    if procs["foreign_agents"]:
        raise SeedStop("survey", "live-instance",
                       "Another claude or codex process is alive on this root; never wipe under a live instance.",
                       procs)
    rootn = _norm(str(root))
    tmux_here = [t for t in procs["tmux_servers"] if t["cwd"] == rootn or t["cwd"].startswith(rootn + "/")]
    if tmux_here:
        raise SeedStop("survey", "live-tmux", "A tmux server is rooted here.", {"tmux_servers": tmux_here})
    return {"version": version.strip(), "processes": procs, "self_pids": exclude}


# ---------------------------------------------------------------- INVENTORY

def grep_labels(root: Path, labels: list[str]) -> dict[str, list[tuple[int, str]]]:
    hits: dict[str, list[tuple[int, str]]] = {}
    if not labels:
        return hits
    for f in _walk_files(root):
        if not _is_text(f):
            continue
        try:
            text = _read_text(f)[0]
        except OSError:
            continue
        found = [(i + 1, ln) for i, ln in enumerate(text.split("\n")) if any(l in ln for l in labels)]
        if found:
            hits[str(f.relative_to(root))] = found
    return hits


def _abs_rules(settings: Path) -> list[str]:
    if not settings.is_file():
        return []
    d = json.loads(settings.read_text(encoding="utf-8"))
    return [r for r in d.get("permissions", {}).get("allow", []) if ABS_PATH_RE.search(r)]


def _mcp_servers(root: Path) -> dict:
    p = root / ".mcp.json"
    if not p.is_file():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for name, srv in d.get("mcpServers", {}).items():
        cmd = srv.get("command", "")
        out[name] = {"command": cmd, "absolute": os.path.isabs(cmd),
                     "exists": (Path(cmd) if os.path.isabs(cmd) else root / cmd).exists(),
                     "args": srv.get("args"), "env": srv.get("env")}
    return out


def inventory(root: Path, labels: list[str]) -> dict:
    cmd = root / "command"
    mailbox = cmd / "mailbox"
    mb = {d: _count_files(mailbox / d) for d in MAILBOX_SUBDIRS}
    mb_scrap = [p.name for p in mailbox.iterdir() if p.is_dir() and (p.name.startswith("pre") or p.name == "_archive")] if mailbox.is_dir() else []
    ledgers = {}
    for name, hdr in LEDGERS:
        d = cmd / name
        f = d / f"{name}.md"
        ledgers[name] = {
            "entries": len(ledger_rows(_read_text(f)[0], hdr)) if f.is_file() else 0,
            "pre_siblings": sorted(p.name for p in d.iterdir() if p.name.startswith("pre")) if d.is_dir() else [],
            "author": _header_value(_read_text(f)[0], "Author") if f.is_file() else None,
        }
    dirs = {d: _count_files(cmd / d) for d in EMPTY_DIRS}
    caches = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for d in list(dirnames):
            if d in CACHE_NAMES:
                caches.append(str((Path(dirpath) / d).relative_to(root)))
        for f in filenames:
            if f.endswith(CACHE_SUFFIXES):
                caches.append(str((Path(dirpath) / f).relative_to(root)))
    hits = grep_labels(root, labels)
    return {"mailbox": mb, "mailbox_scrap_dirs": mb_scrap, "ledgers": ledgers, "dirs": dirs,
            "caches": sorted(caches), "settings_abs_rules": _abs_rules(root / ".claude" / "settings.json"),
            "mcp_servers": _mcp_servers(root),
            "prior_label_hits": {k: len(v) for k, v in hits.items()}}


# ---------------------------------------------------------------- WIPE

def _empty_dir(d: Path, removed: list[str], root: Path) -> None:
    if not d.is_dir():
        return
    for p in sorted(d.iterdir()):
        removed.append(str(p.relative_to(root)) + ("/" if p.is_dir() else ""))
        shutil.rmtree(p) if p.is_dir() else p.unlink()


def _rewrite_ledger(path: Path, header_first: str, root: Path, stamp: str, removed_rows: list[str]) -> dict:
    text, crlf = _read_text(path)
    rows = ledger_rows(text, header_first)
    lines = text.split("\n")
    drop = {i for i, _ in rows}
    removed_rows.extend(ln for _, ln in rows)
    lines = [ln for i, ln in enumerate(lines) if i not in drop]
    _set_header(lines, "Author", scrub(str(root)))
    _set_header(lines, "Updated", stamp)
    _set_header(lines, "Machine Exposure", "1 (Author root path, required by the header interface)")
    while lines and lines[-1] == "":
        lines.pop()
    lines.append(f"- {stamp.split('-')[0]}: fully wiped for the {dir_label(root)} seed; "
                 "structure retained, no prior state parked.")
    lines.append("")
    _write_text(path, "\n".join(lines), crlf)
    return {"entries_removed": len(rows)}


def wipe(root: Path, confirm: str, exclude: list[int] | None = None) -> dict:
    """Mailbox, ledgers, scratch dirs, caches. Refuses without the literal
    confirm token, refuses a root that owns its ledger, refuses under a live
    instance. Returns everything it removed, by path."""
    if confirm != "WIPE":
        raise SeedStop("wipe", "unconfirmed", "wipe requires confirm='WIPE'; nothing was touched.")
    g = gate(root)
    survey(root, exclude)
    return {"gate": g, **_wipe_surfaces(root, now_stamp())}


def _wipe_surfaces(root: Path, stamp: str) -> dict:
    """The removal itself, with no preconditions checked. `wipe` runs it after
    the gate and the survey; `force` runs it with both bypassed."""
    cmd = root / "command"
    removed: list[str] = []
    mailbox = cmd / "mailbox"
    left_in_mailbox = []
    if mailbox.is_dir():
        for p in sorted(mailbox.iterdir()):
            if p.is_dir() and (p.name.startswith("pre") or p.name == "_archive"):
                removed.append(str(p.relative_to(root)) + "/")
                shutil.rmtree(p)
            elif p.is_dir() and p.name in MAILBOX_SUBDIRS:
                _empty_dir(p, removed, root)
            elif p.name not in MAILBOX_KEEP:
                left_in_mailbox.append(p.name)
    ledgers = {}
    rows_removed: list[str] = []
    for name, hdr in LEDGERS:
        d = cmd / name
        if d.is_dir():
            for p in sorted(d.iterdir()):
                if p.name.startswith("pre"):
                    removed.append(str(p.relative_to(root)) + ("/" if p.is_dir() else ""))
                    shutil.rmtree(p) if p.is_dir() else p.unlink()
        f = d / f"{name}.md"
        if f.is_file():
            ledgers[name] = _rewrite_ledger(f, hdr, root, stamp, rows_removed)
    for d in EMPTY_DIRS:
        _empty_dir(cmd / d, removed, root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for d in list(dirnames):
            if d in CACHE_NAMES:
                p = Path(dirpath) / d
                removed.append(str(p.relative_to(root)) + "/")
                shutil.rmtree(p)
                dirnames.remove(d)
        for f in filenames:
            if f.endswith(CACHE_SUFFIXES):
                p = Path(dirpath) / f
                removed.append(str(p.relative_to(root)))
                p.unlink()
    return {"stamp": stamp, "removed": removed, "ledgers": ledgers,
            "registry_rows_removed": rows_removed, "left_in_mailbox": left_in_mailbox}


# ---------------------------------------------------------------- CONFIG

def _relativize_rule(rule: str, root: Path, prior_roots: list[str]) -> tuple[str, bool]:
    """Rewrite absolute paths in a permission rule to their ./ form. A path
    under this root or a prior root becomes './' + remainder; a path anywhere
    else has no relative form and is left for USER."""
    changed, unresolved = rule, False
    bases = [_norm(str(root))] + [_norm(r) for r in prior_roots]

    def sub(m: re.Match) -> str:
        nonlocal unresolved
        p = m.group(0)
        for b in bases:
            if p == b or p.startswith(b + "/"):
                rest = p[len(b):].lstrip("/")
                return "./" + rest if rest else "./*"
        unresolved = True
        return p

    changed = ABS_PATH_RE.sub(sub, rule)
    return changed, unresolved


def config(root: Path, prior_roots: list[str] | None = None) -> dict:
    prior_roots = prior_roots or []
    out = {"settings": {"path": ".claude/settings.json", "changed": False, "rewritten": [],
                        "unresolved": [], "deduped": 0},
           "mcp": {"path": ".mcp.json", "changed": False, "rewritten": [], "dropped": [], "missing": []}}
    sp = root / ".claude" / "settings.json"
    if sp.is_file():
        d = json.loads(sp.read_text(encoding="utf-8"))
        allow = d.get("permissions", {}).get("allow", [])
        new, seen = [], set()
        for r in allow:
            nr = r
            if ABS_PATH_RE.search(r):
                nr, unresolved = _relativize_rule(r, root, prior_roots)
                if unresolved:
                    out["settings"]["unresolved"].append(r)
                if nr != r:
                    out["settings"]["rewritten"].append([r, nr])
            if nr in seen:
                out["settings"]["deduped"] += 1
                continue
            seen.add(nr)
            new.append(nr)
        if new != allow:
            d["permissions"]["allow"] = new
            sp.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            json.loads(sp.read_text(encoding="utf-8"))
            out["settings"]["changed"] = True
    mp = root / ".mcp.json"
    if mp.is_file():
        d = json.loads(mp.read_text(encoding="utf-8"))
        changed = False
        for name, srv in d.get("mcpServers", {}).items():
            cmd = srv.get("command", "")
            if os.path.isabs(cmd):
                m = re.search(r"(command/mcp/[^/]+/bin/[^/]+)$", cmd)
                if m:
                    srv["command"] = m.group(1)
                    out["mcp"]["rewritten"].append([name, cmd, m.group(1)])
                    changed = True
            for k in ("args", "env"):
                if k in srv and not srv[k]:
                    del srv[k]
                    out["mcp"]["dropped"].append([name, k])
                    changed = True
            if not (root / srv["command"]).exists() and not Path(srv["command"]).exists():
                out["mcp"]["missing"].append([name, srv["command"]])
        if changed:
            mp.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            json.loads(mp.read_text(encoding="utf-8"))
            out["mcp"]["changed"] = True
    return out


# ---------------------------------------------------------------- VERIFY

def mcp_roundtrip(root: Path, command: str) -> dict:
    """Pipe initialize + tools/list into the launcher under a timeout. Never
    exec it bare: it blocks on stdin. Bytecode writing is disabled so the
    check cannot regenerate the cache the wipe removed."""
    launcher = str(root / command) if not os.path.isabs(command) else command
    msgs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "seed-verify", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
    ]
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        proc = subprocess.run([launcher], input="".join(json.dumps(m) + "\n" for m in msgs),
                              capture_output=True, text=True, timeout=MCP_TIMEOUT_S, cwd=str(root), env=env)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"no answer within {MCP_TIMEOUT_S}s"}
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
    info, tools = None, []
    for ln in proc.stdout.split("\n"):
        ln = ln.strip()
        if not ln:
            continue
        try:
            m = json.loads(ln)
        except ValueError:
            continue
        if m.get("id") == 1:
            info = m.get("result", {}).get("serverInfo")
        elif m.get("id") == 2:
            tools = [t.get("name") for t in m.get("result", {}).get("tools", [])]
    ok = bool(info) and bool(tools)
    return {"ok": ok, "serverInfo": info, "tools": tools, "exit": proc.returncode,
            "stderr_tail": proc.stderr[-400:] if not ok else ""}


def verify(root: Path, labels: list[str], exclude: list[int] | None = None) -> dict:
    exclude = exclude if exclude is not None else self_ancestry()
    checks, residuals = [], {}

    def check(name: str, ok: bool, detail) -> None:
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    inv = inventory(root, labels)
    mb = inv["mailbox"]
    check("mailbox-empty", all(v == 0 for v in mb.values()) and not inv["mailbox_scrap_dirs"],
          {"counts": mb, "scrap_dirs": inv["mailbox_scrap_dirs"]})
    mailbox = root / "command" / "mailbox"
    check("mailbox-skeleton", all((mailbox / k).is_file() for k in MAILBOX_KEEP) and all((mailbox / d).is_dir() for d in MAILBOX_SUBDIRS),
          {"keep": MAILBOX_KEEP, "dirs": MAILBOX_SUBDIRS})
    for name, _ in LEDGERS:
        l = inv["ledgers"][name]
        author_ok = bool(l["author"]) and Path(l["author"]).name == root.name
        check(f"ledger-{name}", l["entries"] == 0 and not l["pre_siblings"] and author_ok, l)
    check("dirs-empty", all(v == 0 for v in inv["dirs"].values()), inv["dirs"])
    check("caches-gone", not inv["caches"], inv["caches"])
    sp = root / ".claude" / "settings.json"
    try:
        d = json.loads(sp.read_text(encoding="utf-8")) if sp.is_file() else {}
        allow = d.get("permissions", {}).get("allow", [])
        check("settings-json", not inv["settings_abs_rules"] and len(allow) == len(set(allow)),
              {"abs_rules": inv["settings_abs_rules"], "rules": len(allow), "unique": len(set(allow))})
    except ValueError as exc:
        check("settings-json", False, {"error": str(exc)})
    try:
        servers = inv["mcp_servers"]
        for name, s in servers.items():
            rt = mcp_roundtrip(root, s["command"]) if (not s["absolute"] and s["exists"]) else {"ok": False, "error": "command absolute or missing"}
            check(f"mcp-{name}", (not s["absolute"]) and s["exists"] and rt["ok"], {**s, "roundtrip": rt})
        if not servers:
            check("mcp-json", True, {"servers": 0})
    except ValueError as exc:
        check("mcp-json", False, {"error": str(exc)})
    hits = grep_labels(root, labels)
    surfaces = ["command/mailbox", "command/instances", "command/workspaces"] + [f"command/{d}" for d in EMPTY_DIRS] + [".claude/settings.json", ".mcp.json"]
    bad = {}
    for rel, lines in hits.items():
        inside = any(rel == s or rel.startswith(s + "/") for s in surfaces)
        notes = [(n, ln) for n, ln in lines if WIPE_NOTE_RE.match(ln)]
        other = [(n, ln) for n, ln in lines if not WIPE_NOTE_RE.match(ln)]
        if inside and other:
            bad[rel] = other
        elif not inside:
            residuals[rel] = len(lines)
    check("prior-label-grep", not bad, {"patterns": labels, "failing": bad, "residuals_outside_wipe": residuals})
    procs = live_processes(root, exclude)
    rootn = _norm(str(root))
    tmux_here = [t for t in procs["tmux_servers"] if t["cwd"] == rootn or t["cwd"].startswith(rootn + "/")]
    check("processes-only-self", not procs["foreign_agents"] and not tmux_here, procs)
    ok = all(c["status"] == "PASS" for c in checks)
    return {"ok": ok, "checks": checks, "failing": [c["check"] for c in checks if c["status"] == "FAIL"],
            "residuals": residuals}


# ---------------------------------------------------------------- DECLARE

def declare(root: Path, agent: str = "", model: str = "", session_id: str = "",
            theme: str = "seed", spawnstamp: str = "") -> dict:
    """Register as n = 1 in the now-empty registry and mint the Declaration Line."""
    reg = root / "command" / "instances" / "instances.md"
    if not reg.is_file():
        raise SeedStop("declare", "no-registry", "command/instances/instances.md is missing.")
    text, crlf = _read_text(reg)
    rows = ledger_rows(text, "n")
    if rows:
        raise SeedStop("declare", "registry-not-empty",
                       "The registry still carries entry lines; a seed registers only into an empty registry.",
                       {"rows": [ln for _, ln in rows]})
    ca = caller_agent()
    if not agent:
        agent = ca[1] if ca else "claude"
    sess = resolve_session(root, ca[0], ca[1]) if (ca and not session_id) else {}
    sid = session_id or sess.get("session_id") or "&&&tbd&&&"
    stamp = spawnstamp or now_stamp()
    fmt = lambda e: datetime.fromtimestamp(e).strftime("%Y.%m.%d-%H.%M") if e else stamp
    created = fmt(sess.get("created_epoch")) if sess else stamp
    accessed = fmt(sess.get("accessed_epoch")) if sess else stamp
    label = dir_label(root)
    model = model or "&&&tbd&&&"
    name = f"{stamp} {label} 1 {agent} · command · {theme}"
    row = f"1 | {sid} | {agent} | command | {root} | {model} | {created} | {accessed} | {stamp} | {name}"
    lines = text.split("\n")
    infence, header_idx = False, None
    for i, ln in enumerate(lines):
        if ln.startswith("```"):
            if infence:
                break
            infence = True
            continue
        if infence and ln.split("|")[0].strip() == "n":
            header_idx = i
    if header_idx is None:
        raise SeedStop("declare", "no-table", "The registry has no fenced table with an 'n' header.")
    lines.insert(header_idx + 1, row)
    _set_header(lines, "Updated", stamp)
    _set_header(lines, "Machine Exposure",
                "2 (Author root path and instance dir, required by the header and registry interfaces)")
    _write_text(reg, "\n".join(lines), crlf)
    return {"n": 1, "dir_label": label, "spawn_name": name, "row": row,
            "declaration_line": name,
            "prefix_line": f"from {stamp}_{label}_1_{agent}_command_{theme}|",
            "session": sess or {"session_id": sid}}


# ---------------------------------------------------------------- USERDECIDE

def _exposure_tokens(root: Path) -> dict[str, str]:
    toks = {"home": str(HOME)}
    m = re.match(r"^/mnt/([A-Za-z])/Users/([^/]+)/", str(root))
    if m:
        d, acct = m.group(1), m.group(2)
        toks["win-account-wsl"] = f"/mnt/{d}/Users/{acct}"
        toks["win-account"] = f"{d.upper()}:\\Users\\{acct}"
    host = socket.gethostname()
    if host:
        toks["hostname"] = host
    toks["user-at"] = HOME.name + "@"
    return toks


def exposure_scan(root: Path) -> list[dict]:
    toks = _exposure_tokens(root)
    out = []
    for f in _walk_files(root):
        if not _is_text(f):
            continue
        try:
            text = _read_text(f)[0]
        except OSError:
            continue
        low = text.lower()
        found = {k: v for k, v in toks.items() if v.lower() in low}
        emails = sorted(set(EMAIL_RE.findall(text)))
        if not found and not emails:
            continue
        out.append({"file": str(f.relative_to(root)), "machine": sorted(found.values()), "pii": emails,
                    "declared_machine": _header_value(text, "Machine Exposure"),
                    "declared_pii": _header_value(text, "PII Exposure")})
    return out


def userdecide(root: Path, labels: list[str], config_result: dict | None = None,
               verify_result: dict | None = None) -> list[str]:
    items: list[str] = []
    items.append(f"Dir label minted as `{dir_label(root)}` from the root basename, following the "
                 "stamp-stripped, underscore-to-hyphen precedent. Agreed?")
    if config_result:
        for r in config_result["settings"]["unresolved"]:
            items.append(f"Permission rule has no relative form and was left as written: `{r}`. Keep, rewrite, or drop?")
        for name, cmd in config_result["mcp"]["missing"]:
            items.append(f"MCP server `{name}` points at `{cmd}`, which does not exist on disk. Drop it or bootstrap it?")
    cmd = root / "command"
    if (root / ".codex").is_dir():
        items.append(f".codex/ is inherited and outside the wipe ({_count_files(root / '.codex')} files). Keep?")
    lp = root / ".claude" / "settings.local.json"
    if lp.is_file():
        items.append(".claude/settings.local.json is inherited and not named by the flow. Keep?")
    for sub in ("testimonials", "specs"):
        if (cmd / sub).is_dir():
            items.append(f"command/{sub}/ is inherited ({_count_files(cmd / sub)} files). Keep?")
    pre_global = sorted(p.name for p in (cmd / "global").iterdir() if p.name.startswith("pre")) if (cmd / "global").is_dir() else []
    for p in pre_global:
        items.append(f"command/global/{p} is pre* scrap under global/. Keep or delete?")
    outside = sorted(p.name + ("/" if p.is_dir() else "") for p in root.iterdir()
                     if p.name not in ("command", "CLAUDE.md", ".claude", ".codex", ".mcp.json", ".git"))
    for p in outside:
        items.append(f"`{p}` sits at root outside command/ and was not touched. Keep, move, or delete?")
    if verify_result:
        for rel, n in sorted(verify_result.get("residuals", {}).items()):
            items.append(f"VERIFY grep still returns the prior label in `{rel}` ({n} lines), outside the wipe. Scrub or leave?")
    for e in exposure_scan(root):
        decl = f"header declares machine={e['declared_machine']!r} pii={e['declared_pii']!r}" if (e["declared_machine"] or e["declared_pii"]) else "header declares nothing"
        items.append(f"Exposure in `{e['file']}`: machine {e['machine'] or 'none'}, pii {e['pii'] or 'none'}; {decl}. Retain or substitute?")
    for mem in sorted((HOME / ".claude" / "projects").glob("*/memory")) if (HOME / ".claude" / "projects").is_dir() else []:
        n = _count_files(mem)
        items.append(f"Auto-memory store at {mem} holds {n} entr{'y' if n == 1 else 'ies'}; untouched. "
                     + ("Wipe it or leave it?" if n else "It stays unused; acknowledge?"))
    cg = HOME / ".cgse"
    if cg.is_dir():
        pidf = cg / "daemon.pid"
        alive = False
        if pidf.is_file():
            try:
                alive = Path(f"/proc/{int(pidf.read_text().strip())}").exists()
            except (ValueError, OSError):
                alive = False
        items.append(f"cgse daemon state at {cg} ({_count_files(cg)} files, daemon {'ALIVE' if alive else 'not running'}) is machine state outside the root; untouched. Leave it?")
    procs = live_processes(root, self_ancestry())
    for t in procs["tmux_servers"]:
        items.append(f"tmux server pid {t['pid']} (cwd {t['cwd']}) is alive on this box and not on this root; untouched. Leave it?")
    return items


# ---------------------------------------------------------------- RUN

def run(root: Path, confirm: str, agent: str = "", model: str = "", session_id: str = "",
        exclude: list[int] | None = None) -> dict:
    """The whole flow in order, stopping at the first STOP."""
    exclude = exclude if exclude is not None else self_ancestry()
    report: dict = {"root": str(root), "stages": {}, "ready": False}
    try:
        g = gate(root)
        report["stages"]["gate"] = g
        labels = g["prior_labels"]
        if g["verdict"] == "inherited":
            report["stages"]["survey"] = survey(root, exclude)
            report["stages"]["inventory"] = inventory(root, labels)
            report["stages"]["wipe"] = wipe(root, confirm, exclude)
        else:
            report["stages"]["survey"] = survey(root, exclude)
            report["stages"]["wipe"] = {"skipped": "nothing inherited; registry and mailbox empty"}
        cfg = config(root, g["prior_roots"])
        report["stages"]["config"] = cfg
        v = verify(root, labels, exclude)
        report["stages"]["verify"] = v
        if not v["ok"]:
            raise SeedStop("verify", "checks-failed", "VERIFY failed; do not declare.", {"failing": v["failing"]})
        report["stages"]["declare"] = declare(root, agent, model, session_id)
        report["stages"]["userdecide"] = userdecide(root, labels, cfg, v)
        report["ready"] = True
        report["say"] = "ready"
    except SeedStop as stop:
        report["stop"] = stop.to_response()
    return report


# ---------------------------------------------------------------- FORCE

def force(root: Path, confirm: str, agent: str = "", model: str = "", session_id: str = "",
          exclude: list[int] | None = None) -> dict:
    """'force oath as seed': the whole flow with the GATE and SURVEY stops
    bypassed. A root that owns its ledger is wiped anyway; a live instance or
    tmux server on it is recorded, not obeyed. Everything after the wipe runs
    exactly as `run` does: CONFIG, VERIFY, DECLARE, USERDECIDE, and a failed
    VERIFY still blocks the declaration, because a seed that cannot prove the
    root vanilla has not made it so. Requires confirm='FORCE'. The only
    refusal left is a directory that is not a root at all."""
    if confirm != "FORCE":
        raise SeedStop("force", "unconfirmed", "force requires confirm='FORCE'; nothing was touched.")
    exclude = exclude if exclude is not None else self_ancestry()
    report: dict = {"root": str(root), "forced": True, "bypassed": [], "stages": {}, "ready": False}
    try:
        _require_root("force", root)
        facts = _registry_facts(root)
        labels, prior = facts["prior_labels"], facts["prior_roots"]
        if facts["own"]:
            report["bypassed"].append({"stage": "gate", "code": "root-owns-ledger",
                                       "owning_lines": facts["own"]})
        report["stages"]["gate"] = {"verdict": "forced", "registry_rows": len(facts["rows"]),
                                    "mailbox_files": facts["mailbox_files"],
                                    "prior_roots": prior, "prior_labels": labels}
        gl = root / "command" / "global" / "CLAUDE.md"
        version = (_header_value(_read_text(gl)[0], "Version") or next(
            (ln for ln in _read_text(gl)[0].split("\n") if ln.startswith("**Version:**")), "")).strip() if gl.is_file() else ""
        procs = live_processes(root, exclude)
        rootn = _norm(str(root))
        tmux_here = [t for t in procs["tmux_servers"] if t["cwd"] == rootn or t["cwd"].startswith(rootn + "/")]
        if procs["foreign_agents"]:
            report["bypassed"].append({"stage": "survey", "code": "live-instance",
                                       "foreign_agents": procs["foreign_agents"]})
        if tmux_here:
            report["bypassed"].append({"stage": "survey", "code": "live-tmux", "tmux_servers": tmux_here})
        report["stages"]["survey"] = {"version": version, "processes": procs, "self_pids": exclude}
        report["stages"]["inventory"] = inventory(root, labels)
        report["stages"]["wipe"] = _wipe_surfaces(root, now_stamp())
        cfg = config(root, prior)
        report["stages"]["config"] = cfg
        v = verify(root, labels, exclude)
        report["stages"]["verify"] = v
        if not v["ok"]:
            raise SeedStop("verify", "checks-failed", "VERIFY failed; do not declare.", {"failing": v["failing"]})
        report["stages"]["declare"] = declare(root, agent, model, session_id)
        report["stages"]["userdecide"] = userdecide(root, labels, cfg, v)
        report["ready"] = True
        report["say"] = "ready"
    except SeedStop as stop:
        report["stop"] = stop.to_response()
    return report
