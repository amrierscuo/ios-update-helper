import tempfile
import unittest
from pathlib import Path

from ios_update_helper.core.tail import LogTail


class TailTest(unittest.TestCase):
    def test_partial_lines_and_truncation(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.log"
            p.write_bytes(b"one\ntw")
            t = LogTail(p)
            self.assertEqual(t.read_new_lines(), ["one"])
            with p.open("ab") as f:
                f.write(b"o\nthree\n")
            self.assertEqual(t.read_new_lines(), ["two", "three"])
            self.assertEqual(t.read_new_lines(), [])
            p.write_bytes(b"new\n")  # truncated / rotated
            self.assertEqual(t.read_new_lines(), ["new"])

    def test_missing_file(self):
        self.assertEqual(LogTail(Path("does-not-exist.log")).read_new_lines(), [])


if __name__ == "__main__":
    unittest.main()
