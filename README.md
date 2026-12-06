<p align="center"><img src="assets/logo.svg" width="72" alt=""></p>

# iOS Update Helper

English · [Italiano](docs/languages/it.md) · [Français](docs/languages/fr.md) · [Deutsch](docs/languages/de.md) · [Español](docs/languages/es.md) · [日本語](docs/languages/ja.md)

Diagnose failed iPhone/iPad updates on Windows and, when Apple Devices or iTunes cannot finish, run a
**data-preserving update** with [pymobiledevice3](https://github.com/doronz88/pymobiledevice3), with
live progress, Windows driver handling and an anonymized report.

> **Status: early (0.2.0).** The read-only diagnostics have been used on real devices. The integrated
> update, driver and backup paths are covered by unit and mocked-process tests but **have not yet been
> run against a real device** (see [compatibility](docs/compatibility.md)). An update can always fail.
> Make a complete backup first.

## Why this exists

A Windows user updating an iPhone with Apple Devices got error **1109** (`06B4.0000`) twice. The device
was stuck in Recovery Mode. The log showed that Apple Devices could not download the system image
decryption key (WKMS) after three HTTP timeouts. On the same PC and network, pymobiledevice3 fetched the
same key without problems and finished the update with all data intact, once two Windows-specific
problems were solved (WinUSB driver rebinding in Recovery Mode and a stale USB handle after iBEC).
That recovery was done with one-off manual scripts. This project turns the lessons into a tool that
others can use safely. The anonymized story is in
[docs/case-studies/error-1109-wkms.md](docs/case-studies/error-1109-wkms.md).

## What it does

| Area | Command | Changes anything? |
|---|---|---|
| Detect devices and USB mode (normal / recovery / restore / DFU) | `iuh devices` | no |
| Is an update running, are driver changes still in place | `iuh status` | no |
| Analyze Apple Devices / iTunes updater logs (1109, timeouts, TSS, USB, storage…) | `iuh diagnose` | no |
| Find and verify IPSW files (model match, update identity, CRC) | `iuh ipsw scan`, `iuh ipsw verify` | no |
| List builds for a model with signing hints | `iuh ipsw list MODEL` | no (network read) |
| Download a build from Apple and verify its checksum | `iuh ipsw download` | writes one file, asks first |
| List backups (metadata) / check a backup's structure and file list | `iuh backup`, `iuh backup-verify FOLDER` | no |
| Full backup into an empty folder you choose | `iuh backup-create FOLDER` | writes the backup, asks first |
| Check Apple update services (DNS, TCP, TLS with validation; TSS on port 80 as pymobiledevice3 uses it) | `iuh network` | no |
| Checks before an update (device, firmware, signing hint, network, drivers, lock) | `iuh preflight --ipsw FILE` | no |
| Follow a pymobiledevice3 restore log with real phases | `iuh monitor LOG --follow` | no |
| Recovery Mode WinUSB watcher, undo, package removal | `iuh drivers prepare / rollback / remove-package` | **yes**, after confirmation, administrator |
| Update without erasing, bound to one identified device | `iuh update --ipsw FILE --backup-confirmed` | **yes**, after typing `yes` |
| After the update: did the device boot the expected iOS | `iuh verify --expect-version X` | no |
| Anonymized report | `iuh report --out report.md` | writes one file |
| Local dashboard | `iuh dashboard` | same rules as above |

### Feature availability

| Feature | State |
|---|---|
| Guided backup to a folder you choose | available (`backup-create`); runs `pymobiledevice3 backup2 backup --full` |
| Backup integrity check | structure only: `Status.plist`, `Manifest.db` integrity check, presence of every listed file. File contents are **not** decrypted or compared. Encrypted backups: structure only |
| Firmware download | available from Apple hosts only, with the published SHA-256 checked before the file is used |
| TSS (signing) preflight | **hint only** from a public catalog. The real signing check happens when the update starts |
| Post-update verification | iOS version and build reported by the device, plus a manual checklist. User data is **not** verified automatically |
| Driver rollback | per-instance journal: each binding made by the watcher is undone with `DiRollbackDriver` or by removing the device so Windows re-detects it. Pre-existing driver packages are never removed automatically |
| Firmware install from DFU, erase/restore | **not available, by design** |

The dashboard screens are described in the [dashboard guide](docs/getting-started/dashboard.md).

## Safety model (short version)

- **Update mode only.** Restore arguments pass a strict allowlist (`--ipsw` local file, `--ecid`,
  `--verbose`); `--no-erase` is always added. Everything else, including `--erase`, `--dfu`,
  `--ipsw-dir`, `--tss` and URLs, is rejected in code. There is no erase path.
- **One operation at a time.** An exclusive cross-process lock covers updates, backups and driver
  changes, in the CLI, the dashboard and separate app instances.
- **Bound to one device.** Each update plan names one device by its ECID (kept in memory only, never
  written). Device identity, firmware, backup acknowledgement and lock state are checked again right
  before the update starts.
- **Nothing changes without an explicit confirmation** that states what will change and whether it can
  be undone. The dashboard uses single-use, expiring confirmation codes.
- **No DNS, hosts, firewall or proxy changes. TLS validation is never disabled.**
- **Drivers:** only Recovery Mode instances of `USB\VID_05AC&PID_1281` are touched, one instance at a
  time, with the original driver journaled first. No hardware-ID-wide forced install. No driver packages
  are redistributed.
- **Never retries automatically, never deletes backups.**
- **Unique session per update.** Each update writes to its own log, so an old `Status: 0` can never be
  read as a new success.
- **Privacy:** structured, field-aware redaction removes UDID, ECID, serial numbers, IMEI, device names,
  user names, tokens and key identifiers from journals, reports and the dashboard.

Details: [docs/safety/safety-model.md](docs/safety/safety-model.md).

## Quick start (Windows 10 1809+ / 11, x64)

**Installer:** run `ios-update-helper-0.2.0-setup-x64.exe` (per user, no administrator rights), then
open *iOS Update Helper dashboard* from the Start menu. A portable ZIP is also built; it keeps its data in
a `data` folder next to `iuh.exe`.

**From source:**

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install .
iuh devices
iuh diagnose
iuh dashboard
```

- Recovery Mode needs a one-time WinUSB setup with Zadig: [docs/getting-started/windows-drivers.md](docs/getting-started/windows-drivers.md).
- Step-by-step update guide: [docs/getting-started/update-walkthrough.md](docs/getting-started/update-walkthrough.md).
- Troubleshooting: [docs/troubleshooting/common-errors.md](docs/troubleshooting/common-errors.md).

## Repository layout

```
src/ios_update_helper/           Python core: diagnostics, restore runner, progress parser, safety, web server
src/ios_update_helper/windows/ps PowerShell module and elevated scripts for driver handling
native/driverctl/                C++ helper: per-instance driver install, PnP notifications (SetupAPI/CfgMgr32)
frontend/                        TypeScript dashboard (no framework, no bundler)
tests/                           unittest suites with hand-written, sanitized fixtures
docs/                            guides, safety model, case study, research notes, localized quick starts
installer/                       Inno Setup script and installer translations
scripts/build/                   PyInstaller spec and build scripts
requirements/                    pinned, hash-locked build and runtime dependencies
```

## Building

See [docs/development/building.md](docs/development/building.md). In short:

| Part | Command | Requires |
|---|---|---|
| Python package | `pip install .` | Python 3.11+ |
| Tests | `python -m unittest discover -s tests -t .` | – |
| Dashboard | `npm ci && npm run typecheck && npm run build` | Node 22.13+ (TypeScript pinned in `package-lock.json`) |
| Native helper | `scripts\build\build-native.cmd` | Visual Studio 2022 Build Tools (C++) |
| Installer, portable ZIP, checksums | `scripts\build\build-release.ps1` | PyInstaller (from `requirements/build.lock`), Inno Setup 6 |

## Credits

- [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) by doronz88 and contributors (GPL-3.0-or-later) does all the device communication.
- [protomi/apple-devices-windows-ipad-update-tmp-fix](https://github.com/protomi/apple-devices-windows-ipad-update-tmp-fix) first published the 1109 / `fcs-keys-pub-prod.cdn-apple.com` observation; its TLS explanation remains an unconfirmed hypothesis (see [research notes](docs/research/cfnetwork-tls-hypothesis.md)).
- [Zadig / libwdi](https://zadig.akeo.ie/) for WinUSB driver packages (not redistributed).
- [Inno Setup](https://jrsoftware.org/isinfo.php) for the Windows installer.

Not affiliated with or endorsed by Apple Inc. iPhone, iPad, iOS and iTunes are trademarks of Apple Inc.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
