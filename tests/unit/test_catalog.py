import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from ios_update_helper.firmware import catalog

DATA = b"fake firmware bytes"
GOOD = {"firmwares": [
    {"version": "27.2.1", "buildid": "24C101", "signed": True, "filesize": len(DATA),
     "url": "https://updates.cdn-apple.com/x/iPhone_27.2.1_Restore.ipsw",
     "sha256sum": hashlib.sha256(DATA).hexdigest()},
    {"version": "27.0", "buildid": "24A1", "signed": False, "url": "https://mirror.example.org/fw.ipsw"},
]}


class Resp(io.BytesIO):
    headers = {"Content-Length": str(len(DATA))}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class CatalogTest(unittest.TestCase):
    def test_only_apple_hosts(self):
        builds = catalog.parse_catalog("iPhone14,7", GOOD)
        self.assertEqual([b.build for b in builds], ["24C101"])
        self.assertTrue(catalog.signing_hint("iPhone14,7", "27.2.1", fetch=lambda u: GOOD))
        self.assertIsNone(catalog.signing_hint("iPhone14,7", "1.0", fetch=lambda u: GOOD))

    def test_download_is_verified(self):
        b = catalog.parse_catalog("iPhone14,7", GOOD)[0]
        with tempfile.TemporaryDirectory() as d:
            path = catalog.download(b, Path(d), opener=lambda req, timeout: Resp(DATA))
            self.assertEqual(path.read_bytes(), DATA)

    def test_mismatch_deletes_the_file(self):
        b = catalog.parse_catalog("iPhone14,7", GOOD)[0]
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                catalog.download(b, Path(d), opener=lambda req, timeout: Resp(b"tampered"))
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_refuses_foreign_or_unverifiable_downloads(self):
        b = catalog.CatalogBuild("iPhone14,7", "1", "1", True, "https://mirror.example.org/a.ipsw", 1, None, "00")
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            catalog.download(b, Path(d))
        b = catalog.CatalogBuild("iPhone14,7", "1", "1", True, "https://updates.cdn-apple.com/a.ipsw", 1, None, None)
        with tempfile.TemporaryDirectory() as d, self.assertRaises(ValueError):
            catalog.download(b, Path(d))


if __name__ == "__main__":
    unittest.main()
