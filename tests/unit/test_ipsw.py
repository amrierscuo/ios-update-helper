import tempfile
import unittest
from pathlib import Path

from ios_update_helper.firmware.ipsw import inspect_ipsw, verify

from ._paths import make_ipsw


class IpswTest(unittest.TestCase):
    def test_inspect_and_verify(self):
        with tempfile.TemporaryDirectory() as d:
            p = make_ipsw(Path(d) / "fw.ipsw")
            info = inspect_ipsw(p)
            self.assertIsNone(info.error)
            self.assertEqual(info.product_version, "27.2.1")
            self.assertTrue(info.supports("iPhone14,7"))
            self.assertTrue(info.has_update_identity)
            self.assertTrue(verify(p)[0])
            self.assertFalse(verify(p, "0" * 40)[0])

    def test_erase_only_ipsw(self):
        with tempfile.TemporaryDirectory() as d:
            p = make_ipsw(Path(d) / "fw.ipsw", behaviors=("Erase",))
            self.assertFalse(inspect_ipsw(p).has_update_identity)

    def test_not_a_zip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "fw.ipsw"
            p.write_bytes(b"not a zip")
            self.assertIsNotNone(inspect_ipsw(p).error)


if __name__ == "__main__":
    unittest.main()
