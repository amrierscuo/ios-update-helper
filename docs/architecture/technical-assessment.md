# Technical assessment

This document reviews the ad-hoc scripts that were used to recover a real
iPhone update on Windows and explains how they were generalized into
iOS Update Helper. All device identifiers, user names and paths from the
original session have been removed.

## 1. What the original scripts did

| Original script | What it did | Problems found | Where it lives now |
| --- | --- | --- | --- |
| `winusb_auto.ps1` | Elevated loop. Every 0.7 s it looked for `USB\VID_05AC&PID_1281\*` and, when the service was not `WinUSB`, called `UpdateDriverForPlugAndPlayDevices(hwid, inf, INSTALLFLAG_FORCE)`. Stopped after 60 minutes. | Polling. `UpdateDriverForPlugAndPlayDevices` with `INSTALLFLAG_FORCE` updates **every** present device matching the hardware ID, not one instance. No state, no rollback. Ran for a fixed time instead of following the restore. | `native/driverctl` (`install` targets one device instance with `DiInstallDevice`; `watch` uses `CM_Register_Notification`), `src/ios_update_helper/windows/ps/IosUpdateHelper.Drivers.psm1` (per-instance binding, journal written before each change, no hardware-ID fallback), `src/ios_update_helper/windows/drivers.py` (journal reader, rollback). |
| `pmd3_lento.py` | Wrapper around `pymobiledevice3`: before reconnecting to the device after iBEC, closed the old libusb handle (with a time limit) and waited 8 s for Windows to rebind WinUSB. | Hard-coded delay, Italian log text, patched the library at import time without a version check. | `src/ios_update_helper/restore/reconnect.py` (version-checked, configurable, logs in English) and `restore/pmd3_entry.py`. |
| `monitor_pmd3.py` | Local page on port 8766 with 7 progress bars derived from keywords in the pymobiledevice3 log tail. Percentages were partly invented (50 % when unknown). | Keyword matching mixed with HTML, fake percentages, polled PowerShell for USB state every 10 s. | `restore/progress.py` (pure parser producing structured events, real percentages only), `core/tail.py` (incremental reader), `web/server.py` + `frontend/` (dashboard). |
| `monitor_backup.py` | Progress page for Apple Devices backups; rescanned the whole backup folder. | High CPU because of full rescans. | `backup/manifest.py` reads `Status.plist` / `Info.plist` only. |
| `diagnosi_errore_1109.md` | Manual root-cause analysis of error 1109. | Manual. | `diagnostics/apple_devices.py` reproduces the analysis automatically; the write-up became `docs/case-studies/error-1109-wkms.md`. |

## 2. Facts that shaped the design

Confirmed during the original recovery:

1. Apple Devices `1.1792.39682.0` with `CFNetwork.dll 520.59.0.1` failed twice with
   `1109 (06B4.0000)`. Its log shows three HTTP timeouts (`-1001`,
   `httpResponseHeader is NULL`), then `Error retrieving WKMS decryption key`,
   and only afterwards the USB sockets closing.
2. On the same computer, phone, cable and network, pymobiledevice3 received the
   same `URLAsset` request (`wkms-public.apple.com/fcs-keys/...`), downloaded it
   with Python `requests`/OpenSSL and the update completed (`Status: 0`).
3. In Recovery Mode the phone appears as `VID_05AC&PID_1281` and changes identity
   (iBoot → iBEC) during the restore. Each time it re-enumerates, Windows binds
   the inbox `usbccgp` driver again, so libusb (used by pymobiledevice3 in
   Recovery Mode) cannot open it until WinUSB is re-applied.
4. In Restore (update) mode the phone appears as `PID_12AC` and is reached via
   Apple's usbmux; this device must not be touched by the recovery driver helper.
5. Without closing the stale handle, pymobiledevice3 waited forever for the
   device after sending iBEC.

Not confirmed:

- The exact network mechanism behind the CFNetwork timeouts (a TLS 1.3 session
  ticket handling problem has been proposed publicly but was not reproduced).

## 3. Design decisions

- **Python core**: pymobiledevice3 is Python (GPL-3.0-or-later). The project is
  therefore GPL-3.0-or-later as well.
- **Update-only**: the restore module always passes `--no-erase` and rejects
  `--erase`, `--variant` and DFU restores. There is no code path that erases.
- **Native C++ only where it matters**: per-instance driver installation and
  Plug and Play notifications need SetupAPI / CfgMgr32. Calling them from a
  small native tool is more precise than PowerShell plus
  `UpdateDriverForPlugAndPlayDevices`.
- **PowerShell for administration glue**: listing and removing driver packages
  (`pnputil`), elevation, rollback.
- **TypeScript frontend** without a bundler. The build uses Node's built-in
  `module.stripTypeScriptTypes`; CI also type-checks with `tsc`.
- **Structured events**: everything the dashboard shows comes from JSON events
  produced by parsers, so tests can replay sanitized fixtures.
- **Least privilege**: the app runs unelevated. Only `driverctl install`,
  `driverctl rollback` and package removal request elevation, after explicit
  confirmation.
- **localhost only**: the dashboard binds `127.0.0.1`; state-changing endpoints
  need a per-session token that is only shown in the local console/window.

## 4. Gaps that remain (see ROADMAP.md)

- No redistributable WinUSB driver package: the user installs the WinUSB
  package once with Zadig; the tool detects it, applies it to the right
  instance and removes it afterwards.
- PyInstaller and Inno Setup builds are scripted but were not executed in the
  first development environment.
- Tested on one iPhone 14 (Recovery + update) and one iPhone SE (3rd gen.)
  only.
