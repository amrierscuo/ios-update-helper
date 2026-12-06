# Compatibility

Two different things are reported here and they must not be confused.

## 1. Devices recovered or updated in the original session

These results come from the session that led to this project. The iPhone 14 recovery used **one-off
manual scripts** (a driver polling loop and a pymobiledevice3 wrapper), **not** iOS Update Helper.

| Device | From → to | Path | Result |
|---|---|---|---|
| iPhone 14 (`iPhone14,7`) | iOS 26.0.1 → 27.2.1 | Apple Devices failed twice with 1109; then pymobiledevice3 11.70.0 `restore update` from Recovery Mode on Windows 11, with manual driver and reconnect scripts | Success, data kept (checked by hand) |
| iPhone SE (3rd generation) | → 27.2.1 | Apple Devices `1.1792.39682.0` on Windows 11 | Success (no WKMS key request in its log) |
| iPhone 11 | iOS 18.6.2 → 27.2.1 | Over the air, on the device | Success (not using any tool) |

## 2. iOS Update Helper itself (0.2.0)

| Feature | Tested how | Real device tested? |
|---|---|---|
| `devices`, `diagnose`, `ipsw scan/verify`, `backup`, `backup-verify`, `network`, `preflight`, `report`, `status` | unit tests with sanitized fixtures; read-only commands run on Windows 11 | read-only commands only |
| `update` (restore runner, lock, revalidation, progress parser) | unit tests with fake child processes | **no** |
| `drivers prepare` / `rollback` / `remove-package` | unit tests, PowerShell parse and import tests | **no** |
| `backup-create` | unit tests of the planning and guard logic | **no** |
| `ipsw list` / `ipsw download` | unit tests with a mocked catalog and download | **no** |
| `verify` (after an update) | unit tests | **no** |
| Dashboard | integration tests against the local HTTP server | not with a device attached |
| Windows installer and portable build | built and smoke-tested on Windows 11 x64 | n/a |

Software versions: Windows 11, Python 3.13, pymobiledevice3 11.70.0, Apple Devices `1.1792.39682.0`.

Please add your results through an issue (attach the output of `iuh report`, never raw logs).
