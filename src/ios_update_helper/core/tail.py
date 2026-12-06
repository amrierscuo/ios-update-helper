"""Incremental log reading: only new bytes are read, never the whole file again."""
from __future__ import annotations

import os
from pathlib import Path


class LogTail:
    """Returns complete new lines appended to a file since the previous call.

    Handles truncation/rotation (file becomes smaller) by starting again from the top,
    and keeps an incomplete last line in a buffer until it is finished.
    """

    def __init__(self, path: Path, from_end: bool = False, encoding: str = "utf-8"):
        self.path = Path(path)
        self.encoding = encoding
        self._offset = 0
        self._buffer = b""
        if from_end and self.path.exists():
            self._offset = self.path.stat().st_size

    def read_new_lines(self, max_bytes: int = 4 * 1024 * 1024) -> list[str]:
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return []
        if size < self._offset:  # truncated or replaced
            self._offset, self._buffer = 0, b""
        if size == self._offset:
            return []
        with self.path.open("rb") as f:
            f.seek(self._offset)
            chunk = f.read(min(max_bytes, size - self._offset))
        self._offset += len(chunk)
        data = self._buffer + chunk
        *complete, self._buffer = data.split(b"\n")
        return [line.rstrip(b"\r").decode(self.encoding, "replace") for line in complete]
