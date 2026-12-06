"""Find local iOS backups and check whether they are complete, without reading their contents.

Only ``Info.plist``, ``Status.plist`` and ``Manifest.plist`` metadata are read, and only the fields
listed below. File contents of the backup are never opened.
"""
from __future__ import annotations

import os
import plistlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass
class BackupSummary:
    folder: Path
    product_type: str | None
    product_version: str | None
    last_backup: datetime | None
    is_full: bool | None
    snapshot_state: str | None          # "finished" when the backup completed
    encrypted: bool | None
    size_bytes: int | None

    @property
    def complete(self) -> bool:
        return self.snapshot_state == "finished"

    def to_dict(self) -> dict:
        return {"folder": "<backup>", "product_type": self.product_type, "product_version": self.product_version,
                "last_backup": self.last_backup.isoformat() if self.last_backup else None, "is_full": self.is_full,
                "snapshot_state": self.snapshot_state, "complete": self.complete, "encrypted": self.encrypted,
                "size_bytes": self.size_bytes}


LIMITATIONS = (
    "An unencrypted backup does not contain saved passwords, Wi-Fi settings, website history, Health and "
    "Screen Time data. Some apps (for example WhatsApp) keep their chat history in their own cloud backup, "
    "not in the computer backup. Check those apps before updating."
)


def _load(p: Path) -> dict:
    try:
        return plistlib.loads(p.read_bytes())
    except Exception:
        return {}


def summarize(folder: Path, measure_size: bool = False) -> BackupSummary:
    info, status, manifest = (_load(folder / n) for n in ("Info.plist", "Status.plist", "Manifest.plist"))
    size = None
    if measure_size:
        size = sum(e.stat().st_size for e in os.scandir(folder) if e.is_file())
        size += sum(f.stat().st_size for d in os.scandir(folder) if d.is_dir()
                    for f in os.scandir(d.path) if f.is_file())
    return BackupSummary(folder, info.get("Product Type"), info.get("Product Version"),
                         info.get("Last Backup Date") or status.get("Date"), status.get("IsFullBackup"),
                         status.get("SnapshotState"), manifest.get("IsEncrypted"), size)


def default_backup_roots() -> list[Path]:
    roots = [Path.home() / "Apple/MobileSync/Backup",
             Path(os.environ.get("APPDATA", "")) / "Apple Computer/MobileSync/Backup"]
    return [r for r in roots if r.exists()]


def find_backups(roots: list[Path] | None = None) -> list[BackupSummary]:
    out = []
    for root in roots or default_backup_roots():
        for d in root.iterdir():
            if d.is_dir() and (d / "Info.plist").exists():
                out.append(summarize(d))
    return out


def backup_command(target_dir: Path) -> list[str]:
    """pymobiledevice3 full backup into a user-chosen folder (the caller asks for confirmation)."""
    return ["pymobiledevice3", "backup2", "backup", "--full", str(target_dir)]


# ---------------------------------------------------------------- integrity verification

@dataclass
class BackupCheck:
    snapshot_finished: bool
    encrypted: bool | None
    manifest_db: bool
    database_ok: bool | None
    files_listed: int | None
    files_missing: int | None
    notes: list[str]

    @property
    def ok(self) -> bool:
        return (self.snapshot_finished and self.manifest_db and self.database_ok is not False
                and not self.files_missing)

    def to_dict(self) -> dict:
        d = dict(self.__dict__)
        d["ok"] = self.ok
        return d


def verify_backup(folder: Path, max_missing_listed: int = 0) -> BackupCheck:
    """Checks the structure of a backup without opening any backed-up file.

    * Status.plist must say the snapshot finished.
    * Manifest.db must exist. For unencrypted backups it is opened read-only, checked with
      ``PRAGMA quick_check``, and every file entry is checked for the presence of its data file
      (by name only). Encrypted backups cannot be checked further without the password.
    """
    import sqlite3

    s = summarize(folder)
    notes: list[str] = []
    db = folder / "Manifest.db"
    check = BackupCheck(s.complete, s.encrypted, db.is_file(), None, None, None, notes)
    if not s.complete:
        notes.append("Status.plist does not mark the backup as finished.")
    if not db.is_file():
        notes.append("Manifest.db is missing: the backup is unusable.")
        return check
    if s.encrypted:
        notes.append("Encrypted backup: its file list cannot be checked without the password. Only the structure "
                     "was checked.")
        return check
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
        try:
            check.database_ok = con.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            rows = con.execute("SELECT fileID FROM Files WHERE flags = 1").fetchall()
        finally:
            con.close()
    except sqlite3.DatabaseError as exc:
        check.database_ok = False
        notes.append(f"Manifest.db cannot be read: {exc.__class__.__name__}")
        return check
    check.files_listed = len(rows)
    missing = 0
    for (file_id,) in rows:
        if not isinstance(file_id, str) or len(file_id) < 3 or not (folder / file_id[:2] / file_id).is_file():
            missing += 1
    check.files_missing = missing
    if missing:
        notes.append(f"{missing} of {len(rows)} files listed in Manifest.db are missing from the backup folder.")
    return check


def backup_target_problems(target: Path, needed_bytes: int | None) -> list[str]:
    """Reasons not to write a new backup to ``target`` (empty list = fine). Read-only."""
    import shutil

    problems = []
    if not target.is_dir():
        problems.append("The target folder does not exist.")
        return problems
    if any(target.iterdir()):
        problems.append("The target folder is not empty. Choose an empty folder so no existing backup is touched.")
    if needed_bytes:
        free = shutil.disk_usage(target).free
        if free < needed_bytes * 1.1:
            problems.append(f"Not enough free space: {free / 1024**3:.1f} GiB free, about "
                            f"{needed_bytes * 1.1 / 1024**3:.1f} GiB needed.")
    return problems
