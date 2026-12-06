# Building iOS Update Helper

Everything builds from a clean checkout on Windows 10/11 x64. Nothing is installed globally except the
tools listed below, and nothing is signed or published by the build scripts.

## Tools

| Tool | Version used for 0.2.0 | Install |
|---|---|---|
| Python | 3.13 (3.11+ supported) | python.org or `winget install Python.Python.3.13` |
| Node.js | 22.20 (22.13+ required for type stripping) | nodejs.org |
| Visual Studio 2022 Build Tools | MSVC v143, Windows SDK | "Desktop development with C++" workload |
| Inno Setup | 6.7.4 | [jrsoftware.org](https://jrsoftware.org/isdl.php). Check the installer's Authenticode signature (publisher *Pyrsys B.V.*) before running it: `Get-AuthenticodeSignature .\innosetup-6.7.4.exe` |

Project-specific dependencies are pinned and installed locally:

- **Python build tools** in a project virtual environment from
  [`requirements/build.lock`](../../requirements/build.lock) (PyInstaller 6.22.3 plus the runtime
  dependencies, every package pinned with SHA-256 hashes). The lock files are generated with pip-tools
  from `requirements/*.in`.
- **TypeScript** from [`package-lock.json`](../../package-lock.json) (TypeScript 5.9.3, exact version)
  with `npm ci`. It is used only for type checking; the dashboard is built with Node's built-in type
  stripping, so no bundler is involved.

## Steps

```powershell
# 1. Python environment (a short path avoids Windows MAX_PATH problems in deep checkouts)
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r requirements\build.lock
.venv\Scripts\python -m pip install --no-deps .

# 2. Dashboard
npm ci
npm run typecheck
npm run build

# 3. Tests and privacy scan
.venv\Scripts\python -m unittest discover -s tests -t .
.venv\Scripts\python scripts\development\privacy_scan.py

# 4. Everything for a release: native helper, PyInstaller folder, installer, portable ZIP, checksums
powershell -ExecutionPolicy Bypass -File scripts\build\build-release.ps1 -Python .venv\Scripts\python.exe
```

`build-release.ps1` stops at the first failing step. It produces, in `dist\`:

| File | What |
|---|---|
| `ios-update-helper\` | PyInstaller one-folder build (`iuh.exe`) |
| `ios-update-helper-0.2.0-setup-x64.exe` | Inno Setup installer (per user, six languages) |
| `ios-update-helper-0.2.0-portable-x64.zip` | Portable build; contains `portable.marker`, so data stays in `data\` next to `iuh.exe` |
| `SHA256SUMS.txt` | SHA-256 of the installer and the ZIP |

After the PyInstaller step the script runs a smoke test of the frozen build (`--version`, `status`,
`drivers status`, and a check that the bundled PowerShell scripts and dashboard files are present).

## Updating dependencies

```powershell
.venv\Scripts\python -m pip install pip-tools==7.7.0
.venv\Scripts\pip-compile --generate-hashes --strip-extras --allow-unsafe -o requirements\runtime.lock requirements\runtime.in
.venv\Scripts\pip-compile --generate-hashes --strip-extras --allow-unsafe -o requirements\build.lock requirements\build.in requirements\runtime.in
```

pymobiledevice3 is pinned to the version the reconnect fix was written for
(`PYMOBILEDEVICE3_TESTED` in `src/ios_update_helper/__init__.py`; `restore/reconnect.py` checks the structure it patches). Raise it only after testing the fix against the new version.

## Not part of the build

- Code signing. The installer, `iuh.exe` and `iuh-driverctl.exe` are unsigned; Windows SmartScreen will
  warn until they are signed.
- libusb, WinUSB driver packages, Apple software and firmware (see
  [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md)).

## GitHub Linguist

`src/ios_update_helper/web/static/` holds the built dashboard and is marked `linguist-generated` in
`.gitattributes`, so it is not counted twice next to `frontend/`. No other Linguist overrides are used.
