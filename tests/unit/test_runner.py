import sys
import tempfile
import unittest
from pathlib import Path

from ios_update_helper.core.events import EventBus
from ios_update_helper.core.session import LockBusyError, UpdateLock, new_session
from ios_update_helper.devices.identify import DeviceTarget
from ios_update_helper.restore.runner import UpdateRunner, make_plan, revalidate_plan
from ios_update_helper.safety.guards import SafetyError
from ios_update_helper.windows import drivers

from ._paths import make_ipsw

DEV = DeviceTarget("recovery", "iPhone14,7", 0x1122334455)
OTHER = DeviceTarget("recovery", "iPhone14,7", 0x9999)


def child(*lines: str, code: int = 0):
    script = "import sys\n" + "".join(f"print({line!r})\n" for line in lines) + f"sys.exit({code})\n"
    return lambda plan: [sys.executable, "-c", script]


STATUS0 = "2026-01-15 17:03:23 HOST pymobiledevice3.restore.restore[1] INFO status message: {'Status': 0}"


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.ipsw = make_ipsw(self.dir / "fw.ipsw")
        self.lock = UpdateLock(self.dir / "update.lock")
        self.sessions = self.dir / "sessions"

    def tearDown(self):
        self.lock.release()
        self.tmp.cleanup()

    def plan(self, devices=(DEV,)):
        return make_plan(self.ipsw, True, identify=lambda: list(devices))

    def runner(self, plan, command, devices=(DEV,)):
        return UpdateRunner(plan, EventBus(), lock=self.lock, identify=lambda: list(devices),
                            session_factory=lambda: new_session(self.sessions), command=command)

    # ---- planning and re-validation
    def test_plan_is_bound_to_one_device(self):
        plan = self.plan()
        args = plan.restore_args()
        self.assertIn("--ecid", args)
        self.assertIn("--no-erase", args)
        with self.assertRaises(SafetyError):
            self.plan(devices=())
        with self.assertRaises(SafetyError):
            self.plan(devices=(DEV, OTHER))
        with self.assertRaises(SafetyError):
            make_plan(self.ipsw, False, identify=lambda: [DEV])

    def test_wrong_model_is_refused(self):
        with self.assertRaises(SafetyError):
            self.plan(devices=(DeviceTarget("normal", "iPhone12,8", 1),))

    def test_revalidation_detects_changes(self):
        plan = self.plan()
        with self.assertRaises(SafetyError):
            revalidate_plan(plan, identify=lambda: [OTHER])
        with self.assertRaises(SafetyError):
            revalidate_plan(plan, identify=lambda: [DEV, OTHER])
        make_ipsw(self.ipsw, version="27.3")            # firmware replaced after planning
        with self.assertRaises(SafetyError):
            revalidate_plan(plan, identify=lambda: [DEV])

    # ---- execution
    def test_success_needs_status0_from_this_session(self):
        r = self.runner(self.plan(), child(STATUS0))
        r.start()
        self.assertEqual(r.wait(30), 0)
        self.assertTrue(r.succeeded)
        self.assertFalse(self.lock.held)

    def test_exit_zero_without_status_is_not_success(self):
        old = self.sessions / "old"
        old.mkdir(parents=True)
        (old / "update.log").write_text(STATUS0 + "\n", encoding="utf-8")   # an earlier run's success
        r = self.runner(self.plan(), child("no status here"))
        r.start()
        self.assertEqual(r.wait(30), 0)
        self.assertFalse(r.succeeded)

    def test_nonzero_exit_is_failure(self):
        r = self.runner(self.plan(), child(STATUS0, code=3))
        r.start()
        self.assertEqual(r.wait(30), 3)
        self.assertFalse(r.succeeded)

    def test_concurrent_updates_and_driver_changes_are_blocked(self):
        slow = lambda plan: [sys.executable, "-c", "import time; time.sleep(3)"]
        first = self.runner(self.plan(), slow)
        first.start()
        try:
            second = UpdateRunner(self.plan(), EventBus(), lock=UpdateLock(self.dir / "update.lock"),
                                  identify=lambda: [DEV], session_factory=lambda: new_session(self.sessions),
                                  command=slow)
            with self.assertRaises(LockBusyError):
                second.start()
            with self.assertRaises(SafetyError):
                drivers.start_recovery_watcher(lock=UpdateLock(self.dir / "update.lock"))
            with self.assertRaises(SafetyError):
                drivers.rollback(lock=UpdateLock(self.dir / "update.lock"))
        finally:
            first.wait(30)

    def test_failed_revalidation_releases_the_lock(self):
        r = self.runner(self.plan(), child(STATUS0), devices=(OTHER,))
        with self.assertRaises(SafetyError):
            r.start()
        self.assertFalse(UpdateLock(self.dir / "update.lock").is_busy())


if __name__ == "__main__":
    unittest.main()
