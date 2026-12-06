"""Command line interface.

Read-only commands run without questions. Anything that changes the device or Windows shows what will
happen and asks the user to type ``yes``; updates, backups and driver changes are mutually exclusive
through the update lock.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from ios_update_helper import __version__
from ios_update_helper.core.events import Event, EventBus, Level
from ios_update_helper.reporting.sanitize import sanitize, sanitize_obj
from ios_update_helper.safety.guards import SafetyError, ask_cli

RAW_LOG_WARNING = ("Note: raw Apple Devices, iTunes and pymobiledevice3 logs contain your device's serial number, "
                   "UDID and ECID. Never share them; share the anonymized report instead (iuh report).")


def _print_event(e: Event) -> None:
    stamp = e.source_time or time.strftime("%H:%M:%S", time.localtime(e.timestamp))
    phase = f"[{e.phase.label}] " if e.phase and e.kind != "phase" else ""
    pct = f" ({e.percent:.0f}%)" if e.percent is not None and e.kind != "progress" else ""
    mark = {Level.INFO: " ", Level.WARNING: "!", Level.ERROR: "x"}[e.level]
    print(f"{mark} {stamp} {phase}{sanitize(e.message)}{pct}", flush=True)


def _dump(obj) -> None:
    print(json.dumps(sanitize_obj(obj), indent=2, ensure_ascii=False, default=str))


# ---------------------------------------------------------------- read-only commands

def cmd_devices(args) -> int:
    from ios_update_helper.devices.identify import identify_all
    from ios_update_helper.devices.usb import list_apple_devices, summarize

    devs = list_apple_devices()
    print(summarize(devs))
    try:
        found = identify_all()
    except SafetyError as exc:
        print(exc)
        return 1
    for t in found:
        d = t.public()
        print(f"- {d['mode']}: {d['product_type']} iOS {d['product_version'] or '?'} ({d['build_version'] or '?'}), "
              f"ref {d['ref']}")
    if not devs and not found:
        print("No Apple device found. Connect it with a data cable, unlock it and tap Trust.")
    return 0


def cmd_diagnose(args) -> int:
    from ios_update_helper.diagnostics.apple_devices import analyze_file, find_logs
    from ios_update_helper.reporting.report import ReportData, attempt_to_dict, to_markdown

    logs = [Path(p) for p in args.logs] or find_logs()
    if not logs:
        print("No Apple Devices / iTunes updater logs found. Pass a log file path.")
        return 1
    attempts = [a for log in logs for a in analyze_file(log) if a.findings or a.finished_status is not None]
    if args.json:
        _dump([attempt_to_dict(a) for a in attempts])
    else:
        print(to_markdown(ReportData(attempts=[attempt_to_dict(a) for a in attempts[-args.last:]])))
        print(RAW_LOG_WARNING)
    return 0 if attempts and attempts[-1].succeeded else 2


def cmd_monitor(args) -> int:
    from ios_update_helper.core.tail import LogTail
    from ios_update_helper.restore.progress import RestoreLogParser

    parser = RestoreLogParser()
    tail = LogTail(Path(args.log), from_end=False)
    while True:
        for e in parser.feed_many(tail.read_new_lines()):
            _print_event(e)
        if not args.follow or parser.state.final_status is not None:
            break
        time.sleep(1.0)
    s = parser.state
    print(f"\nLast phase: {s.phase.label if s.phase else '-'}; WKMS key: {s.wkms or 'not requested'}; "
          f"final status: {s.final_status if s.final_status is not None else 'not reported'}")
    return 0 if s.finished_ok else 1


def cmd_ipsw(args) -> int:
    from ios_update_helper.firmware import catalog
    from ios_update_helper.firmware.ipsw import inspect_ipsw, scan, verify

    if args.ipsw_cmd == "verify":
        info = inspect_ipsw(Path(args.file))
        _dump(info.to_dict())
        ok, msg = verify(Path(args.file), args.sha1)
        print(msg)
        return 0 if ok else 1
    if args.ipsw_cmd == "list":
        builds = catalog.list_builds(args.model)
        for b in builds[: args.limit]:
            print(f"iOS {b.version} ({b.build}) {'signed' if b.signed else 'not signed'} (hint from ipsw.me), "
                  f"{(b.size or 0) / 1024**3:.1f} GiB")
        print("Signing status is a hint only: Apple's signing server decides during the update.")
        return 0
    if args.ipsw_cmd == "download":
        builds = [b for b in catalog.list_builds(args.model) if b.version == args.version]
        if not builds:
            print("That version is not listed for this model.")
            return 1
        b = builds[0]
        if not b.signed:
            print("Warning: this build is not signed according to ipsw.me; it is probably not installable.")
        from ios_update_helper.safety.guards import ActionKind, PlannedAction

        action = PlannedAction(ActionKind.COMPUTER_CHANGE, f"Download {b.file_name} ({(b.size or 0) / 1024**3:.1f} GiB)",
                               f"From Apple's servers into {args.dir}. The file is verified against its published "
                               "checksum and deleted if it does not match.", reversible=True)
        if not ask_cli(action):
            print("Cancelled.")
            return 1

        def progress(done, total):
            if total:
                print(f"\r{done / total * 100:5.1f}%", end="", flush=True)

        path = catalog.download(b, Path(args.dir), progress)
        print(f"\nDownloaded and verified: {path.name}")
        return 0
    found = scan([Path(d) for d in args.dirs] or None)
    for f in found:
        d = f.to_dict()
        print(f"{d['file']}: iOS {d['product_version']} ({d['build_version']}) "
              f"for {', '.join(d['supported_product_types'])}" + (f"  ERROR {d['error']}" if d["error"] else ""))
    if not found:
        print("No .ipsw files found.")
    return 0


def cmd_backup(args) -> int:
    from ios_update_helper.backup.manifest import LIMITATIONS, find_backups, summarize, verify_backup

    sub = args.backup_cmd or "list"
    if sub == "verify":
        check = verify_backup(Path(args.folder))
        _dump(check.to_dict())
        print("Backup structure OK." if check.ok else "The backup has problems: do not rely on it.")
        return 0 if check.ok else 1
    if sub == "create":
        from ios_update_helper.backup.create import plan_action, run_backup
        from ios_update_helper.devices.info import read_device_info

        info = read_device_info()
        if info is None:
            print("No trusted device in normal mode. Unlock it, tap Trust and try again.")
            return 1
        needed = (info.total_capacity_bytes - info.free_bytes) if info.total_capacity_bytes and info.free_bytes else None
        if not ask_cli(plan_action(Path(args.folder))):
            print("Cancelled.")
            return 1
        try:
            rc, session = run_backup(Path(args.folder), needed)
        except SafetyError as exc:
            print(exc)
            return 1
        print(f"Backup finished with exit code {rc}. Log: {session.log_file}")
        if rc == 0:
            check = verify_backup(Path(args.folder))
            print("Verification: " + ("OK" if check.ok else "problems found: " + " ".join(check.notes)))
            return 0 if check.ok else 1
        return rc
    items = [summarize(Path(p), measure_size=True) for p in args.folders] if args.folders else find_backups()
    for b in items:
        d = b.to_dict()
        size = f", {d['size_bytes'] / 1024**3:.1f} GiB" if d["size_bytes"] else ""
        print(f"{d['product_type']} iOS {d['product_version']}, {d['last_backup']}: "
              f"{'finished' if d['complete'] else 'NOT finished'}, "
              f"{'encrypted' if d['encrypted'] else 'not encrypted'}{size}")
    if not items:
        print("No backups found in the default locations. Pass a backup folder to check it.")
    print("\nUse 'iuh backup-verify FOLDER' to check a backup's file list.\n" + LIMITATIONS)
    return 0


def cmd_network(args) -> int:
    from ios_update_helper.network.checks import check_all, detect_proxy

    bad = 0
    for c in check_all(args.timeout):
        status = "ok" if c.ok else c.error
        bad += not c.ok
        tls = c.tls_version or (f"port {c.port}" if c.ok else '')
        timing = f"tcp {c.tcp_ms} ms" + (f", tls {c.tls_ms} ms" if c.tls_ms is not None else '')
        print(f"{c.host:35} {status:12} {tls:12} {timing}")
    if detect_proxy().get("enabled"):
        print("A system proxy is enabled. Apple Devices uses the system proxy; pymobiledevice3 may not.")
    print("No settings were changed.")
    return 1 if bad else 0


def cmd_preflight(args) -> int:
    """Read-only checks before an update: device, firmware, signing hint, backup, network, drivers, lock."""
    from ios_update_helper.core.session import UpdateLock
    from ios_update_helper.devices.identify import identify_all, select_single
    from ios_update_helper.firmware import catalog
    from ios_update_helper.firmware.ipsw import inspect_ipsw
    from ios_update_helper.network.checks import check_all
    from ios_update_helper.windows import drivers

    results: list[tuple[str, bool | None, str]] = []
    try:
        dev = select_single(identify_all())
        results.append(("device", True, f"{dev.product_type} in {dev.mode} mode (ref {dev.ref})"))
    except SafetyError as exc:
        dev = None
        results.append(("device", False, str(exc)))
    ipsw = inspect_ipsw(Path(args.ipsw)) if args.ipsw else None
    if ipsw:
        ok = not ipsw.error and ipsw.has_update_identity and (dev is None or ipsw.supports(dev.product_type))
        results.append(("firmware", ok, ipsw.error or f"iOS {ipsw.product_version} ({ipsw.build_version})"))
        if dev and not ipsw.error:
            try:
                hint = catalog.signing_hint(dev.product_type, ipsw.product_version, ipsw.build_version)
                results.append(("signing (hint)", hint, {True: "listed as signed", False: "listed as NOT signed",
                                                         None: "unknown"}[hint]))
            except Exception as exc:
                results.append(("signing (hint)", None, f"lookup failed: {exc.__class__.__name__}"))
    results.append(("network", all(c.ok for c in check_all()), "Apple signing, key and download hosts"))
    if sys.platform == "win32":
        st = drivers.status()
        results.append(("native helper", st["native_helper"], "iuh-driverctl.exe"))
        recovery = bool(dev and dev.mode == "recovery")
        results.append(("libusb-1.0.dll", st["libusb"] if recovery else (st["libusb"] or None),
                        "needed in Recovery Mode; see docs/getting-started/windows-drivers.md"))
        results.append(("WinUSB package", len(st["winusb_packages"]) == 1 if dev and dev.mode == "recovery" else None,
                        f"{len(st['winusb_packages'])} package(s) for 05AC:1281"))
    results.append(("no update running", not UpdateLock().is_busy(), "update lock"))
    for name, ok, detail in results:
        print(f"[{'ok' if ok else '--' if ok is None else 'NO'}] {name}: {sanitize(str(detail))}")
    print("TSS authorization itself happens during the update; this pre-check cannot guarantee it.")
    return 0 if all(ok is not False for _, ok, _ in results) else 1


def cmd_verify(args) -> int:
    from ios_update_helper.devices.postcheck import USER_CHECKLIST, verify

    check = verify(args.expect_version, args.expect_build)
    _dump(check.to_dict())
    if not check.reachable:
        print("The device is not reachable in normal mode yet. Wait for the first boot to finish, unlock it, "
              "tap Trust if asked, then run this again.")
        return 1
    print("\nNow check your data on the device:")
    for item in USER_CHECKLIST:
        print(f"  - {item}")
    return 0 if check.ok else 1


def cmd_report(args) -> int:
    from ios_update_helper.core.collect import collect
    from ios_update_helper.reporting.report import to_json, to_markdown

    data = collect(network=not args.offline)
    text = to_json(data) if args.json else to_markdown(data)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Report written to {args.out}. It is anonymized; read it before sharing.")
    else:
        print(text)
    return 0


# Exit codes of "iuh status", also used by the installer before upgrading or uninstalling.
STATUS_IDLE, STATUS_BUSY, STATUS_DRIVER_CHANGES = 0, 10, 11


def cmd_status(args) -> int:
    """Whether an update or backup is running and whether journaled driver changes are still in place."""
    from ios_update_helper.core.paths import data_dir
    from ios_update_helper.core.session import UpdateLock
    from ios_update_helper.windows import drivers

    lock = UpdateLock()
    busy = lock.is_busy()
    pending = drivers.pending_bindings(drivers.read_journal())
    info = {"version": __version__, "operation_running": busy, "operation": lock.describe() if busy else None,
            "driver_bindings_not_undone": len(pending), "data_dir": str(data_dir())}
    if not args.quiet:
        _dump(info)
    if busy:
        return STATUS_BUSY
    return STATUS_DRIVER_CHANGES if pending else STATUS_IDLE


# ---------------------------------------------------------------- commands that change something

def cmd_drivers(args) -> int:
    from ios_update_helper.safety.guards import ActionKind, PlannedAction
    from ios_update_helper.windows import drivers

    sub = args.drivers_cmd
    if sub == "status":
        _dump(drivers.status())
        return 0
    if sub == "stop":
        drivers.stop_recovery_watcher()
        print("Stop requested. The watcher exits within a few seconds. No driver was changed.")
        return 0
    try:
        if sub == "prepare":
            action = PlannedAction(
                ActionKind.COMPUTER_CHANGE, "Start the Recovery Mode driver watcher (administrator)",
                "An elevated PowerShell script binds your existing Zadig WinUSB package to each Recovery Mode device "
                f"instance (USB 05AC:1281) as it appears, one instance at a time, for {args.minutes} minutes. Each "
                "change is journaled first. Undo with 'iuh drivers rollback'.", reversible=True)
            if not ask_cli(action):
                print("Cancelled.")
                return 1
            ok, msg = drivers.start_recovery_watcher(args.minutes)
            print(msg)
            return 0 if ok else 1
        if sub == "rollback":
            todo = drivers.pending_bindings(drivers.read_journal())
            if not todo:
                print("There are no journaled driver changes to undo.")
                return 0
            action = PlannedAction(
                ActionKind.COMPUTER_CHANGE, f"Undo {len(todo)} Recovery Mode driver binding(s) (administrator)",
                "Each instance bound by the watcher goes back to its previous driver (DiRollbackDriver), or is removed "
                "so Windows re-detects it with its default driver. Driver packages are kept.", reversible=False)
            if not ask_cli(action):
                print("Cancelled.")
                return 1
            n, rc = drivers.rollback()
            print(f"Undone {n} binding(s)." if rc == 0 else f"Rollback finished with code {rc}; see 'iuh drivers status'.")
            return rc
        if sub == "remove-package":
            action = PlannedAction(
                ActionKind.COMPUTER_CHANGE, "Remove WinUSB driver package(s) " + ", ".join(args.names),
                "pnputil /delete-driver /uninstall removes these libwdi packages for USB 05AC:1281. You will need "
                "Zadig again before a future recovery with this tool.", reversible=False)
            if not ask_cli(action):
                print("Cancelled.")
                return 1
            rc = drivers.remove_packages(args.names)
            print("Done." if rc == 0 else f"Failed with code {rc}.")
            return rc
    except SafetyError as exc:
        print(exc)
        return 1
    return 2


def cmd_update(args) -> int:
    from ios_update_helper.backup.manifest import LIMITATIONS
    from ios_update_helper.restore.runner import LockBusyError, UpdateRunner, make_plan

    print("Before you continue:\n- " + LIMITATIONS + "\n- Keep the computer awake and plugged in."
          "\n- Use a rear USB port and a data cable; do not touch the cable until the device has booted."
          "\n- Connect only the device you want to update.")
    try:
        plan = make_plan(Path(args.ipsw), args.backup_confirmed, settle_seconds=args.settle)
    except SafetyError as exc:
        print(f"\n{exc}")
        if not args.backup_confirmed:
            print("Re-run with --backup-confirmed once you have a complete, verified backup (iuh backup-verify FOLDER).")
        return 1
    if not ask_cli(plan.action()):
        print("Cancelled. Nothing was changed.")
        return 1
    bus = EventBus()
    bus.subscribe(_print_event)
    runner = UpdateRunner(plan, bus)
    try:
        session = runner.start()
    except (SafetyError, LockBusyError) as exc:
        print(f"Not started: {exc}")
        return 1
    bus._journal = session.journal  # events of this session only
    print(f"Session {session.id}. Log: {session.log_file}")
    print(RAW_LOG_WARNING)
    while True:
        try:
            runner.wait()
            break
        except KeyboardInterrupt:
            print("\nThe update keeps running. Do not disconnect the device. Waiting for it to end...")
    if runner.succeeded:
        print(f"\nNext: wait for the device to boot, then run: iuh verify --expect-version {plan.firmware.product_version}")
    return runner.exit_code or (0 if runner.succeeded else 1)


def cmd_dashboard(args) -> int:
    from ios_update_helper.web.server import serve

    return serve(port=args.port, open_browser=not args.no_browser)


# ---------------------------------------------------------------- parser

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="iuh", description="Diagnose and run data-preserving iOS updates from Windows.")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("devices", help="list connected Apple devices and their mode").set_defaults(func=cmd_devices)
    s = sub.add_parser("status", help="is an update running, are driver changes still in place (exit 0/10/11)")
    s.add_argument("--quiet", action="store_true")
    s.set_defaults(func=cmd_status)

    s = sub.add_parser("diagnose", help="analyze Apple Devices / iTunes updater logs")
    s.add_argument("logs", nargs="*")
    s.add_argument("--last", type=int, default=3)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_diagnose)

    s = sub.add_parser("monitor", help="show the phases of a pymobiledevice3 restore log")
    s.add_argument("log")
    s.add_argument("--follow", action="store_true", help="keep reading until the restore finishes")
    s.set_defaults(func=cmd_monitor)

    s = sub.add_parser("ipsw", help="find, verify, list and download firmware files")
    ss = s.add_subparsers(dest="ipsw_cmd", required=True)
    x = ss.add_parser("scan")
    x.add_argument("dirs", nargs="*")
    x = ss.add_parser("verify")
    x.add_argument("file")
    x.add_argument("--sha1", help="expected SHA-1 from Apple's catalog")
    x = ss.add_parser("list", help="builds for a model (e.g. iPhone14,7) with signing hints")
    x.add_argument("model")
    x.add_argument("--limit", type=int, default=10)
    x = ss.add_parser("download", help="download and verify a build from Apple")
    x.add_argument("model")
    x.add_argument("version")
    x.add_argument("--dir", default=str(Path.home() / "Downloads"))
    s.set_defaults(func=cmd_ipsw)

    s = sub.add_parser("backup", help="list, verify or create backups")
    s.add_argument("folders", nargs="*", help="backup folders to list (default: standard locations)")
    s.set_defaults(func=cmd_backup, backup_cmd=None)
    bs = sub.add_parser("backup-verify", help="check a backup's structure and file list (read-only)")
    bs.add_argument("folder")
    bs.set_defaults(func=cmd_backup, backup_cmd="verify")
    bs = sub.add_parser("backup-create", help="full backup into an empty folder you choose (asks first)")
    bs.add_argument("folder")
    bs.set_defaults(func=cmd_backup, backup_cmd="create")

    s = sub.add_parser("network", help="read-only checks of the Apple update services")
    s.add_argument("--timeout", type=float, default=10.0)
    s.set_defaults(func=cmd_network)

    s = sub.add_parser("preflight", help="read-only checks before an update")
    s.add_argument("--ipsw")
    s.set_defaults(func=cmd_preflight)

    s = sub.add_parser("drivers", help="Recovery Mode WinUSB handling (Windows)")
    ss = s.add_subparsers(dest="drivers_cmd", required=True)
    ss.add_parser("status")
    x = ss.add_parser("prepare")
    x.add_argument("--minutes", type=int, default=90)
    ss.add_parser("stop")
    ss.add_parser("rollback")
    x = ss.add_parser("remove-package")
    x.add_argument("names", nargs="+", help="published names such as oem42.inf")
    s.set_defaults(func=cmd_drivers)

    s = sub.add_parser("update", help="update the device without erasing it (asks for confirmation)")
    s.add_argument("--ipsw", required=True)
    s.add_argument("--settle", type=float, default=8.0, help="seconds to wait after each USB re-enumeration")
    s.add_argument("--backup-confirmed", action="store_true", help="I have a complete, verified backup")
    s.set_defaults(func=cmd_update)

    s = sub.add_parser("verify", help="after an update: check the device booted the expected iOS")
    s.add_argument("--expect-version")
    s.add_argument("--expect-build")
    s.set_defaults(func=cmd_verify)

    s = sub.add_parser("report", help="write an anonymized report")
    s.add_argument("--json", action="store_true")
    s.add_argument("--out")
    s.add_argument("--offline", action="store_true", help="skip network checks")
    s.set_defaults(func=cmd_report)

    s = sub.add_parser("dashboard", help="open the local web dashboard")
    s.add_argument("--port", type=int, default=0)
    s.add_argument("--no-browser", action="store_true")
    s.set_defaults(func=cmd_dashboard)
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else argv
    # Internal child processes of a frozen build (see restore/runner.py and backup/create.py).
    if argv[:1] == ["_restore-child"]:
        from ios_update_helper.restore.pmd3_entry import main as child_main

        return child_main(argv[1:])
    if argv[:1] == ["_backup-child"]:
        from ios_update_helper.backup.create import child_main

        return child_main(argv[1:])
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nInterrupted.")
        return 130


if __name__ == "__main__":
    sys.exit(main())
