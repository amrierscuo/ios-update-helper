"""Device information through pymobiledevice3 (normal mode only). Read-only."""
from __future__ import annotations

import asyncio
import inspect
from dataclasses import dataclass


@dataclass
class DeviceInfo:
    product_type: str | None
    product_version: str | None
    build_version: str | None
    device_class: str | None
    total_capacity_bytes: int | None
    free_bytes: int | None

    def public(self) -> dict:
        """Fields that identify a model, never a specific device."""
        return self.__dict__.copy()


async def _await(x):
    return await x if inspect.isawaitable(x) else x


async def _read() -> DeviceInfo:
    from pymobiledevice3.lockdown import create_using_usbmux

    ld = await create_using_usbmux(autopair=False)
    values = await _await(ld.get_value())
    disk = {}
    try:
        disk = await _await(ld.get_value("com.apple.disk_usage")) or {}
    except Exception:
        pass
    return DeviceInfo(values.get("ProductType"), values.get("ProductVersion"), values.get("BuildVersion"),
                      values.get("DeviceClass"), disk.get("TotalDataCapacity"), disk.get("AmountDataAvailable"))


def read_device_info(timeout: float = 20.0) -> DeviceInfo | None:
    """Returns None when no trusted device is reachable in normal mode."""
    try:
        return asyncio.run(asyncio.wait_for(_read(), timeout))
    except Exception:
        return None
