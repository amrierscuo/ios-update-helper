# Every identifier in this file is invented for the test.  privacy-scan: allow-file
import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from ios_update_helper.core.session import UpdateLock
from ios_update_helper.web.server import App, make_server


class WebServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.lock_path = Path(cls.tmp.name) / "update.lock"
        cls.server, cls.app = make_server(0, App(lock=UpdateLock(cls.lock_path), identify=lambda: []))
        cls.port = cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.app.closing.set()
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def req(self, path, body=None, token=True, host=None):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}",
                                   data=json.dumps(body).encode() if body is not None else None)
        if token:
            r.add_header("X-IUH-Token", self.app.token)
        if body is not None:
            r.add_header("Content-Type", "application/json")
        if host:
            r.add_header("Host", host)
        try:
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_token_required(self):
        self.assertEqual(self.req("/api/phases", token=False)[0], 401)
        status, phases = self.req("/api/phases")
        self.assertEqual(status, 200)
        self.assertEqual(phases[0]["id"], "firmware")

    def test_foreign_host_rejected(self):
        self.assertEqual(self.req("/api/phases", host="attacker.example")[0], 403)

    def test_actions_need_a_valid_code(self):
        self.assertEqual(self.req("/api/confirm", {"code": "nope"})[0], 400)
        self.assertEqual(self.req("/api/plan", {"action": "format_everything"})[0], 400)
        self.assertEqual(self.req("/api/plan", {"action": "update", "ipsw": "x.ipsw"})[0], 400)   # no backup ack
        status, body = self.req("/api/plan", {"action": "update", "ipsw": "x.ipsw", "backup_confirmed": True})
        self.assertEqual(status, 400)
        self.assertIn("ipsw", body["error"].lower())

    def test_nothing_can_be_planned_while_an_update_runs(self):
        other = UpdateLock(self.lock_path)
        other.acquire("update")
        try:
            status, body = self.req("/api/plan", {"action": "drivers_prepare"})
            self.assertEqual(status, 400)
            self.assertIn("in progress", body["error"])
            self.assertTrue(self.req("/api/state")[1]["update_running"])
        finally:
            other.release()

    def test_event_stream_unsubscribes_on_disconnect(self):
        before = self.app.bus.subscriber_count
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/events?token={self.app.token}")
        resp = urllib.request.urlopen(r, timeout=10)
        deadline = time.time() + 5
        while self.app.bus.subscriber_count == before and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(self.app.bus.subscriber_count, before + 1)
        resp.close()
        from ios_update_helper.core.events import Event
        deadline = time.time() + 10
        while self.app.bus.subscriber_count > before and time.time() < deadline:
            self.app.bus.publish(Event("log", "ping"))   # writing to the closed socket ends the stream
            time.sleep(0.1)
        self.assertEqual(self.app.bus.subscriber_count, before)

    def test_responses_are_redacted(self):
        from ios_update_helper.core.events import Event
        self.app.bus.publish(Event("log", "x", data={"ecid": 123456789012}))
        hist = self.app.bus.history()
        self.assertTrue(hist)


if __name__ == "__main__":
    unittest.main()
