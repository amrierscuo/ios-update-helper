import unittest

from ios_update_helper.core.events import Phase
from ios_update_helper.restore.instrument import DELIVERED_LINE, FAILED_LINE, STATUS_LINE
from ios_update_helper.restore.progress import RestoreLogParser

from ._paths import FIXTURES

T = "2026-01-15 16:54:41 HOST AsyncDataRequestMsg-URLAsset-pymobiledevice3.restore.restore[1] "


class ProgressTest(unittest.TestCase):
    def setUp(self):
        self.parser = RestoreLogParser()
        lines = (FIXTURES / "pmd3_restore_update.log").read_text(encoding="utf-8").splitlines()
        self.events = self.parser.feed_many(lines)

    def test_phase_order(self):
        phases = [e.phase for e in self.events if e.kind == "phase"]
        self.assertEqual(phases, [Phase.TSS, Phase.RECOVERY, Phase.RAMDISK, Phase.RESTORE_MODE, Phase.SYSTEM_IMAGE,
                                  Phase.PERIPHERAL_FW, Phase.BASEBAND, Phase.CRYPTEX])

    def test_debug_lines_do_not_move_phase(self):
        first_two = [e.phase for e in self.events if e.kind == "phase"][:2]
        self.assertNotIn(Phase.BASEBAND, first_two)

    def test_wkms_inferred_only_from_success_in_uninstrumented_logs(self):
        states = [e.data.get("wkms") for e in self.events if e.kind == "milestone"]
        self.assertEqual(states, ["requested", "delivered"])
        self.assertEqual(self.parser.state.wkms, "delivered")

    def test_only_real_percentages(self):
        self.assertEqual([e.percent for e in self.events if e.kind == "progress"], [25.0, 50.0, 100.0])

    def test_final_status(self):
        self.assertTrue(self.parser.state.finished_ok)
        self.assertEqual(self.events[-1].kind, "finished")
        self.assertEqual(self.parser.state.errors, [])

    def test_first_boot_is_not_claimed(self):
        self.assertNotIn(Phase.FIRST_BOOT, self.parser.state.phases_seen)
        self.assertNotIn(Phase.VERIFY, self.parser.state.phases_seen)

    def test_errors_are_reported(self):
        p = RestoreLogParser()
        ev = p.feed("2026-01-15 17:00:00 HOST x[1] ERROR USBError: [Errno 5] Input/Output Error")
        self.assertEqual(ev[-1].kind, "error")
        p.feed("2026-01-15 17:00:01 HOST x[1] INFO status message: {'Status': 14}")
        self.assertFalse(p.state.finished_ok)


class WkmsStateTest(unittest.TestCase):
    def feed(self, *lines):
        p = RestoreLogParser()
        for line in lines:
            p.feed(line)
        return p.state

    def test_full_success_path(self):
        s = self.feed(T + "INFO send_url_asset: {...}", T + "INFO Connected to URLAsset data port (1)",
                      T + f"INFO {STATUS_LINE} 200", T + f"INFO {DELIVERED_LINE}")
        self.assertEqual(s.wkms, "delivered")

    def test_connecting_proves_nothing(self):
        s = self.feed(T + "INFO send_url_asset: {...}", T + "INFO Connected to URLAsset data port (1)")
        self.assertEqual(s.wkms, "requested")

    def test_http_500_is_failure_and_never_delivered(self):
        s = self.feed(T + "INFO send_url_asset: {...}", T + "INFO Connected to URLAsset data port (1)",
                      T + "ERROR Got status code 500 from URLAsset <url>", T + f"INFO {STATUS_LINE} 500",
                      T + f"ERROR {FAILED_LINE}: HTTP 500", T + f"INFO {DELIVERED_LINE}")
        self.assertEqual(s.wkms, "failed")
        self.assertTrue(s.errors)

    def test_failure_is_not_overwritten_by_later_success_status(self):
        s = self.feed(T + "INFO send_url_asset: {...}", T + f"ERROR {FAILED_LINE}: ConnectionError",
                      "2026-01-15 17:03:23 HOST x[1] INFO status message: {'Status': 0}")
        self.assertEqual(s.wkms, "failed")


if __name__ == "__main__":
    unittest.main()
