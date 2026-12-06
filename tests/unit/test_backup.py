import plistlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from ios_update_helper.backup.manifest import backup_target_problems, verify_backup


def make_backup(root: Path, files=("aa11", "bb22"), present=("aa11", "bb22"), state="finished", encrypted=False):
    (root / "Info.plist").write_bytes(plistlib.dumps({"Product Type": "iPhone14,7", "Product Version": "26.0.1"}))
    (root / "Status.plist").write_bytes(plistlib.dumps({"SnapshotState": state, "IsFullBackup": True}))
    (root / "Manifest.plist").write_bytes(plistlib.dumps({"IsEncrypted": encrypted}))
    con = sqlite3.connect(root / "Manifest.db")
    con.execute("CREATE TABLE Files (fileID TEXT PRIMARY KEY, domain TEXT, relativePath TEXT, flags INTEGER)")
    for f in files:
        con.execute("INSERT INTO Files VALUES (?, 'HomeDomain', 'x', 1)", (f,))
    con.execute("INSERT INTO Files VALUES ('dir1', 'HomeDomain', 'd', 2)")
    con.commit()
    con.close()
    for f in present:
        (root / f[:2]).mkdir(exist_ok=True)
        (root / f[:2] / f).write_bytes(b"x")


class BackupTest(unittest.TestCase):
    def test_complete_backup(self):
        with tempfile.TemporaryDirectory() as d:
            make_backup(Path(d))
            c = verify_backup(Path(d))
            self.assertTrue(c.ok, c.notes)
            self.assertEqual((c.files_listed, c.files_missing), (2, 0))

    def test_missing_files_and_unfinished(self):
        with tempfile.TemporaryDirectory() as d:
            make_backup(Path(d), present=("aa11",), state="new")
            c = verify_backup(Path(d))
            self.assertFalse(c.ok)
            self.assertEqual(c.files_missing, 1)

    def test_encrypted_backup_is_structure_only(self):
        with tempfile.TemporaryDirectory() as d:
            make_backup(Path(d), encrypted=True)
            c = verify_backup(Path(d))
            self.assertIsNone(c.files_listed)
            self.assertTrue(any("Encrypted" in n for n in c.notes))

    def test_target_must_be_empty(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(backup_target_problems(Path(d), 1), [])
            (Path(d) / "old").write_text("x")
            self.assertTrue(backup_target_problems(Path(d), 1))
            self.assertTrue(backup_target_problems(Path(d) / "missing", 1))
            self.assertTrue(backup_target_problems(Path(d), 10**18)[-1].startswith("Not enough"))


if __name__ == "__main__":
    unittest.main()
