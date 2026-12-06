"""Read-only enumeration of Apple USB devices on Windows and their current mode."""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

APPLE_VID = "05AC"

# Product IDs that matter for updates. Normal-mode PIDs vary by model (0x12A8 is the common one).
MODES = {
    "1227": "dfu",
    "1281": "recovery",
    "12AC": "restore",   # update/restore OS running (restored), reached via Apple usbmux
    "12A8": "normal",
    "12AB": "normal",
    "12A0": "normal",
    "12AA": "normal",
}


@dataclass
class UsbDevice:
    instance_id: str
    pid: str
    mode: str
    service: str | None        # bound driver service, e.g. usbccgp, WinUSB, usbaapl64
    status: str | None
    name: str | None
    is_composite_parent: bool  # the device node itself, not an ``MI_xx`` interface

    def to_dict(self) -> dict:
        d = self.__dict__.copy()
        d["instance_id"] = redact_instance(self.instance_id)
        return d


_IID = re.compile(r"^USB\\VID_05AC&PID_([0-9A-F]{4})(&MI_[0-9A-F]{2})?\\(.+)$", re.I)


def redact_instance(instance_id: str) -> str:
    """Instance IDs end with a serial or ECID-derived string; keep only the stable prefix."""
    m = _IID.match(instance_id)
    return f"USB\\VID_05AC&PID_{m.group(1).upper()}{m.group(2) or ''}\\<redacted>" if m else "<redacted>"


def _parse(records: list[dict]) -> list[UsbDevice]:
    out = []
    for r in records:
        iid = r.get("InstanceId") or r.get("instance_id") or ""
        m = _IID.match(iid)
        if not m:
            continue
        pid = m.group(1).upper()
        out.append(UsbDevice(iid, pid, MODES.get(pid, "unknown"), r.get("Service") or r.get("service"),
                             r.get("Status") or r.get("status"), r.get("FriendlyName") or r.get("name"),
                             m.group(2) is None))
    return out


def driverctl_path() -> Path | None:
    from ios_update_helper.core.paths import driverctl

    return driverctl()


def list_apple_devices() -> list[UsbDevice]:
    exe = driverctl_path()
    if exe:
        res = subprocess.run([str(exe), "list"], capture_output=True, text=True, timeout=20)
        if res.returncode == 0:
            return _parse(json.loads(res.stdout or "[]"))
    ps = (
        "Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | "
        "Where-Object { $_.InstanceId -like 'USB\\VID_05AC*' } | ForEach-Object { "
        "[pscustomobject]@{InstanceId=$_.InstanceId; Status=$_.Status.ToString(); FriendlyName=$_.FriendlyName; "
        "Service=(Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_Service "
        "-ErrorAction SilentlyContinue).Data } } | ConvertTo-Json -Compress"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                         capture_output=True, text=True, timeout=60)
    data = json.loads(res.stdout) if res.stdout.strip() else []
    return _parse(data if isinstance(data, list) else [data])


def summarize(devices: list[UsbDevice]) -> str:
    parents = [d for d in devices if d.is_composite_parent]
    if not parents:
        return "No Apple device connected."
    modes = sorted({d.mode for d in parents})
    return "Apple device connected in " + ", ".join(modes) + " mode."
