import json
import unittest

from ios_update_helper.reporting.report import ReportData, to_json, to_markdown
from ios_update_helper.reporting.sanitize import find_identifiers

# Every identifier below is invented for the test.  privacy-scan: allow-file


def _data() -> ReportData:
    d = ReportData()
    d.device = {"product_type": "iPhone14,7", "product_version": "26.1", "device_name": "Alex's iPhone",
                "ecid": 1234567890123, "serial_number": "ABCD1234EFGH"}
    d.usb = [{"mode": "recovery", "pid": "1281", "instance_id": r"USB\VID_05AC&PID_1281\ECID:0x00ABCDEF123456"}]
    d.notes = [r"Restore of 00001111-000A1B2C3D4E5F60 failed for C:\Users\somebody\x.ipsw"]
    return d


class ReportTest(unittest.TestCase):
    def test_markdown_is_redacted(self):
        md = to_markdown(_data())
        for secret in ("Alex", "1234567890123", "ABCD1234EFGH", "00ABCDEF123456", "000A1B2C3D4E5F60", "somebody"):
            self.assertNotIn(secret, md)
        self.assertIn("iPhone14,7", md)
        self.assertEqual(find_identifiers(md), [])

    def test_json_is_valid_and_redacted(self):
        text = to_json(_data())
        obj = json.loads(text)
        self.assertEqual(obj["device"]["product_type"], "iPhone14,7")
        for secret in ("Alex", "1234567890123", "ABCD1234EFGH", "00ABCDEF123456", "somebody"):
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
