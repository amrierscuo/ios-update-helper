"""Locations of bundled resources and of per-user state.

The same relative layout is used in a source checkout, after ``pip install`` and inside a PyInstaller
build, so callers never guess paths relative to the repository:

* ``ios_update_helper/windows/ps``  PowerShell module and elevated scripts
* ``ios_update_helper/bin``         native helper ``iuh-driverctl.exe`` (built separately)
* ``ios_update_helper/web/static``  dashboard files
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

PACKAGE_DIR = Path(os.path.abspath(__file__)).parents[1]


def package_dir() -> Path:
    frozen_root = getattr(sys, "_MEIPASS", None)
    if getattr(sys, "frozen", False) and frozen_root:
        return Path(frozen_root) / "ios_update_helper"
    return PACKAGE_DIR


def resource(*parts: str) -> Path:
    return package_dir().joinpath(*parts)


def powershell_dir() -> Path:
    return resource("windows", "ps")


def driverctl() -> Path | None:
    override = os.environ.get("IUH_DRIVERCTL")
    if override and Path(override).is_file():
        return Path(override)
    p = resource("bin", "iuh-driverctl.exe")
    return p if p.is_file() else None


LIBUSB_DLL = "libusb-1.0.dll"


def libusb_dll() -> Path | None:
    """libusb-1.0, which pymobiledevice3 needs to talk to a device in Recovery Mode.

    It is not bundled (see THIRD_PARTY_NOTICES.md). Looked up in this order: ``IUH_LIBUSB`` (a file),
    next to ``iuh.exe`` in a frozen build, the ``libusb`` folder in the data folder, then ``PATH``.
    """
    import ctypes.util

    override = os.environ.get("IUH_LIBUSB")
    if override and Path(override).is_file():
        return Path(override)
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(os.path.abspath(sys.executable)).parent / LIBUSB_DLL)
    candidates.append(data_dir() / "libusb" / LIBUSB_DLL)
    for c in candidates:
        if c.is_file():
            return c
    found = ctypes.util.find_library(LIBUSB_DLL) if os.name == "nt" else ctypes.util.find_library("usb-1.0")
    return Path(found) if found else None


def expose_libusb() -> Path | None:
    """Puts the folder of a found libusb first on PATH so pymobiledevice3's loader finds it."""
    dll = libusb_dll()
    if dll is not None:
        folder = str(dll.parent)
        entries = os.environ.get("PATH", "").split(os.pathsep)
        if folder not in entries:
            os.environ["PATH"] = os.pathsep.join([folder, *entries])
    return dll


def static_dir() -> Path:
    return resource("web", "static")


PORTABLE_MARKER = "portable.marker"


def portable_root() -> Path | None:
    """The folder of a portable build: a frozen build with ``portable.marker`` next to ``iuh.exe``."""
    if not getattr(sys, "frozen", False):
        return None
    exe_dir = Path(os.path.abspath(sys.executable)).parent
    return exe_dir if (exe_dir / PORTABLE_MARKER).is_file() else None


def data_dir() -> Path:
    """Per-user state: driver journal, update sessions. Never inside the installation folder.

    The installed build uses the ios-update-helper folder in %LOCALAPPDATA%, which the uninstaller keeps.
    The portable build keeps its state in a ``data`` folder next to ``iuh.exe``.
    """
    override = os.environ.get("IUH_DATA_DIR")
    portable = portable_root()
    if override:
        d = Path(override) / "ios-update-helper"
    elif portable is not None:
        d = portable / "data"
    else:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
        d = Path(base) / "ios-update-helper"
    d.mkdir(parents=True, exist_ok=True)
    return d


def sessions_dir() -> Path:
    d = data_dir() / "sessions"
    d.mkdir(parents=True, exist_ok=True)
    return d
