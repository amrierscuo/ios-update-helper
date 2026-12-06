"""Local dashboard: a small HTTP server bound to 127.0.0.1 only.

Security model:

* The server listens on the loopback interface only and rejects requests whose ``Host`` header is not
  ``127.0.0.1:<port>`` or ``localhost:<port>`` (protects against DNS rebinding).
* Every ``/api`` request must carry the random session token generated at start-up (header
  ``X-IUH-Token``; the event stream, which cannot set headers, passes it as ``?token=``).
* Read-only data is served freely to the page. Anything that changes the device or Windows is a
  two-step exchange: ``/api/plan`` describes the action and returns a single-use, expiring code (one
  pending code per kind of action), and the page sends that code to ``/api/confirm`` after the user
  confirmed. The update is re-validated (device, firmware, lock) when the code is used.
* While an update runs, no second update and no driver change can be planned or confirmed.
* Everything sent to the page is redacted as structured data before serialization.
"""
from __future__ import annotations

import json
import os
import queue
import secrets
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import parse_qs, urlparse

from ios_update_helper.core.events import PHASE_LABELS, Event, EventBus, Level, Phase
from ios_update_helper.core.paths import static_dir
from ios_update_helper.core.session import LockBusyError, UpdateLock
from ios_update_helper.reporting.sanitize import sanitize_obj
from ios_update_helper.safety.guards import ActionKind, ConfirmationGate, PlannedAction, SafetyError

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".json": "application/json"}
MAX_STREAMS = 4
QUEUE_SIZE = 500


class App:
    def __init__(self, lock: UpdateLock | None = None, identify: Callable | None = None) -> None:
        self.token = secrets.token_urlsafe(24)  # privacy-scan: allow (code, not a token)
        self.bus = EventBus()
        self.gate = ConfirmationGate()
        self.lock = lock or UpdateLock()
        self.identify = identify
        self.pending: dict[str, tuple[PlannedAction, Callable[[], dict]]] = {}
        self.runner = None
        self.monitor_stop = threading.Event()
        self.streams = 0
        self.closing = threading.Event()
        self._mutex = threading.Lock()

    # ---- state
    def busy(self) -> bool:
        return bool(self.runner and self.runner.running) or self.lock.is_busy()

    # ---- read-only
    def overview(self, network: bool) -> dict:
        from ios_update_helper.core.collect import collect

        d = collect(network=network, logs=[]).to_dict()
        d["update_running"] = self.busy()
        return d

    def diagnose(self) -> dict:
        from ios_update_helper.diagnostics.apple_devices import analyze_file, find_logs
        from ios_update_helper.reporting.report import attempt_to_dict

        attempts = [a for log in find_logs() for a in analyze_file(log) if a.findings or a.finished_status is not None]
        return {"attempts": [attempt_to_dict(a) for a in attempts[-5:]]}

    def report(self) -> dict:
        from ios_update_helper.core.collect import collect
        from ios_update_helper.reporting.report import to_markdown

        return {"markdown": to_markdown(collect(network=True))}

    def phases(self) -> list[dict]:
        return [{"id": p.value, "label": PHASE_LABELS[p]} for p in Phase]

    def monitor(self, log: str) -> dict:
        """Follow an existing pymobiledevice3 log (read-only)."""
        from ios_update_helper.core.tail import LogTail
        from ios_update_helper.restore.progress import RestoreLogParser

        path = Path(log)
        if path.suffix.lower() != ".log" or not path.is_file():
            raise ValueError("Enter the path of an existing .log file.")
        self.monitor_stop.set()
        stop = self.monitor_stop = threading.Event()

        def run():
            parser, tail = RestoreLogParser(), LogTail(path)
            while not stop.is_set() and not self.closing.is_set():
                self.bus.publish_many(parser.feed_many(tail.read_new_lines()))
                if parser.state.final_status is not None:
                    break
                stop.wait(1.0)

        threading.Thread(target=run, daemon=True, name="monitor").start()
        return {"ok": True}

    # ---- actions that need confirmation
    def plan(self, body: dict) -> dict:
        from ios_update_helper.windows import drivers

        if self.closing.is_set():
            raise ValueError("The dashboard is shutting down.")
        if self.busy():
            raise SafetyError("An update is in progress. Wait until it ends.")
        kind = body.get("action")
        if kind == "update":
            from ios_update_helper.restore.runner import UpdateRunner, make_plan

            kwargs = {"identify": self.identify} if self.identify else {}
            up = make_plan(Path(str(body.get("ipsw", ""))), bool(body.get("backup_confirmed")), **kwargs)
            action = up.action()

            def run():
                if self.busy():
                    raise SafetyError("An update is already in progress.")
                runner = UpdateRunner(up, self.bus, lock=self.lock, **kwargs)
                session = runner.start()         # re-validates device, firmware and lock
                self.runner = runner
                return {"started": True, "session": session.id}
        elif kind == "drivers_prepare":
            action = PlannedAction(ActionKind.COMPUTER_CHANGE, "Start the Recovery Mode driver watcher",
                                   "Windows asks for administrator rights. The watcher binds your existing Zadig "
                                   "WinUSB package to Recovery Mode device instances (USB 05AC:1281) only, one "
                                   "instance at a time, for 90 minutes, and journals each change so it can be "
                                   "undone with 'Undo driver changes'.", reversible=True)

            def run():
                ok, msg = drivers.start_recovery_watcher(90, lock=self.lock)
                self.bus.publish(Event("driver", msg, phase=Phase.DRIVER, level=Level.INFO if ok else Level.ERROR))
                return {"ok": ok, "message": msg}
        elif kind == "drivers_rollback":
            todo = drivers.pending_bindings(drivers.read_journal())
            if not todo:
                raise ValueError("There are no journaled driver changes to undo.")
            action = PlannedAction(ActionKind.COMPUTER_CHANGE, f"Undo {len(todo)} Recovery Mode driver binding(s)",
                                   "Each device instance bound by the watcher goes back to its previous driver "
                                   "(or is removed so Windows re-detects it). Driver packages are kept. "
                                   "Requires administrator rights.", reversible=False)

            def run():
                n, rc = drivers.rollback(lock=self.lock)
                return {"ok": rc == 0, "undone": n, "exit_code": rc}
        else:
            raise ValueError("Unknown action.")
        code = self.gate.request(action)
        with self._mutex:
            for c, (a, _) in list(self.pending.items()):
                if a.kind is action.kind:
                    del self.pending[c]          # the gate replaced it as well
            self.pending[code] = (action, run)
        return {"code": code, "title": action.title, "details": action.details, "reversible": action.reversible}

    def confirm(self, body: dict) -> dict:
        code = str(body.get("code", ""))
        with self._mutex:
            action, run = self.pending.pop(code, (None, None))
        if action is None:
            raise SafetyError("Unknown, expired or already used confirmation code.")
        self.gate.confirm(code, action)
        try:
            return run()
        except LockBusyError as exc:
            raise SafetyError(str(exc)) from exc

    def stop_watcher(self) -> dict:
        from ios_update_helper.windows import drivers

        drivers.stop_recovery_watcher()  # only creates a stop file: no confirmation needed
        return {"ok": True}


class Handler(BaseHTTPRequestHandler):
    app: App
    port: int

    def log_message(self, fmt, *args):  # keep the console quiet; URLs may carry the token
        pass

    def _send(self, status: int, body: bytes, ctype: str = "application/json") -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; "
                         "frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, status: int = 200) -> None:
        self._send(status, json.dumps(sanitize_obj(obj), ensure_ascii=False, default=str).encode())

    def _host_ok(self) -> bool:
        return self.headers.get("Host", "") in (f"127.0.0.1:{self.port}", f"localhost:{self.port}")

    def _token_ok(self, query: dict) -> bool:
        given = self.headers.get("X-IUH-Token") or (query.get("token") or [""])[0]
        return secrets.compare_digest(given.encode(), self.app.token.encode())

    def do_GET(self):
        if not self._host_ok():
            return self._send(HTTPStatus.FORBIDDEN, b"{}")
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if not url.path.startswith("/api/"):
            return self._static(url.path)
        if not self._token_ok(q):
            return self._json({"error": "missing or wrong session token"}, 401)
        try:
            routes = {"/api/overview": lambda: self.app.overview(network=q.get("network", ["0"])[0] == "1"),
                      "/api/diagnose": self.app.diagnose, "/api/report": self.app.report,
                      "/api/phases": self.app.phases,
                      "/api/state": lambda: {"update_running": self.app.busy()}}
            if url.path == "/api/events":
                return self._events()
            if url.path in routes:
                return self._json(routes[url.path]())
        except Exception as exc:
            return self._json({"error": str(exc)}, 500)
        return self._json({"error": "not found"}, 404)

    def do_POST(self):
        if not self._host_ok():
            return self._send(HTTPStatus.FORBIDDEN, b"{}")
        url = urlparse(self.path)
        if not self._token_ok({}) or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self._json({"error": "forbidden"}, 401)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > 64 * 1024:
                return self._json({"error": "request too large"}, 413)
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError("Expected a JSON object.")
            routes = {"/api/plan": lambda: self.app.plan(body), "/api/confirm": lambda: self.app.confirm(body),
                      "/api/monitor": lambda: self.app.monitor(str(body.get("log", ""))),
                      "/api/drivers/stop": self.app.stop_watcher}
            if url.path not in routes:
                return self._json({"error": "not found"}, 404)
            return self._json(routes[url.path]())
        except (ValueError, SafetyError) as exc:
            return self._json({"error": str(exc)}, 400)
        except Exception as exc:
            return self._json({"error": str(exc)}, 500)

    def _static(self, path: str) -> None:
        root = Path(os.path.abspath(static_dir()))
        name = "index.html" if path in ("/", "") else path.lstrip("/")
        target = Path(os.path.abspath(root / name))
        if root not in target.parents or not target.is_file():
            return self._send(404, b"not found", "text/plain")
        self._send(200, target.read_bytes(), TYPES.get(target.suffix, "application/octet-stream"))

    def _events(self) -> None:
        app = self.app
        with app._mutex:
            if app.streams >= MAX_STREAMS:
                return self._json({"error": "too many open dashboards"}, 429)
            app.streams += 1
        q: queue.Queue[Event] = queue.Queue(maxsize=QUEUE_SIZE)
        dropped = [0]

        def put(e: Event) -> None:
            try:
                q.put_nowait(e)
            except queue.Full:
                dropped[0] += 1     # a slow browser loses old events instead of growing memory

        unsubscribe = app.bus.subscribe(put)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            for e in app.bus.history()[-QUEUE_SIZE:]:
                self._write_event(e)
            while not app.closing.is_set():
                try:
                    e = q.get(timeout=15)
                    if dropped[0]:
                        self.wfile.write(f": {dropped[0]} events dropped\n\n".encode())
                        dropped[0] = 0
                    self._write_event(e)
                except queue.Empty:
                    self.wfile.write(b": keep-alive\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            unsubscribe()
            with app._mutex:
                app.streams -= 1

    def _write_event(self, e: Event) -> None:
        payload = json.dumps(sanitize_obj(e.to_dict()), ensure_ascii=False, default=str)
        self.wfile.write(f"data: {payload}\n\n".encode())


def make_server(port: int = 0, app: App | None = None) -> tuple[ThreadingHTTPServer, App]:
    app = app or App()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    Handler.app, Handler.port = app, server.server_address[1]
    return server, app


def serve(port: int = 0, open_browser: bool = True) -> int:
    if not (static_dir() / "index.html").exists():
        print("The dashboard files are missing. Build them with: node scripts/build/build-frontend.mjs")
        return 1
    server, app = make_server(port)
    url = f"http://127.0.0.1:{server.server_address[1]}/#token={app.token}"
    print(f"Dashboard: {url}\nPress Ctrl+C to stop. The dashboard is only reachable from this computer.", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.closing.set()
        server.server_close()
        if app.runner and app.runner.running:
            print("An update is still running. This window stays open until it ends; do not disconnect the device.",
                  flush=True)
            while app.runner.running:
                time.sleep(2)
            print(f"Update ended with exit code {app.runner.exit_code}.", flush=True)
    return 0
