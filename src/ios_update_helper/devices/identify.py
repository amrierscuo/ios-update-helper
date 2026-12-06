"""Identify the one device an update is bound to.

An update plan stores the device's ECID (in memory only; it is never written to logs, reports or the
dashboard) together with its model. Right before the update starts, :func:`revalidate` identifies
the connected devices again and refuses to continue unless exactly the same device is the only
candidate, in a mode from which an update can start.
"""
from __future__ import annotations

import asyncio
import hashlib
from dataclasses import dataclass

from ios_update_helper.devices.usb import list_apple_devices
from ios_update_helper.safety.guards import SafetyError


@dataclass(frozen=True)
class DeviceTarget:
    mode: str                    # "normal" or "recovery"
    product_type: str | None     # e.g. iPhone14,7
    ecid: int | None = None      # private: never shown or stored
    product_version: str | None = None
    build_version: str | None = None

    @property
    def ref(self) -> str:
        """Short local reference that lets the user tell two devices apart without exposing the ECID."""
        if self.ecid is None:
            return "unknown"
        return hashlib.sha256(f"iuh:{self.ecid}".encode()).hexdigest()[:6]

    def public(self) -> dict:
        return {"mode": self.mode, "product_type": self.product_type, "product_version": self.product_version,
                "build_version": self.build_version, "ref": self.ref}


async def _normal_mode(timeout: float) -> list[DeviceTarget]:
    from pymobiledevice3 import usbmux
    from pymobiledevice3.lockdown import create_using_usbmux

    out = []
    for dev in await usbmux.list_devices():
        if dev.connection_type != "USB":
            continue
        try:
            ld = await asyncio.wait_for(create_using_usbmux(serial=dev.serial, autopair=False), timeout)
            values = ld.get_value()
            if asyncio.iscoroutine(values):
                values = await values
        except Exception:
            continue
        out.append(DeviceTarget("normal", values.get("ProductType"), values.get("UniqueChipID"),
                                values.get("ProductVersion"), values.get("BuildVersion")))
    return out


def _recovery_mode(timeout: float) -> DeviceTarget | None:
    from pymobiledevice3.irecv.client import IRecv

    try:
        irecv = IRecv(timeout=timeout, is_recovery=True)
    except Exception:
        return None
    try:
        return DeviceTarget("recovery", irecv.product_type, irecv.ecid)
    finally:
        try:
            irecv._close()
        except Exception:
            pass


def identify_all(timeout: float = 10.0) -> list[DeviceTarget]:
    """All devices that could be updated. Read-only. Requires WinUSB for devices in Recovery Mode."""
    usb = list_apple_devices()
    if any(d.mode == "restore" for d in usb):
        raise SafetyError("A device is in restore mode: an update is already running. Do not start another one.")
    if any(d.mode == "dfu" for d in usb):
        raise SafetyError("A device is in DFU mode. DFU restores are not supported.")
    found: list[DeviceTarget] = []
    try:
        found += asyncio.run(_normal_mode(timeout))
    except Exception:
        pass
    recovery_parents = [d for d in usb if d.mode == "recovery" and d.is_composite_parent]
    if len(recovery_parents) > 1:
        raise SafetyError("More than one device is in Recovery Mode. Connect only the device to update.")
    if recovery_parents:
        target = _recovery_mode(min(timeout, 5.0))
        if target is None:
            raise SafetyError("A device is in Recovery Mode but cannot be identified. Start the Recovery Mode "
                              "driver watcher first (iuh drivers prepare) so WinUSB is bound, then try again.")
        found.append(target)
    return found


def select_single(found: list[DeviceTarget]) -> DeviceTarget:
    if not found:
        raise SafetyError("No device found. Connect it with a data cable, unlock it and tap Trust.")
    if len(found) > 1:
        raise SafetyError("More than one device is connected. Disconnect every device except the one to update.")
    if found[0].ecid is None or not found[0].product_type:
        raise SafetyError("The device could not be identified reliably.")
    return found[0]


def revalidate(expected: DeviceTarget, found: list[DeviceTarget]) -> DeviceTarget:
    """Raise SafetyError unless ``found`` contains exactly the expected device and nothing else."""
    current = select_single(found)
    if current.ecid != expected.ecid:
        raise SafetyError("A different device is connected than the one this update was planned for.")
    if current.product_type != expected.product_type:
        raise SafetyError("The connected device model changed since the update was planned.")
    return current
