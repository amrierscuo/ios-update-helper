"""WinUSB preparation for Recovery Mode and its transactional rollback.

Background (confirmed on Windows 11): pymobiledevice3 talks to a device in Recovery Mode through
libusb, which needs the WinUSB driver on the composite device ``USB\\VID_05AC&PID_1281``. Windows binds
its inbox ``usbccgp`` driver instead, and binds it *again* every time the device re-enumerates
(iBoot -> iBEC). The restore-mode device ``PID_12AC`` is reached through Apple's usbmux and must keep
Apple's driver.

Model:

* The WinUSB driver package is created once by the user with Zadig (libwdi). This project does not
  redistribute or create driver packages, and never removes a package implicitly.
* An elevated watcher (``windows/ps/Watch-RecoveryDevice.ps1``) binds that package to each *specific*
  ``PID_1281`` composite instance through ``iuh-driverctl install`` (one instance, ``DiInstallDevice``).
  There is no hardware-ID-wide fallback: without the native helper nothing is changed.
* Before every binding the watcher appends a journal entry with the driver that was bound before.
  :func:`rollback` undoes exactly the journaled bindings (``DiRollbackDriver`` for a present device,
  ``pnputil /remove-device`` otherwise, so Windows re-detects it with its default driver). Packages
  stay installed; removing one is a separate, explicit action (:func:`remove_packages`).
* No driver operation starts while an update holds the update lock.

The journal contains device instance IDs and stays on this computer; it is never included in reports.
"""
from __future__ import annotations

import ctypes
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ios_update_helper.core.paths import data_dir, driverctl, libusb_dll, powershell_dir
from ios_update_helper.core.session import UpdateLock
from ios_update_helper.devices.usb import redact_instance
from ios_update_helper.safety.guards import SafetyError

RECOVERY_HWID = "USB\\VID_05AC&PID_1281"


def journal_path() -> Path:
    return data_dir() / "driver-journal.jsonl"


def watcher_stop_file() -> Path:
    return data_dir() / "watcher.stop"


def watcher_log() -> Path:
    return data_dir() / "watcher.log"


@dataclass
class DriverPackage:
    published_name: str        # oemNN.inf
    provider: str | None
    inf_path: Path

    def to_dict(self) -> dict:
        return {"published_name": self.published_name, "provider": self.provider}


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _read_inf_header(path: Path) -> str:
    try:
        raw = path.read_bytes()[:16384]
    except OSError:
        return ""
    if raw.startswith(b"\xff\xfe"):
        return raw.decode("utf-16-le", "replace")
    return raw.decode("utf-8", "replace")


def find_winusb_packages(inf_dir: Path | None = None) -> list[DriverPackage]:
    """libwdi/Zadig WinUSB packages that target the Recovery Mode device. Reads %WINDIR%\\INF\\oem*.inf only."""
    inf_dir = inf_dir or Path(os.environ.get("WINDIR", r"C:\Windows")) / "INF"
    out = []
    for inf in sorted(inf_dir.glob("oem*.inf")):
        text = _read_inf_header(inf).lower()
        if "libwdi" not in text or "vid_05ac&pid_1281" not in text:
            continue
        provider = re.search(r"(?im)^\s*provider\s*=\s*\"?([^\"\r\n]+)", text)
        out.append(DriverPackage(inf.name, provider.group(1).strip() if provider else None, inf))
    return out


def read_journal(path: Path | None = None) -> list[dict]:
    path = path or journal_path()
    entries = []
    try:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip().lstrip("\ufeff")
            if line:
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except OSError:
        pass
    return entries


def pending_bindings(entries: list[dict]) -> list[str]:
    """Instances bound (or possibly bound) by the watcher and not successfully undone yet."""
    bound, undone = [], set()
    for e in entries:
        inst = e.get("instance")
        if not isinstance(inst, str):
            continue
        if e.get("action") == "bind" and e.get("state") in ("pending", "done") and inst not in bound:
            bound.append(inst)
        if e.get("action") == "undo" and e.get("state") == "done":
            undone.add(inst)
        if e.get("action") == "bind" and e.get("state") in ("pending", "done"):
            undone.discard(inst)   # bound again after an earlier undo
    return [i for i in bound if i not in undone]


def status(lock: UpdateLock | None = None) -> dict:
    """Read-only summary for the CLI, dashboard and report. Instance IDs are redacted."""
    entries = read_journal()
    lock = lock or UpdateLock()
    return {
        "admin": is_admin(),
        "native_helper": driverctl() is not None,
        "libusb": libusb_dll() is not None,
        "winusb_packages": [p.to_dict() for p in find_winusb_packages()],
        "bindings_to_undo": [redact_instance(i) for i in pending_bindings(entries)],
        "journal_entries": len(entries),
        "update_in_progress": lock.is_busy(),
        "usb_selective_suspend": selective_suspend(),
    }


def run_elevated(script: Path, args: list[str], wait: bool = True) -> int:
    """Start a PowerShell script elevated (UAC prompt). Returns the exit code when ``wait`` is True."""
    for a in args:
        if '"' in a:
            raise SafetyError("Invalid character in an argument for an elevated script.")
    params = f'-NoProfile -ExecutionPolicy Bypass -File "{script}" ' + " ".join(f'"{a}"' for a in args)

    class SHELLEXECUTEINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_ulong), ("fMask", ctypes.c_ulong), ("hwnd", ctypes.c_void_p),
                    ("lpVerb", ctypes.c_wchar_p), ("lpFile", ctypes.c_wchar_p), ("lpParameters", ctypes.c_wchar_p),
                    ("lpDirectory", ctypes.c_wchar_p), ("nShow", ctypes.c_int), ("hInstApp", ctypes.c_void_p),
                    ("lpIDList", ctypes.c_void_p), ("lpClass", ctypes.c_wchar_p), ("hkeyClass", ctypes.c_void_p),
                    ("dwHotKey", ctypes.c_ulong), ("hIcon", ctypes.c_void_p), ("hProcess", ctypes.c_void_p)]

    info = SHELLEXECUTEINFO(cbSize=ctypes.sizeof(SHELLEXECUTEINFO), fMask=0x40, lpVerb="runas",
                            lpFile="powershell.exe", lpParameters=params, nShow=0)
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        return 1223  # ERROR_CANCELLED: the user declined the UAC prompt
    if not wait:
        ctypes.windll.kernel32.CloseHandle(info.hProcess)
        return 0
    ctypes.windll.kernel32.WaitForSingleObject(info.hProcess, 0xFFFFFFFF)
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(info.hProcess, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(info.hProcess)
    return code.value


def _refuse_during_update(lock: UpdateLock | None) -> None:
    if (lock or UpdateLock()).is_busy():
        raise SafetyError("An update is in progress. Driver changes are blocked until it ends.")


def start_recovery_watcher(minutes: int = 90, lock: UpdateLock | None = None) -> tuple[bool, str]:
    """Start the elevated, event-driven watcher. The caller must have obtained user confirmation."""
    _refuse_during_update(lock)
    if driverctl() is None:
        return False, ("The native helper iuh-driverctl.exe is missing, so no driver can be changed safely. "
                       "Build it (scripts\\build\\build-native.cmd) or use the installer.")
    packages = find_winusb_packages()
    if not packages:
        return False, ("No WinUSB package for the Recovery Mode device was found. Put the device in Recovery Mode, "
                       "open Zadig, enable Options > List All Devices, untick 'Ignore Hubs or Composite Parents', "
                       "select 'Apple Mobile Device (Recovery Mode) (Composite Parent)' (USB ID 05AC 1281), "
                       "choose WinUSB and press Replace Driver once. See docs/getting-started/windows-drivers.md.")
    if len(packages) > 1:
        return False, ("More than one WinUSB package targets the Recovery Mode device ("
                       + ", ".join(p.published_name for p in packages) + "). Keep one and remove the others "
                       "explicitly with 'iuh drivers remove-package NAME' before starting the watcher.")
    stop = watcher_stop_file()
    stop.unlink(missing_ok=True)
    rc = run_elevated(powershell_dir() / "Watch-RecoveryDevice.ps1",
                      ["-InfPath", str(packages[0].inf_path), "-Minutes", str(int(minutes)), "-StopFile", str(stop),
                       "-LogFile", str(watcher_log()), "-Journal", str(journal_path())], wait=False)
    return rc == 0, "Watcher started." if rc == 0 else "The administrator request was declined. Nothing changed."


def stop_recovery_watcher() -> None:
    """Ask the watcher to stop (creates a stop file; changes no driver)."""
    watcher_stop_file().write_text("stop", encoding="utf-8")


def rollback(lock: UpdateLock | None = None) -> tuple[int, int]:
    """Undo every journaled binding. Returns (number of bindings, exit code). The caller confirms first."""
    _refuse_during_update(lock)
    todo = pending_bindings(read_journal())
    if not todo:
        return 0, 0
    stop_recovery_watcher()
    rc = run_elevated(powershell_dir() / "Restore-AppleDrivers.ps1", ["-Journal", str(journal_path())])
    return len(todo), rc


def remove_packages(names: list[str], lock: UpdateLock | None = None) -> int:
    """Explicitly remove named libwdi packages for 05AC:1281 (pnputil /delete-driver /uninstall)."""
    _refuse_during_update(lock)
    known = {p.published_name.lower() for p in find_winusb_packages()}
    bad = [n for n in names if n.lower() not in known or not re.fullmatch(r"oem\d+\.inf", n, re.I)]
    if bad:
        raise SafetyError("Not a WinUSB package for the Recovery Mode device: " + ", ".join(bad))
    return run_elevated(powershell_dir() / "Restore-AppleDrivers.ps1",
                        ["-Journal", str(journal_path()), "-RemovePackages", ",".join(names)])


def selective_suspend() -> dict:
    """Read the USB selective suspend setting of the active power plan (read-only)."""
    try:
        res = subprocess.run(["powercfg", "/q", "SCHEME_CURRENT", "2a737441-1930-4402-8d77-b2bebba308a3",
                              "48e6b7a6-50f5-4782-a5d4-53bb8f07e226"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return {"ac": None, "dc": None}
    ac = re.search(r"Current AC Power Setting Index:\s*0x([0-9a-f]+)", res.stdout)
    dc = re.search(r"Current DC Power Setting Index:\s*0x([0-9a-f]+)", res.stdout)
    return {"ac": int(ac.group(1), 16) if ac else None, "dc": int(dc.group(1), 16) if dc else None}
