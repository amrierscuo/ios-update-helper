"""Guided full backup to a folder the user chose (pymobiledevice3 ``backup2 backup --full``).

The backup runs in a child process under the exclusive update lock (no update or driver change can
start meanwhile), writes to a new empty folder only, and logs to its own session directory. Existing
backups are never modified or deleted.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from ios_update_helper.backup.manifest import backup_target_problems
from ios_update_helper.core.session import Session, UpdateLock, new_session
from ios_update_helper.safety.guards import ActionKind, PlannedAction, SafetyError


def child_command(target: Path) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "_backup-child", str(target)]
    return [sys.executable, "-m", "ios_update_helper.backup.create", str(target)]


def plan_action(target: Path) -> PlannedAction:
    return PlannedAction(ActionKind.COMPUTER_CHANGE, f"Create a full backup in {target}",
                         "pymobiledevice3 copies the device's backup data into this empty folder. The device may "
                         "ask for its passcode. Nothing on the device is changed and no existing backup is touched.",
                         reversible=True)


def run_backup(target: Path, needed_bytes: int | None, lock: UpdateLock | None = None) -> tuple[int, Session]:
    problems = backup_target_problems(target, needed_bytes)
    if problems:
        raise SafetyError(" ".join(problems))
    lock = lock or UpdateLock()
    lock.acquire("backup")
    try:
        session = new_session()
        with session.log_file.open("a", encoding="utf-8") as log:
            rc = subprocess.call(child_command(target), stdout=log, stderr=subprocess.STDOUT,
                                 env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        return rc, session
    finally:
        lock.release()


def child_main(argv: list[str]) -> int:
    """Child process: only ``backup2 backup --full <empty folder>`` can be run from here."""
    if len(argv) != 1:
        print("usage: <target folder>", file=sys.stderr)
        return 2
    target = Path(argv[0])
    if not target.is_dir() or any(target.iterdir()):
        print("ios-update-helper: the target must be an existing empty folder.", file=sys.stderr)
        return 2
    from pymobiledevice3.__main__ import main as pmd3_main

    sys.argv = ["pymobiledevice3", "backup2", "backup", "--full", str(target)]
    return int(pmd3_main() or 0)


if __name__ == "__main__":
    raise SystemExit(child_main(sys.argv[1:]))
