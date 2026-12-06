# Every identifier in this file is invented for the test.  privacy-scan: allow-file
import tempfile
import unittest
from pathlib import Path

from ios_update_helper.safety.guards import SafetyError
from ios_update_helper.windows import drivers

INST_A = "USB\\VID_05AC&PID_1281\\AAAA"
INST_B = "USB\\VID_05AC&PID_1281\\BBBB"


class JournalTest(unittest.TestCase):
    def test_pending_bindings(self):
        entries = [
            {"action": "bind", "state": "pending", "instance": INST_A},
            {"action": "bind", "state": "done", "instance": INST_A},
            {"action": "bind", "state": "failed", "instance": INST_B},
        ]
        self.assertEqual(drivers.pending_bindings(entries), [INST_A])
        entries.append({"action": "undo", "state": "done", "instance": INST_A})
        self.assertEqual(drivers.pending_bindings(entries), [])
        entries.append({"action": "bind", "state": "done", "instance": INST_A})   # bound again later
        self.assertEqual(drivers.pending_bindings(entries), [INST_A])
        entries.append({"action": "undo", "state": "failed", "instance": INST_A})
        self.assertEqual(drivers.pending_bindings(entries), [INST_A])

    def test_journal_written_by_powershell_is_read(self):
        with tempfile.TemporaryDirectory() as d:
            j = Path(d) / "j.jsonl"
            j.write_bytes(b'\xef\xbb\xbf{"action":"bind","state":"done","instance":"X"}\r\nnot json\r\n')
            self.assertEqual(len(drivers.read_journal(j)), 1)

    def test_status_redacts_instances(self):
        st = drivers.status()
        self.assertIn("bindings_to_undo", st)
        for i in st["bindings_to_undo"]:
            self.assertTrue(i.endswith("<redacted>"))


class PackageTest(unittest.TestCase):
    def test_only_libwdi_packages_for_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            inf = Path(d)
            (inf / "oem1.inf").write_text("; libwdi\n[Devices]\nUSB\\VID_05AC&PID_1281\n", encoding="utf-8")
            (inf / "oem2.inf").write_text("; libwdi\nUSB\\VID_1234&PID_0001\n", encoding="utf-8")
            (inf / "oem3.inf").write_text("Apple driver USB\\VID_05AC&PID_1281\n", encoding="utf-8")
            self.assertEqual([p.published_name for p in drivers.find_winusb_packages(inf)], ["oem1.inf"])

    def test_remove_packages_refuses_unknown_names(self):
        with self.assertRaises(SafetyError):
            drivers.remove_packages(["oem99999.inf"])
        with self.assertRaises(SafetyError):
            drivers.remove_packages(["..\\evil.inf"])

    def test_elevated_arguments_cannot_break_quoting(self):
        with self.assertRaises(SafetyError):
            drivers.run_elevated(Path("x.ps1"), ['a" -Command "evil'])


if __name__ == "__main__":
    unittest.main()
