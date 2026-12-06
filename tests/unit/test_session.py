import tempfile
import unittest
from pathlib import Path

from ios_update_helper.core.session import LockBusyError, UpdateLock, new_session


class SessionTest(unittest.TestCase):
    def test_sessions_are_unique_and_logs_fresh(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = new_session(Path(d)), new_session(Path(d))
            self.assertNotEqual(a.id, b.id)
            self.assertNotEqual(a.log_file, b.log_file)
            self.assertTrue(a.log_file.read_text(encoding="utf-8").startswith(a.marker))

    def test_lock_is_exclusive_across_handles(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "update.lock"
            first, second = UpdateLock(path), UpdateLock(path)
            first.acquire("update", "s1")
            try:
                self.assertTrue(second.is_busy())
                with self.assertRaises(LockBusyError):
                    second.acquire("update")
                self.assertIn("update", second.describe())
            finally:
                first.release()
            self.assertFalse(second.is_busy())
            second.acquire("backup")
            second.release()


if __name__ == "__main__":
    unittest.main()
