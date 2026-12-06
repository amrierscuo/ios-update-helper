import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from ios_update_helper.core import paths
from ios_update_helper.devices.info import DeviceInfo
from ios_update_helper.devices.postcheck import evaluate
from ios_update_helper.restore.reconnect import StaleHandleError, _close_with_timeout


class ReconnectTest(unittest.TestCase):
    def test_close_failure_is_propagated(self):
        class Bad:
            def _close(self):
                raise OSError("busy")
        with self.assertRaises(StaleHandleError):
            _close_with_timeout(Bad(), 1)

    def test_close_timeout_is_propagated(self):
        release = threading.Event()

        class Slow:
            def _close(self):
                release.wait(5)
        try:
            with self.assertRaises(StaleHandleError):
                _close_with_timeout(Slow(), 0.2)
        finally:
            release.set()

    def test_clean_close(self):
        class Ok:
            closed = False

            def _close(self):
                Ok.closed = True
        _close_with_timeout(Ok(), 1)
        self.assertTrue(Ok.closed)


class PostCheckTest(unittest.TestCase):
    def test_evaluate(self):
        info = DeviceInfo("iPhone14,7", "27.2.1", "24C101", "iPhone", 1, 1)
        self.assertTrue(evaluate(info, "27.2.1", "24C101").ok)
        self.assertFalse(evaluate(info, "27.3", None).ok)
        self.assertFalse(evaluate(None, "27.2.1", None).ok)


class PathsTest(unittest.TestCase):
    def test_bundled_resources_exist(self):
        self.assertTrue((paths.powershell_dir() / "Watch-RecoveryDevice.ps1").is_file())
        self.assertTrue((paths.powershell_dir() / "IosUpdateHelper.Drivers.psd1").is_file())
        self.assertTrue(paths.data_dir().is_dir())

    def test_portable_build_keeps_data_next_to_exe(self):
        with tempfile.TemporaryDirectory() as d:
            exe = Path(d) / "iuh.exe"
            exe.write_bytes(b"")
            env = {k: v for k, v in os.environ.items() if k != "IUH_DATA_DIR"}
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "frozen", True, create=True),                     mock.patch.object(sys, "executable", str(exe)):
                self.assertIsNone(paths.portable_root())          # no marker: installed layout
                (Path(d) / paths.PORTABLE_MARKER).write_text("", encoding="utf-8")
                self.assertEqual(paths.portable_root(), Path(d))
                self.assertEqual(paths.data_dir(), Path(d) / "data")


class LibusbTest(unittest.TestCase):
    def test_found_in_data_folder_and_exposed_on_path(self):
        folder = paths.data_dir() / "libusb"
        folder.mkdir(exist_ok=True)
        dll = folder / paths.LIBUSB_DLL
        dll.write_bytes(b"")
        try:
            with mock.patch.dict(os.environ, {"PATH": "C:/nowhere", "IUH_LIBUSB": ""}):
                self.assertEqual(paths.expose_libusb(), dll)
                self.assertTrue(os.environ["PATH"].startswith(str(folder)))
        finally:
            dll.unlink()


class NetworkChecksTest(unittest.TestCase):
    def test_tss_host_is_checked_over_plain_http_like_pymobiledevice3(self):
        from ios_update_helper.network import checks

        self.assertEqual(checks.HOSTS["gs.apple.com"][1:], (80, False))
        self.assertTrue(all(tls for h, (_, _, tls) in checks.HOSTS.items() if h != "gs.apple.com"))
        sock = mock.MagicMock()
        with mock.patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", ("192.0.2.1", 80))]),                 mock.patch("socket.create_connection", return_value=sock) as conn,                 mock.patch("ssl.create_default_context") as ctx:
            r = checks.check_host("gs.apple.com", "", 5, 80, False)
        conn.assert_called_once_with(("gs.apple.com", 80), timeout=5)
        ctx.assert_not_called()
        self.assertTrue(r.ok)
        self.assertEqual(r.port, 80)


class StatusCommandTest(unittest.TestCase):
    def test_exit_codes(self):
        from ios_update_helper import cli
        from ios_update_helper.core.session import UpdateLock

        with mock.patch("ios_update_helper.windows.drivers.read_journal", return_value=[]):
            self.assertEqual(cli.main(["status", "--quiet"]), cli.STATUS_IDLE)
            with UpdateLock() as lock:
                lock.acquire("test")
                self.assertEqual(cli.main(["status", "--quiet"]), cli.STATUS_BUSY)
        with mock.patch("ios_update_helper.windows.drivers.pending_bindings", return_value=["x"]):
            self.assertEqual(cli.main(["status", "--quiet"]), cli.STATUS_DRIVER_CHANGES)


if __name__ == "__main__":
    unittest.main()
