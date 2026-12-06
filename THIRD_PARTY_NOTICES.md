# Third-party notices

iOS Update Helper is licensed under GPL-3.0-or-later (see [LICENSE](LICENSE)).

## Included in the Windows builds

The installer and the portable ZIP contain a Python runtime and the Python packages pinned in
[`requirements/runtime.lock`](requirements/runtime.lock), bundled with PyInstaller. Each package keeps its
own license; their license files are included in the build where the package ships them. The main ones:

| Component | License |
|---|---|
| Python | PSF-2.0 |
| [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) and its `pmd-*`, `ipsw-parser`, `pyiosbackup`, `opack2`, `pygnuutils`, `pytun-pmd3` dependencies | GPL-3.0-or-later |
| pylzss | LGPL-3.0-only |
| cryptography | Apache-2.0 OR BSD-3-Clause |
| requests, aiofiles, opentelemetry-api, python-pcapng, tzdata | Apache-2.0 |
| certifi | MPL-2.0 |
| av (PyAV, with bundled FFmpeg libraries) | BSD-3-Clause; FFmpeg under LGPL-2.1-or-later or GPL (see the license files shipped with the package), compatible with this project's GPL-3.0-or-later |
| pywin32 | PSF |
| Other dependencies (fastapi, starlette, uvicorn, pydantic, typer, rich, click, construct, pillow, psutil, …) | MIT, BSD, ISC or PSF style |
| PyInstaller bootloader | GPL-2.0-or-later with the PyInstaller bootloader exception |

The native helper `iuh-driverctl.exe` is built from [`native/driverctl`](native/driverctl) in this
repository (GPL-3.0-or-later) and links only to Windows system libraries.

The installer is built with [Inno Setup](https://jrsoftware.org/isinfo.php) (Inno Setup License). Its
translations come from the Inno Setup distribution; the installer-specific messages in
[`installer/languages`](installer/languages) are part of this project.

## Not included

These are needed in some situations but are **not** redistributed. The user obtains them from the
original source:

| Component | Why it is not included | Where to get it |
|---|---|---|
| Apple Devices app / iTunes (Apple USB drivers, usbmuxd service) | Apple proprietary software | Microsoft Store or Apple |
| iOS firmware (IPSW) | Apple proprietary; downloaded by the user from Apple's servers (`iuh ipsw download` fetches it directly from Apple and verifies the checksum) | Apple |
| WinUSB driver package for Recovery Mode | Generated per machine by Zadig/libwdi | [zadig.akeo.ie](https://zadig.akeo.ie/) |
| libusb-1.0 (`libusb-1.0.dll`) | LGPL-2.1; kept out of the builds so users take the official binary | [libusb.info](https://libusb.info) |

## Trademarks

Not affiliated with or endorsed by Apple Inc. iPhone, iPad, iOS, iTunes and Apple Devices are trademarks
of Apple Inc.
