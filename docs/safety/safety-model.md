# Safety model

The tool works on devices that hold irreplaceable data. These rules are enforced in code, not only
documented. Each rule names the module that enforces it and has tests in `tests/`.

## 1. No erase path

- `safety/guards.py: check_restore_args()` uses a strict **allowlist**. Accepted: `-i/--ipsw` (an existing
  local `.ipsw` file, never a URL), `--ecid` (hex or decimal), `-v/--verbose`, `--no-erase`. Exactly one
  `--ipsw` and one `--ecid` are required, duplicates are rejected, and `--no-erase` is always added.
  Everything else, including `--erase`, `--dfu`, `--variant`, `--manual`, `--ignore-fdr`, `--beta`,
  `--ipsw-dir` and `--tss`, raises `SafetyError`.
- The child process entry point (`restore/pmd3_entry.py`) checks the arguments again before calling
  pymobiledevice3, so a modified caller cannot bypass the check.
- An IPSW without an update (non-erase) build identity for the device model is refused.
- If an update fails, the tool never switches to erase mode and never retries on its own. It explains
  the state and stops.

## 2. One operation at a time, one device

- `core/session.py: UpdateLock` is an exclusive, cross-process file lock in the per-user data folder.
  Updates, backups, the driver watcher, driver rollback and package removal all need it, whether they
  start from the CLI, the dashboard or another instance of the program. `iuh status` reports it (exit
  code 10 while busy); the installer uses that to refuse upgrades and uninstalls during an update.
- `devices/identify.py` identifies the target. It refuses when a device is in restore or DFU mode or when
  more than one device is in Recovery Mode. The plan (`restore/runner.py: UpdatePlan`) is bound to that
  device's ECID, which stays in memory and is never written to logs, journals or reports (only a short
  hash, `ref`, is shown).
- Immediately before the child process starts, `revalidate_plan()` checks again that the same device is
  connected, that the firmware file has not changed (size and modification time) and still matches the
  model, that the backup was acknowledged and that the plan is less than one hour old.
- The dashboard holds at most one pending confirmation per kind of action and refuses new plans while
  an operation is running.

## 3. Truthful results

- Every update gets a new session (`core/session.py: new_session`) with its own log file, opened in
  exclusive-create mode, and a unique session marker. The progress parser reads only that log, so a
  `Status: 0` from an earlier attempt can never be read as success.
- Success requires exit code 0 **and** `Status: 0` in the session's own log.
- Phases are shown only when they appear in the log. A phase that was never observed is not marked as
  completed.
- The WKMS key request has explicit states: requested, HTTP completed, delivered, failed. An HTTP error
  status marks it as failed. After a successful restore, a request that was never confirmed as delivered
  is shown as "delivered (inferred)".
- Installing the update, the first boot and the user's own data check are reported separately.
  `iuh verify` checks the iOS version and build the device reports; it does not verify user data.

## 4. Explicit confirmation

Every action that changes the device or Windows is described as a `PlannedAction` (title, what changes,
whether it can be undone).

- CLI: the user must type `yes`.
- Dashboard: `/api/plan` returns a single-use code bound to that exact action that expires after five
  minutes; the browser sends it to `/api/confirm` only after the user ticked "I understand" and pressed
  Continue. Codes cannot be reused.

## 5. Least privilege

- The application and the installer run unelevated (per-user install).
- Administrator rights are requested (UAC) only for: starting the Recovery Mode driver watcher, undoing
  its driver changes and removing a WinUSB package.
- The native helper refuses to install a driver on anything but a `USB\VID_05AC&PID_1281\…` composite
  parent (never an `&MI_xx` interface, never `PID_12AC` restore mode or a normal-mode device).

## 6. Windows changes are journaled and reversible

- Before each binding, the watcher appends the instance's current driver (service and INF) to
  `%LOCALAPPDATA%\ios-update-helper\driver-journal.jsonl`, then records success or failure. Instance IDs
  in the journal stay local; they are redacted in every report and in the dashboard.
- `iuh drivers rollback` undoes exactly the journaled bindings, per instance (`DiRollbackDriver`, else
  `pnputil /remove-device`). Pre-existing driver packages are never removed; package removal is a
  separate, explicit command limited to WinUSB packages for `05AC:1281`.
- There is no hardware-ID-wide forced install (`UpdateDriverForPlugAndPlayDevices` with
  `INSTALLFLAG_FORCE`). Without the native helper the watcher refuses to start.
- The watcher stops on a stop file or after a time limit.
- USB selective suspend is only read, never changed.
- The uninstaller warns when journaled driver changes have not been undone (`iuh status` exit code 11).

## 7. Things the tool never does

- Modify DNS, the hosts file, firewall rules or proxy settings.
- Disable TLS certificate validation.
- Delete, move or modify backups. `backup-create` writes only into an empty folder the user chose;
  `backup-verify` opens `Manifest.db` read-only.
- Download firmware from anywhere but Apple's own hosts, or use a downloaded file before its published
  checksum has been verified.
- Redistribute Apple software, firmware or third-party driver packages.
- Upload logs or reports anywhere.

## 8. Privacy

- Structured, field-aware redaction (`reporting/sanitize.py: sanitize_obj`) replaces sensitive fields
  (ECID, UDID, serial number, device name, instance IDs, …) as whole values **before** serialization, then
  text rules catch identifiers inside free text: UDID, ECID (including `--ecid` arguments), serial
  numbers, IMEI/MEID, phone numbers, e-mail addresses, device names, user profile paths, the local user
  and computer name (common names such as `root` or `admin` are ignored), bearer and other tokens,
  nonces, key identifiers and binary blobs.
- Event journals, reports and dashboard responses all pass through it. A JSON report that still contains
  an identifier is not written.
- Raw Apple Devices, iTunes and pymobiledevice3 logs are never shared by the tool; commands that read
  them print a warning that they contain identifiers.
- `scripts/development/privacy_scan.py` runs in CI and fails on identifiers in the repository.

## 9. Dashboard exposure

- Binds to `127.0.0.1` only; rejects requests whose `Host` header is not the loopback address (DNS
  rebinding protection).
- A random session token is required on every API request. It is passed in the URL fragment, which
  browsers do not send to servers or in `Referer` headers, and removed from the address bar on load.
- Strict Content Security Policy, `X-Frame-Options: DENY`; no external resources.
- At most four live event streams with bounded queues; subscribers are removed when a stream closes.
- On Ctrl+C the dashboard waits for a running update to finish instead of abandoning it.

## Reporting a safety problem

See [SECURITY.md](../../SECURITY.md).
