# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/).

## [0.2.0] - unreleased

This release addresses an independent safety, privacy and build review of 0.1.0.

### Safety
- **Exclusive operation lock** (`core/session.py: UpdateLock`): one cross-process lock for updates,
  backups, the driver watcher, driver rollback and package removal, shared by the CLI, the dashboard and
  separate program instances. New `iuh status` command (exit codes 0 idle, 10 busy, 11 driver changes
  not undone).
- **Device-bound plans** (`devices/identify.py`, `restore/runner.py`): an update plan names exactly one
  device by ECID (in memory only). Refuses ambiguous situations (several devices in Recovery Mode, a
  device in restore or DFU mode).
- **Revalidation right before execution**: device identity, firmware file (size, mtime, version, model),
  backup acknowledgement, plan age (max. one hour) and the lock are checked again when the update starts.
- **Strict restore argument allowlist** (`safety/guards.py`): only `--ipsw` (local file), `--ecid`,
  `--verbose`, `--no-erase`; exactly one firmware and one ECID; duplicates and URLs rejected;
  `--ipsw-dir` and `--tss` added to the forbidden list. `--no-erase` is always added.
- **Transactional driver handling**: the watcher journals each instance's original driver (service and
  INF) before binding WinUSB and records the outcome. `iuh drivers rollback` undoes exactly the journaled
  bindings per instance (`DiRollbackDriver`, else `pnputil /remove-device`). Pre-existing driver packages
  are never removed; package removal is a separate explicit command limited to known WinUSB packages.
- **Removed the hardware-ID-wide PowerShell FORCE fallback.** Without the native helper the watcher
  refuses to start.
- Driver changes and new updates are refused while an update or backup is running.
- `restore/reconnect.py`: failures and timeouts while closing the stale USB handle are now raised instead
  of being ignored.
- **Unique session per update** (`core/session.py: new_session`): own log file (exclusive create), own
  event journal and a session marker, so an old `Status: 0` can never produce a false success. Success
  requires exit code 0 and `Status: 0` in the session's own log.
- The dashboard holds at most one pending confirmation per action kind and refuses plans while busy.
- `RAW_LOG_WARNING` printed by commands that read raw Apple/pymobiledevice3 logs.

### Privacy
- **Structured, field-aware redaction** (`reporting/sanitize.py: sanitize_obj`) before serialization:
  sensitive keys (ECID, UDID, serial number, device name, instance IDs, …) are replaced as whole values.
  Fixes: ECID leaking into JSONL event journals; letters-only tokens not redacted; device names not
  reliably anonymized; sanitizing serialized JSON corrupting it.
- New rules for `--ecid` arguments, letters-only bearer tokens and `password`/`secret`/`api_key` values.
- Local user name detection ignores common names such as `root` and `admin` and short names.
- JSON reports are checked again after redaction and refused if an identifier remains.
- Regression tests for each case (`tests/unit/test_sanitize.py`, `tests/unit/test_report.py`).

### Progress and dashboard
- WKMS key states: requested → HTTP completed → delivered, or failed (an HTTP error status, for example
  500, now marks it as failed). `restore/instrument.py` logs the URLAsset HTTP status and delivery without
  the URL.
- Phases that were not observed are no longer shown as completed.
- Installation success, first boot and the user's data check are reported separately.
- Event bus: `subscribe()` returns an unsubscribe function; subscriber errors are isolated.
- Dashboard: bounded per-client queues (500 events), at most four live streams, unsubscribe on
  disconnect, `X-Frame-Options: DENY`, waits for a running update on Ctrl+C, shows when an operation is
  running and disables driver and update buttons meanwhile, "Undo driver changes" instead of
  "Restore Apple drivers".

### New features
- `iuh backup-create FOLDER`: full backup through pymobiledevice3 into an empty folder the user chose,
  with a free-space check, under the lock.
- `iuh backup-verify FOLDER`: `Status.plist`, read-only `Manifest.db` integrity check, presence of every
  listed file. Contents are not decrypted (documented).
- `iuh ipsw list MODEL` and `iuh ipsw download`: builds from a public catalog with signing hints;
  downloads only from Apple hosts over verified HTTPS and keeps the file only if its published SHA-256
  matches.
- `iuh preflight`: device, firmware, signing hint, network, native helper, libusb, WinUSB package, lock.
- `iuh verify --expect-version/--expect-build`: post-update check of what the device reports, plus a
  manual checklist.
- libusb-1.0 detection (`IUH_LIBUSB`, next to `iuh.exe`, data folder, `PATH`); the restore child puts the
  found folder on `PATH`. libusb is not redistributed.
- Portable mode: a `portable.marker` next to `iuh.exe` keeps all state in `data\` beside it.

### Fixed
- `iuh network` checked `gs.apple.com` with TLS on port 443, which always failed validation (its chain
  ends at the Apple Root CA, absent from public trust stores) and is not the path pymobiledevice3 uses.
  It now checks TCP on port 80, where pymobiledevice3 sends TSS requests. Certificate validation stays on
  for every HTTPS host.
- Hints pointed to a non-existent `iuh backup verify` command; the command is `iuh backup-verify`.
- `build-native.cmd` no longer breaks on the parentheses of `Program Files (x86)` when locating Visual Studio.

### Build and packaging
- `.gitignore` no longer hides `scripts/build/` (the rule is now `/build/`).
- Bundled resources moved into the package (`ios_update_helper/windows/ps`, `bin`, `web/static`) and
  located through `core/paths.py`, the same way in a checkout, after `pip install` and in the PyInstaller
  build.
- Hash-locked dependencies: `requirements/runtime.lock`, `requirements/build.lock` (pip-tools);
  TypeScript pinned to 5.9.3 in `package-lock.json`; CI uses `npm ci` and checks the built dashboard is
  up to date.
- **Installer** (Inno Setup 6): full / compact / custom installation with components (program, Recovery
  Mode driver helper, quick-start guides); prerequisite page (Windows version and architecture,
  PowerShell 5.1, Apple USB driver, disk space notes); Windows 10 1809+ x64 only; Start menu and optional
  desktop shortcuts; upgrade detection with downgrade warning; refuses to upgrade or uninstall while an
  update is running; warns before uninstalling with driver changes not undone; optional read-only driver
  diagnostics; setup and uninstall logging; keeps user data, firmware files and backups on uninstall;
  English, Italian, French, German, Spanish and Japanese.
- `build-release.ps1`: native helper, dashboard, tests, privacy scan, PyInstaller, smoke test of the
  frozen build, installer, portable ZIP and `SHA256SUMS.txt`.
- `docs/development/building.md` and `THIRD_PARTY_NOTICES.md`.

### Documentation
- Localized quick-start guides (Italiano, Français, Deutsch, Español, 日本語) with a language bar in the
  README. Source code, technical documentation and logs stay in English.
- Compatibility page separates the original manual recovery from testing of this application.
- Case study figures corrected: approximately 1.99 GB free before the attempt; 65.31 GB backup
  (approximately 60.9 GiB). The CFNetwork/TLS 1.3 explanation stays an unconfirmed hypothesis.
- Safety model, driver guide and update walkthrough updated; feature availability table in the README.

## [0.1.0] - not released
### Added
- CLI `ios-update-helper` / `iuh`: devices, diagnose, monitor, ipsw, backup, network, drivers, update, report, dashboard.
- Diagnostics engine for Apple Devices / iTunes updater logs.
- pymobiledevice3 restore log parser with monotonic phases and real percentages only.
- Version-checked reconnect fix for Recovery Mode on Windows.
- Native helper `iuh-driverctl` (list, watch, per-instance install, rollback).
- PowerShell module and elevated scripts for the Recovery Mode watcher and rollback.
- Local dashboard (TypeScript), anonymizing sanitizer, privacy scanner, unit and integration tests.
