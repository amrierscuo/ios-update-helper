"""Plans, re-validates and runs one data-preserving update in a child process.

Order of events for an update:

1. :func:`make_plan` identifies exactly one device, inspects the IPSW and records the backup
   acknowledgement. The plan is bound to that device (ECID, kept in memory only).
2. The user confirms the plan (CLI ``yes`` or a dashboard confirmation code).
3. :meth:`UpdateRunner.start` takes the exclusive update lock, then calls :func:`revalidate_plan`
   *again*: same single device, same model, IPSW unchanged and still compatible, backup acknowledged.
4. A new session (unique id, new log file) is created and pymobiledevice3 runs in a child process.
5. Success is reported only when the child exits with 0 **and** this session's log contains
   ``Status 0``. Installation success is not first boot and not user-data verification.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ios_update_helper.core.events import Event, EventBus, Level, Phase
from ios_update_helper.core.session import LockBusyError, Session, UpdateLock, new_session
from ios_update_helper.core.tail import LogTail
from ios_update_helper.devices.identify import DeviceTarget, identify_all, revalidate, select_single
from ios_update_helper.firmware.ipsw import Ipsw, inspect_ipsw
from ios_update_helper.restore.progress import RestoreLogParser
from ios_update_helper.safety.guards import ActionKind, PlannedAction, SafetyError, check_restore_args


@dataclass(frozen=True)
class FirmwareRef:
    path: Path
    size: int
    mtime_ns: int
    product_version: str | None
    build_version: str | None

    @classmethod
    def of(cls, ipsw: Ipsw) -> "FirmwareRef":
        st = ipsw.path.stat()
        return cls(ipsw.path, st.st_size, st.st_mtime_ns, ipsw.product_version, ipsw.build_version)


@dataclass(frozen=True)
class UpdatePlan:
    device: DeviceTarget
    firmware: FirmwareRef
    backup_confirmed: bool
    settle_seconds: float = 8.0
    stall_minutes: float = 12.0          # warn (never abort) when the log is silent this long
    created: float = field(default_factory=time.time)

    def restore_args(self) -> list[str]:
        if self.device.ecid is None:
            raise SafetyError("The update is not bound to an identified device.")
        return check_restore_args(["-i", str(self.firmware.path), "--ecid", hex(self.device.ecid), "-v"])

    def action(self) -> PlannedAction:
        what = f"iOS {self.firmware.product_version} ({self.firmware.build_version})"
        return PlannedAction(
            ActionKind.DEVICE_CHANGE,
            f"Update the connected {self.device.product_type} (ref {self.device.ref}) to {what} without erasing it",
            f"Firmware file: {self.firmware.path.name}. pymobiledevice3 installs it in update mode (--no-erase). "
            "User data is normally kept, but no update can guarantee it: your backup must be complete. "
            "Do not disconnect the device until it has booted. Nothing is retried automatically.",
            reversible=False,
        )


def check_firmware(ref: FirmwareRef, product_type: str | None) -> Ipsw:
    if not ref.path.is_file():
        raise SafetyError("The firmware file is no longer available.")
    st = ref.path.stat()
    if st.st_size != ref.size or st.st_mtime_ns != ref.mtime_ns:
        raise SafetyError("The firmware file changed since the update was planned.")
    ipsw = inspect_ipsw(ref.path)
    if ipsw.error:
        raise SafetyError(f"Cannot use this IPSW: {ipsw.error}")
    if not ipsw.has_update_identity:
        raise SafetyError("This IPSW has no update (non-erase) build identity.")
    if (ipsw.product_version, ipsw.build_version) != (ref.product_version, ref.build_version):
        raise SafetyError("The firmware version changed since the update was planned.")
    if product_type and not ipsw.supports(product_type):
        raise SafetyError(f"This IPSW does not support {product_type}.")
    return ipsw


def make_plan(ipsw_path: Path, backup_confirmed: bool, identify: Callable[[], list[DeviceTarget]] = identify_all,
              settle_seconds: float = 8.0) -> UpdatePlan:
    if not backup_confirmed:
        raise SafetyError("Confirm that you have a complete, verified backup first.")
    if ipsw_path.suffix.lower() != ".ipsw" or not ipsw_path.is_file():
        raise SafetyError("Enter the full path of an existing .ipsw file.")
    device = select_single(identify())
    ipsw = inspect_ipsw(ipsw_path)
    if ipsw.error:
        raise SafetyError(f"Cannot use this IPSW: {ipsw.error}")
    ref = FirmwareRef.of(ipsw)
    check_firmware(ref, device.product_type)
    plan = UpdatePlan(device, ref, backup_confirmed, settle_seconds)
    plan.restore_args()
    return plan


def revalidate_plan(plan: UpdatePlan, identify: Callable[[], list[DeviceTarget]] = identify_all) -> None:
    if not plan.backup_confirmed:
        raise SafetyError("The backup was not acknowledged.")
    if time.time() - plan.created > 3600:
        raise SafetyError("The update plan is older than one hour. Plan it again.")
    current = revalidate(plan.device, identify())
    check_firmware(plan.firmware, current.product_type)
    plan.restore_args()


def command_for(plan: UpdatePlan) -> list[str]:
    child = ["--settle", str(plan.settle_seconds), "--", *plan.restore_args()]
    if getattr(sys, "frozen", False):  # PyInstaller build: the executable dispatches the hidden child command
        return [sys.executable, "_restore-child", *child]
    return [sys.executable, "-m", "ios_update_helper.restore.pmd3_entry", *child]


class UpdateRunner:
    """Runs one update. Never retries on its own. Holds the update lock until the child exits."""

    def __init__(self, plan: UpdatePlan, bus: EventBus, lock: UpdateLock | None = None,
                 identify: Callable[[], list[DeviceTarget]] = identify_all,
                 session_factory: Callable[[], Session] = new_session,
                 command: Callable[[UpdatePlan], list[str]] = command_for):
        self.plan, self.bus = plan, bus
        self.lock = lock or UpdateLock()
        self.identify = identify
        self.session_factory = session_factory
        self.command = command
        self.parser = RestoreLogParser()
        self.session: Session | None = None
        self.process: subprocess.Popen | None = None
        self.exit_code: int | None = None
        self.succeeded: bool | None = None
        self._done = threading.Event()

    @property
    def running(self) -> bool:
        return self.process is not None and not self._done.is_set()

    def start(self) -> Session:
        self.lock.acquire("update")          # raises LockBusyError if anything else is running
        try:
            revalidate_plan(self.plan, self.identify)
            self.session = self.session_factory()
            env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", IUH_SESSION=self.session.id)
            with self.session.log_file.open("a", encoding="utf-8") as log:
                self.process = subprocess.Popen(self.command(self.plan), stdout=log, stderr=subprocess.STDOUT,
                                                env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except BaseException:
            self.lock.release()
            raise
        self.bus.publish(Event("session", f"Update session {self.session.id} started", phase=Phase.TSS,
                               data={"session": self.session.id}))
        threading.Thread(target=self._follow, name="restore-follow", daemon=True).start()
        return self.session

    def _follow(self) -> None:
        assert self.session is not None and self.process is not None
        tail = LogTail(self.session.log_file)
        last_activity, warned = time.time(), False
        try:
            while True:
                lines = tail.read_new_lines()
                if lines:
                    last_activity, warned = time.time(), False
                    self.bus.publish_many(self.parser.feed_many(lines))
                elif not warned and time.time() - last_activity > self.plan.stall_minutes * 60:
                    warned = True
                    self.bus.publish(Event("stall", f"No restore output for {self.plan.stall_minutes:.0f} minutes. "
                                           "Do not disconnect the device; some steps are silent for a long time.",
                                           phase=self.parser.state.phase, level=Level.WARNING))
                if self.process.poll() is not None:
                    self.bus.publish_many(self.parser.feed_many(tail.read_new_lines()))
                    self._finish(self.process.returncode)
                    return
                time.sleep(0.5)
        finally:
            self.lock.release()
            self._done.set()

    def _finish(self, code: int) -> None:
        self.exit_code = code
        self.succeeded = code == 0 and self.parser.state.finished_ok
        if self.succeeded:
            msg = ("Installation finished (exit code 0, device reported Status 0). Wait for the first boot and data "
                   "migration, then verify the device: this is not yet a confirmed successful update.")
        elif code == 0:
            msg = "pymobiledevice3 exited with code 0 but this session's log has no Status 0. Treat it as failed."
        else:
            msg = f"pymobiledevice3 exited with code {code}. Nothing will be retried automatically."
        self.bus.publish(Event("exit", msg, phase=Phase.FINISH if self.succeeded else self.parser.state.phase,
                               level=Level.INFO if self.succeeded else Level.ERROR,
                               data={"exit_code": code, "installed": bool(self.succeeded),
                                     "session": self.session.id if self.session else None}))

    def wait(self, timeout: float | None = None) -> int | None:
        self._done.wait(timeout)
        return self.exit_code


__all__ = ["FirmwareRef", "UpdatePlan", "UpdateRunner", "make_plan", "revalidate_plan", "command_for",
           "check_firmware", "LockBusyError"]
