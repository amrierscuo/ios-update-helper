import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ios_update_helper.core.events import Event, EventBus
from ios_update_helper.reporting import sanitize as S
from ios_update_helper.reporting.sanitize import find_identifiers, sanitize, sanitize_obj

# Every identifier below is invented for the test.  privacy-scan: allow-file


class TextRulesTest(unittest.TestCase):
    def check(self, raw: str, must_not_contain: str) -> str:
        out = sanitize(raw)
        self.assertNotIn(must_not_contain, out)
        self.assertEqual(find_identifiers(out), [])
        return out

    def test_udid(self):
        self.check("device 00001111-000A1B2C3D4E5F60 connected", "000A1B2C3D4E5F60")

    def test_ecid_variants(self):
        self.check("ECID: 0x00ABCDEF123456", "00ABCDEF123456")
        self.check("x-intnt-apecid=123456789012345", "123456789012345")
        self.check("restore update --ecid 0x1234567890 -i a.ipsw", "0x1234567890")
        self.check("restore update --ecid=0x1234567890", "0x1234567890")
        self.check("{'ApECID': 123456789012345}", "123456789012345")
        self.check("UniqueChipID: 123456789012345", "123456789012345")

    def test_serial_and_srnm(self):
        self.check("SerialNumber: ABCD1234EFGH", "ABCD1234EFGH")
        self.check("serial_number=ABCD1234EFGH", "ABCD1234EFGH")
        self.check("CPID:8110 SRNM:[ABCD1234EFGH]", "ABCD1234EFGH")

    def test_imei_phone_email(self):
        self.check("IMEI: 351234567890123", "351234567890123")
        self.check("call +39 333 123 4567", "123 4567")
        self.check("contact someone@example.org", "someone@example.org")

    def test_tokens(self):
        self.check("Authorization: Bearer abc1.def2.ghi3", "abc1.def2.ghi3")
        self.check("token=abcdefghijklmnopqrst", "abcdefghijklmnopqrst")            # letters only
        self.check("Bearer abcdefghijklmnopqrstuv", "abcdefghijklmnopqrstuv")         # letters only
        self.check("password: hunter2hunter", "hunter2hunter")
        self.assertEqual(sanitize("a basic network check"), "a basic network check")

    def test_blobs_and_key_ids(self):
        self.check("nonce b'\\x01\\x02\\x03\\x04\\x05\\x06\\x07\\x08\\x09\\x10\\x11\\x12\\x13\\x14\\x15\\x16'", "\\x16")
        self.check("digest " + "ab" * 20, "ab" * 20)
        self.check("GET https://fcs-keys-pub-prod.cdn-apple.com/fcs-keys/some/key/id", "some/key/id")

    def test_device_names(self):
        self.check("Device Name: Alex's iPhone", "Alex")
        self.check('"DeviceName": "Alex\'s iPhone"', "Alex")
        self.check("device_name='Sam iPad'", "Sam")

    def test_user_paths_and_names(self):
        out = self.check(r"C:\Users\somebody\Downloads\x.ipsw", "somebody")
        self.assertIn(r"C:\Users\<user>\Downloads", out)
        self.assertEqual(sanitize("hello Zed99", ["Zed99"]), "hello <name>")
        self.assertEqual(sanitize("Zed99x stays", ["Zed99"]), "Zed99x stays")   # word boundary

    def test_common_user_names_are_not_redacted(self):
        with mock.patch.dict(os.environ, {"USERNAME": "root", "USER": "root", "COMPUTERNAME": "PC"}), \
                mock.patch("getpass.getuser", return_value="root"):
            self.assertEqual(S._local_names(), [])
            self.assertEqual(sanitize("rootfs mounted as root"), "rootfs mounted as root")

    def test_model_info_is_kept(self):
        text = "iPhone14,7 iOS 27.2.1 (24C101) status 1109 checkpoint 0x6B4"
        self.assertEqual(sanitize(text), text)


class StructuredTest(unittest.TestCase):
    def test_sensitive_keys_are_replaced_whole(self):
        data = {"ECID": 1234, "UniqueChipID": 99, "device_name": "Alex", "SerialNumber": "X",
                "nested": [{"instance_id": "USB\\VID_05AC&PID_1281\\ABC"}], "product_type": "iPhone14,7"}
        out = sanitize_obj(data)
        for k in ("ECID", "UniqueChipID", "device_name", "SerialNumber"):
            self.assertEqual(out[k], "<redacted>")
        self.assertEqual(out["nested"][0]["instance_id"], "<redacted>")
        self.assertEqual(out["product_type"], "iPhone14,7")

    def test_serialization_stays_valid_json(self):
        tricky = {"msg": 'quote " and ECID: 0x00ABCDEF123456 and token="abc123def456"', "b": b"\x00\x01"}
        text = json.dumps(sanitize_obj(tricky))
        back = json.loads(text)
        self.assertNotIn("00ABCDEF123456", text)
        self.assertEqual(back["b"], "b'<bytes>'")

    def test_event_journal_has_no_ecid(self):
        with tempfile.TemporaryDirectory() as d:
            journal = Path(d) / "events.jsonl"
            bus = EventBus(journal=journal)
            bus.publish(Event("log", "restore --ecid 0x00ABCDEF123456", data={"ecid": 1234567890123}))
            text = journal.read_text(encoding="utf-8")
            self.assertNotIn("00ABCDEF123456", text)
            self.assertNotIn("1234567890123", text)
            json.loads(text.splitlines()[0])


if __name__ == "__main__":
    unittest.main()
