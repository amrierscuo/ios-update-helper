import unittest

from ios_update_helper.diagnostics.apple_devices import Cause, analyze_file

from ._paths import FIXTURES


class DiagnosticsTest(unittest.TestCase):
    def test_error_1109_wkms(self):
        attempts = analyze_file(FIXTURES / "apple_devices_1109.log")
        self.assertEqual(len(attempts), 2)
        a = attempts[0]
        self.assertEqual(a.finished_status, 1109)
        self.assertEqual(a.fingerprint, "06B4.0000")
        self.assertTrue(a.last_checkpoint.startswith("0x6B4"))
        self.assertEqual(a.primary.cause, Cause.WKMS_KEY)
        causes = {f.cause: f for f in a.findings}
        self.assertIn(Cause.NETWORK_TIMEOUT, causes)
        self.assertTrue(causes[Cause.USB].is_consequence, "USB drop happens after the failure")
        self.assertEqual(a.app_versions.get("target_build"), "24C101")

    def test_success(self):
        (a,) = analyze_file(FIXTURES / "apple_devices_success.log")
        self.assertTrue(a.succeeded)
        self.assertEqual(a.findings, [])

    def test_cancelled_session_has_no_findings(self):
        (a,) = analyze_file(FIXTURES / "apple_devices_cancelled.log")
        self.assertIsNone(a.finished_status)
        self.assertEqual(a.findings, [])


if __name__ == "__main__":
    unittest.main()
