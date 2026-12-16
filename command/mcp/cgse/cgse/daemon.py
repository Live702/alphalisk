"""The single long-lived daemon: owns the warm browser, serves one export at a time.

Threading rule that shapes this file: Playwright's sync objects may only be
touched by the thread that created them. So exactly one worker thread owns
Playwright and the browser for the daemon's whole life, and the accept loop
never touches them. That is also what lets `status` answer instantly while an
export is in flight — it reads shared state, not the browser.
"""

from __future__ import annotations

import json
import os
import queue
import shutil
import signal
import socket
import sys
import threading
import time
import traceback
from pathlib import Path

from . import extract, reconcile as reconcile_mod, render, turbostream
from .protocol import (
    CgseError, ensure_state_dir, incomplete_dir, last_failure_path,
    last_scrape_path, log_path, pid_path, recv_line, send_line, sock_path,
)

# ---------------------------------------------------------------- timeouts
NAV_TIMEOUT_MS = 45_000        # page boot / navigation
LOAD_SETTLE_S = 25.0           # inducing the client to fetch the conversation
JOB_TIMEOUT_S = 180.0          # whole export, worker side
BROWSER_LAUNCH_TIMEOUT_MS = 60_000

# A headless Chromium advertising HeadlessChrome is often served a challenge
# page. The content is public and needs no login, so the daemon sends a standard
# desktop UA and the user's own shared page loads normally.
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36")


def _log(msg: str) -> None:
    """Write once. The daemon is spawned with stderr redirected into this same
    file, so writing to both duplicated every line."""
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}\n"
    try:
        with open(log_path(), "a", encoding="utf-8") as fh:
            fh.write(line)
        return
    except OSError:
        pass
    sys.stderr.write(line)
    sys.stderr.flush()


def _descendants(root_pid: int) -> list[int]:
    """Every process under root_pid, deepest first. Linux /proc only."""
    kids: dict[int, list[int]] = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text()
            ppid = int(stat.rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        kids.setdefault(ppid, []).append(int(entry.name))

    out: list[int] = []
    stack = list(kids.get(root_pid, []))
    while stack:
        pid = stack.pop()
        out.append(pid)
        stack.extend(kids.get(pid, []))
    out.reverse()
    return out


def _sweep_children(root_pid: int) -> int:
    """Last-resort reap so `stop` actually frees the machine.

    Graceful close is tried first and is the normal path. This exists because a
    browser that survives `stop` defeats the entire reason `stop` is offered —
    the user calls it to get the machine back, and a green reply over five live
    Chromium processes is the failure that looks like success.
    """
    killed = 0
    for sig in (signal.SIGTERM, signal.SIGKILL):
        pids = _descendants(root_pid)
        if not pids:
            break
        for pid in pids:
            try:
                os.kill(pid, sig)
                killed += 1
            except OSError:
                pass
        time.sleep(1.0 if sig is signal.SIGTERM else 0.2)
    return killed


def _retain_uncommitted(part: Path, stamp: str, share_id: str) -> Path:
    """Move a failed attempt into the retention dir, wherever it was staged.

    A cross-device move is fine HERE: nothing about a failed artifact needs to
    be atomic. It is atomicity of the SUCCESS path that matters, which is why
    staging happens next to the destination rather than here.
    """
    target = incomplete_dir() / f"{stamp}_UNCOMMITTED_{share_id}.md.part"
    try:
        incomplete_dir().mkdir(parents=True, exist_ok=True)
        shutil.move(str(part), str(target))
        return target
    except (OSError, shutil.Error):
        return part  # could not relocate it; it is still on disk where it was


class State:
    """Shared, lock-guarded. Read by the accept loop, written by the worker."""

    def __init__(self):
        self.lock = threading.Lock()
        self.started_at = time.time()
        self.browser_ready = False
        self.browser_error: str | None = None
        self.busy = False
        self.current_url: str | None = None
        self.exports_ok = 0
        self.exports_failed = 0
        self.last_export: dict | None = None
        self.last_failure: dict | None = None

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "pid": os.getpid(),
                "uptime_s": round(time.time() - self.started_at, 1),
                "browser": "ready" if self.browser_ready else ("error" if self.browser_error else "cold"),
                "browser_error": self.browser_error,
                "state": "busy" if self.busy else "idle",
                "current_url": self.current_url,
                "exports_ok": self.exports_ok,
                "exports_failed": self.exports_failed,
                "last_export": self.last_export,
                "last_failure": self.last_failure,
            }


class Worker(threading.Thread):
    """Owns Playwright. Consumes one job at a time from a queue."""

    def __init__(self, state: State):
        super().__init__(name="cgse-worker", daemon=True)
        self.state = state
        self.jobs: queue.Queue = queue.Queue()
        self._pw = None
        self._browser = None
        # NOT `_stop`: threading.Thread._stop is an internal method and an
        # attribute of that name shadows it, breaking is_alive().
        self._stopping = threading.Event()

    # ---------------- browser lifecycle (worker thread only)

    @staticmethod
    def _ensure_runtime_libs() -> None:
        """Point the browser at the interpreter env's lib dir.

        Playwright's Chromium needs libnspr4 / libnss3 / libasound, which are not
        present system-wide on every host and cannot be installed there without
        sudo. They are installed into the conda env instead, so the browser
        subprocess is told where to find them rather than the machine being
        modified. Contained, and it travels with the env.
        """
        libdir = Path(sys.prefix) / "lib"
        if not libdir.is_dir():
            return
        current = os.environ.get("LD_LIBRARY_PATH", "")
        parts = [q for q in current.split(os.pathsep) if q]
        if str(libdir) not in parts:
            os.environ["LD_LIBRARY_PATH"] = os.pathsep.join([str(libdir)] + parts)

    def _ensure_browser(self):
        if self._browser is not None:
            return self._browser
        self._ensure_runtime_libs()
        from playwright.sync_api import sync_playwright
        try:
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch(
                headless=True,
                timeout=BROWSER_LAUNCH_TIMEOUT_MS,
                args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
            )
        except Exception as exc:
            self._teardown_browser()
            with self.state.lock:
                self.state.browser_ready = False
                self.state.browser_error = f"{type(exc).__name__}: {exc}"
            raise CgseError("boot", "browser_launch_failed", str(exc)) from exc
        with self.state.lock:
            self.state.browser_ready = True
            self.state.browser_error = None
        return self._browser

    def _teardown_browser(self):
        for closer in (
            lambda: self._browser.close() if self._browser else None,
            lambda: self._pw.stop() if self._pw else None,
        ):
            try:
                closer()
            except Exception:
                pass
        self._browser = None
        self._pw = None
        with self.state.lock:
            self.state.browser_ready = False

    # ---------------- the export itself

    def _capture_payload(self, url: str) -> dict:
        browser = self._ensure_browser()
        context = browser.new_context(user_agent=USER_AGENT, viewport={"width": 1280, "height": 900})
        page = context.new_page()
        captured: list = []

        def on_response(resp):
            try:
                if extract.SHARE_API_HINT in resp.url and "json" in (resp.headers.get("content-type") or ""):
                    captured.append(resp.json())
            except Exception:
                pass

        page.on("response", on_response)

        try:
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=NAV_TIMEOUT_MS)
            except Exception as exc:
                raise CgseError("navigate", "page_boot_failed", f"share page would not load: {exc}") from exc

            title = (page.title() or "").strip()
            if "just a moment" in title.lower() or "attention required" in title.lower():
                raise CgseError("navigate", "challenged",
                                "the host served a bot challenge instead of the page",
                                {"page_title": title})

            # Induce loading. Scrolling is used ONLY to make the client fetch;
            # nothing is read off the rendered nodes.
            deadline = time.time() + LOAD_SETTLE_S
            conv = None
            while time.time() < deadline:
                for payload in list(captured):
                    conv = extract.find_conversation(payload)
                    if conv:
                        break
                if conv:
                    break
                try:
                    page.mouse.wheel(0, 20000)
                    page.wait_for_timeout(400)
                    page.keyboard.press("End")
                    page.wait_for_timeout(400)
                except Exception:
                    pass
                # Second route, and in practice the one that fires: the share
                # page is a React Router app that streams its loader data into
                # the document as turbo-stream. Decoded here rather than read
                # off the rendered nodes.
                try:
                    html = page.content()
                except Exception:
                    html = ""
                if html:
                    conv = extract.find_conversation(turbostream.conversation_from_html(html))
                    if conv:
                        break
                # Third route: a hydration payload in a script tag. Since late
                # 2026 this is the one that fires: the octane share page ships
                # __WEB_MOBILE_DATA__ JSON (see extract.octane_to_conversation).
                # Also kept for the shapes this page has used before.
                try:
                    scripts = page.eval_on_selector_all("script", "els => els.map(e => e.textContent)")
                except Exception:
                    scripts = []
                conv = extract.scan_scripts_for_payload(scripts or [])
                if conv:
                    break
                page.wait_for_timeout(500)

            if not conv:
                raise CgseError(
                    "extract", "no_payload",
                    "the conversation payload was never seen; the page shape may have changed",
                    {"page_title": title, "network_json_seen": len(captured)},
                )
            return conv
        finally:
            try:
                page.close()
            except Exception:
                pass
            try:
                context.close()
            except Exception:
                pass

    def _do_export(self, args: dict) -> dict:
        url_in = args.get("url")
        norm_url, share_id = extract.parse_share_url(url_in)

        dest_dir, explicit_file = _resolve_destination(args)

        conv = self._capture_payload(norm_url)

        try:
            parsed = extract.parse_payload(conv)
        except CgseError:
            raise
        except Exception as exc:
            raise CgseError("parse", "parse_failed", f"{type(exc).__name__}: {exc}") from exc

        try:
            rendered = render.render_document(
                parsed,
                source_url=norm_url,
                author_root=args.get("author_root") or args.get("root") or "",
                theme=args.get("theme"),
            )
        except Exception as exc:
            raise CgseError("render", "render_failed", f"{type(exc).__name__}: {exc}") from exc

        # Promotion must be a rename WITHIN one filesystem to be atomic, so the
        # uncommitted artifact is staged beside its destination. Staging it in
        # the daemon's state dir looked correct and failed the moment the
        # destination was a Windows mount and the state dir was ext4 —
        # os.replace cannot cross devices, and a copy would not be atomic.
        final = explicit_file if explicit_file else (dest_dir / rendered["filename"])
        try:
            final.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise CgseError("write", "dest_unavailable",
                            f"destination directory is not usable: {exc}",
                            {"destination": str(final)}) from exc

        part = final.parent / f".cgse-{rendered['stamp']}-{share_id}.md.part"
        try:
            part.write_text(rendered["markdown"], encoding="utf-8")
        except OSError as exc:
            raise CgseError("write", "write_failed",
                            f"could not write the uncommitted artifact: {exc}",
                            {"staged_at": str(part)}) from exc

        # Validate, then promote. Any failure from here retains the artifact.
        try:
            report = reconcile_mod.reconcile(parsed, rendered)
            if final.exists():
                raise CgseError("promote", "destination_exists",
                                "refusing to overwrite an existing file; nondestructive by rule",
                                {"destination": str(final)})
            os.replace(part, final)
        except CgseError as exc:
            retained = _retain_uncommitted(part, rendered["stamp"], share_id)
            exc.detail = dict(exc.detail or {})
            exc.detail["uncommitted_artifact"] = str(retained)
            raise
        except OSError as exc:
            retained = _retain_uncommitted(part, rendered["stamp"], share_id)
            raise CgseError("promote", "promote_failed",
                            f"validated export could not be promoted: {exc}",
                            {"uncommitted_artifact": str(retained),
                             "destination": str(final)}) from exc

        diag = rendered["diagnostics"]
        diag["promoted_to"] = str(final)
        diag["captured"] = rendered["stamp"]
        try:
            last_scrape_path().write_text(json.dumps(diag, indent=2), encoding="utf-8")
        except OSError:
            pass

        exposure = rendered["exposure"]
        return {
            "ok": True,
            "stage": "promote",
            "data": {
                "path": str(final),
                "filename": final.name,
                "title": parsed["meta"]["title"],
                "theme": rendered["theme"],
                "reconciliation": report,
                # Housekeeping the file no longer carries. Read once, here.
                "excluded": parsed["excluded"],
                "exposure": {
                    "pii_count": exposure["pii_count"],
                    "pii_tokens": exposure["pii_tokens"],
                    "machine_count": exposure["machine_count"],
                    "machine_tokens": exposure["machine_tokens"],
                    "account_count": exposure["account_count"],
                    "account_tokens": exposure["account_tokens"],
                },
                "scrape_log": str(last_scrape_path()),
            },
        }

    # ---------------- queue loop

    def run(self):
        while not self._stopping.is_set():
            try:
                job = self.jobs.get(timeout=0.5)
            except queue.Empty:
                continue
            op, args, result_q = job
            try:
                if op == "export":
                    result_q.put(self._do_export(args))
                elif op == "warm":
                    self._ensure_browser()
                    result_q.put({"ok": True, "stage": "boot", "data": {"browser": "ready"}})
                elif op == "flush":
                    self._teardown_browser()
                    self._ensure_browser()
                    result_q.put({"ok": True, "stage": "boot", "data": {"browser": "ready", "flushed": True}})
                elif op == "shutdown":
                    # Must run HERE. Playwright's sync objects belong to the
                    # thread that made them; closing from the accept thread
                    # leaves the browser orphaned and the close call hung.
                    self._teardown_browser()
                    self._stopping.set()
                    result_q.put({"ok": True, "stage": "daemon", "data": {"browser": "closed"}})
                else:
                    result_q.put(CgseError("request", "unknown_op", f"worker got unknown op {op!r}").to_response())
            except CgseError as exc:
                _log(f"job {op} failed at {exc.stage}: {exc.code}: {exc.message}")
                result_q.put(exc.to_response())
            except Exception as exc:
                _log(f"job {op} crashed: {traceback.format_exc()}")
                result_q.put(CgseError("daemon", "crash", f"{type(exc).__name__}: {exc}").to_response())

    def shutdown(self, timeout: float = 20.0) -> dict:
        """Ask the worker to close the browser on its own thread, then stop it."""
        result_q: queue.Queue = queue.Queue()
        outcome = {"graceful": False}
        if self.is_alive():
            self.jobs.put(("shutdown", {}, result_q))
            try:
                result_q.get(timeout=timeout)
                outcome["graceful"] = True
            except queue.Empty:
                _log("worker did not acknowledge shutdown in time")
        self._stopping.set()
        if self.is_alive():
            self.join(timeout=5.0)
        return outcome


def _resolve_destination(args: dict) -> tuple[Path, Path | None]:
    """Caller's root, with an optional per-call override. Nothing is baked in."""
    out = args.get("out_path")
    root = args.get("root")

    if out:
        p = Path(out).expanduser()
        if not p.is_absolute():
            if not root:
                raise CgseError("request", "no_root",
                                "out_path is relative and no root was supplied; the caller must "
                                "provide its current write context")
            p = Path(root).expanduser() / p
        if p.suffix == ".md":
            return p.parent, p
        return p, None

    if not root:
        raise CgseError("request", "no_root",
                        "no destination: supply root (the caller's current write path) or out_path")
    return Path(root).expanduser(), None


class Daemon:
    def __init__(self):
        self.state = State()
        self.worker = Worker(self.state)
        self.sock: socket.socket | None = None
        self._shutdown = threading.Event()
        self._busy_lock = threading.Lock()

    # ---------------- ops answered without touching the browser

    def _op_status(self, args) -> dict:
        return {"ok": True, "stage": "daemon", "data": self.state.snapshot()}

    def _op_stop(self, args) -> dict:
        self._shutdown.set()
        return {"ok": True, "stage": "daemon", "data": {"stopping": True}}

    def _op_last_failure(self, args) -> dict:
        p = last_failure_path()
        if not p.exists():
            return {"ok": True, "stage": "daemon", "data": {"last_failure": None}}
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            return CgseError("daemon", "unreadable", f"failure record unreadable: {exc}").to_response()
        art = rec.get("uncommitted_artifact")
        if art and Path(art).exists() and args.get("include_content"):
            try:
                text = Path(art).read_text(encoding="utf-8")
                limit = int(args.get("max_chars") or 20000)
                rec["artifact_content"] = text[:limit]
                rec["artifact_truncated"] = len(text) > limit
                rec["artifact_chars"] = len(text)
            except OSError as exc:
                rec["artifact_read_error"] = str(exc)
        rec["artifact_present"] = bool(art and Path(art).exists())
        return {"ok": True, "stage": "daemon", "data": {"last_failure": rec}}

    # ---------------- ops that go to the worker, one at a time

    def _submit(self, op: str, args: dict, timeout: float) -> dict:
        if not self._busy_lock.acquire(blocking=False):
            return {
                "ok": False, "stage": "daemon", "code": "busy",
                "error": "daemon is occupied with another request",
                "detail": self.state.snapshot(),
            }
        try:
            with self.state.lock:
                self.state.busy = True
                self.state.current_url = args.get("url")
            result_q: queue.Queue = queue.Queue()
            self.worker.jobs.put((op, args, result_q))
            try:
                reply = result_q.get(timeout=timeout)
            except queue.Empty:
                reply = CgseError("daemon", "job_timeout",
                                  f"worker did not finish within {timeout:.0f}s; "
                                  "call flush to hard-reset the browser").to_response()
            self._record(op, args, reply)
            return reply
        finally:
            with self.state.lock:
                self.state.busy = False
                self.state.current_url = None
            self._busy_lock.release()

    def _record(self, op: str, args: dict, reply: dict) -> None:
        if op != "export":
            return
        stamp = time.strftime("%Y.%m.%d-%H.%M.%S")
        with self.state.lock:
            if reply.get("ok"):
                self.state.exports_ok += 1
                self.state.last_export = {
                    "at": stamp, "url": args.get("url"),
                    "path": (reply.get("data") or {}).get("path"),
                }
            else:
                self.state.exports_failed += 1
                self.state.last_failure = {
                    "at": stamp, "url": args.get("url"),
                    "stage": reply.get("stage"), "code": reply.get("code"),
                    "error": reply.get("error"),
                }
        if not reply.get("ok"):
            detail = reply.get("detail") or {}
            rec = {
                "at": stamp,
                "url": args.get("url"),
                "stage": reply.get("stage"),
                "code": reply.get("code"),
                "error": reply.get("error"),
                "detail": detail,
                "uncommitted_artifact": detail.get("uncommitted_artifact") if isinstance(detail, dict) else None,
            }
            try:
                last_failure_path().write_text(json.dumps(rec, indent=2), encoding="utf-8")
            except OSError:
                pass

    # ---------------- serving

    def handle(self, conn: socket.socket) -> None:
        try:
            req = recv_line(conn, timeout=30.0)
            if req is None:
                return
            op = req.get("op")
            args = req.get("args") or {}
            if op == "status":
                reply = self._op_status(args)
            elif op == "stop":
                reply = self._op_stop(args)
            elif op == "last_failure":
                reply = self._op_last_failure(args)
            elif op == "export":
                reply = self._submit("export", args, JOB_TIMEOUT_S)
            elif op == "flush":
                reply = self._submit("flush", args, BROWSER_LAUNCH_TIMEOUT_MS / 1000 + 30)
            elif op == "warm":
                reply = self._submit("warm", args, BROWSER_LAUNCH_TIMEOUT_MS / 1000 + 30)
            elif op == "ping":
                reply = {"ok": True, "stage": "daemon", "data": {"pong": True}}
            else:
                reply = CgseError("request", "unknown_op", f"unknown op {op!r}").to_response()
            send_line(conn, reply)
        except CgseError as exc:
            try:
                send_line(conn, exc.to_response())
            except OSError:
                pass
        except Exception:
            _log(f"connection handler crashed: {traceback.format_exc()}")
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def serve(self) -> int:
        ensure_state_dir()
        p = sock_path()

        # Exactly one daemon. A live socket wins; only a dead one is cleared.
        if p.exists():
            probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                probe.settimeout(2.0)
                probe.connect(str(p))
                probe.close()
                _log("another daemon is already listening; exiting")
                return 3
            except OSError:
                try:
                    p.unlink()
                except OSError:
                    pass
            finally:
                try:
                    probe.close()
                except OSError:
                    pass

        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.bind(str(p))
        os.chmod(p, 0o600)
        self.sock.listen(8)
        self.sock.settimeout(0.5)
        pid_path().write_text(str(os.getpid()), encoding="utf-8")

        self.worker.start()
        _log(f"daemon up pid={os.getpid()} socket={p}")

        def _sig(_signum, _frame):
            self._shutdown.set()

        signal.signal(signal.SIGTERM, _sig)
        signal.signal(signal.SIGINT, _sig)

        try:
            while not self._shutdown.is_set():
                try:
                    conn, _ = self.sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                threading.Thread(target=self.handle, args=(conn,), daemon=True).start()
        finally:
            _log("daemon shutting down")
            outcome = self.worker.shutdown()
            reaped = _sweep_children(os.getpid())
            _log(f"shutdown graceful={outcome['graceful']} swept={reaped}")
            try:
                self.sock.close()
            except OSError:
                pass
            for f in (p, pid_path()):
                try:
                    f.unlink()
                except OSError:
                    pass
        return 0


def main() -> int:
    return Daemon().serve()


if __name__ == "__main__":
    raise SystemExit(main())
