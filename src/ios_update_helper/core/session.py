"""Update sessions and the exclusive update lock.

* Every update gets a new session id and its own directory with a log file that is created
  exclusively (never appended to an older log), so an earlier ``Status: 0`` cannot be mistaken for
  the result of this run.
* :class:`UpdateLock` is an operating-system file lock shared by every process of this tool. While an
  update holds it, no second update and no driver change can start, in this process or another one.
  The lock is released automatically by the operating system if the process dies.
"""
from __future__ import annotations

import json
import os
import secrets
import time
from dataclasses import dataclass
from pathlib import Path

from ios_update_helper.core.paths import data_dir, sessions_dir

if os.name == "nt":
    import msvcrt
else:  # pragma: no cover - exercised on Linux CI
    import fcntl


class LockBusyError(RuntimeError):
    """Another update (or a driver change) is in progress."""


@dataclass(frozen=True)
class Session:
    id: str
    dir: Path

    @property
    def log_file(self) -> Path:
        return self.dir / "update.log"

    @property
    def journal(self) -> Path:
        return self.dir / "events.jsonl"

    @property
    def marker(self) -> str:
        return f"===== ios-update-helper session {self.id}"


def new_session(root: Path | None = None) -> Session:
    root = root or sessions_dir()
    for _ in range(5):
        sid = time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)
        d = root / sid
        try:
            d.mkdir(parents=True)
        except FileExistsError:
            continue
        s = Session(sid, d)
        with s.log_file.open("x", encoding="utf-8") as f:  # exclusive create: never reuse a log
            f.write(s.marker + " start " + time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
        return s
    raise RuntimeError("Could not create a unique session directory.")


class UpdateLock:
    """Exclusive, cross-process lock. Use as a context manager or call acquire()/release()."""

    def __init__(self, path: Path | None = None):
        self.path = path or (data_dir() / "update.lock")
        self._fh = None

    def acquire(self, purpose: str, session_id: str | None = None) -> None:
        if self._fh is not None:
            raise LockBusyError("This lock object is already held.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(self.path, "a+b")
        try:
            if os.name == "nt":
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
            else:  # pragma: no cover
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fh.close()
            raise LockBusyError(f"Another operation is in progress ({self.describe() or 'unknown'}).") from None
        self._fh = fh
        info = json.dumps({"purpose": purpose, "session": session_id, "pid": os.getpid(), "since": time.time()})
        (self.path.with_suffix(".info")).write_text(info, encoding="utf-8")

    def release(self) -> None:
        if self._fh is None:
            return
        try:
            self.path.with_suffix(".info").unlink(missing_ok=True)
            if os.name == "nt":
                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:  # pragma: no cover
                fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
        finally:
            self._fh.close()
            self._fh = None

    @property
    def held(self) -> bool:
        return self._fh is not None

    def describe(self) -> str | None:
        try:
            info = json.loads(self.path.with_suffix(".info").read_text(encoding="utf-8"))
            return f"{info.get('purpose')} since {time.strftime('%H:%M', time.localtime(info.get('since', 0)))}"
        except Exception:
            return None

    def is_busy(self) -> bool:
        """True if another holder has the lock. Does not keep it."""
        if self._fh is not None:
            return True
        try:
            self.acquire("probe")
        except LockBusyError:
            return True
        self.release()
        return False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()
