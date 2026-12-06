"""Child-process entry point: runs ``pymobiledevice3 restore update`` with the Windows reconnect fix.

Usage (internal): python -m ios_update_helper.restore.pmd3_entry --settle 8 -- <restore update args>
The arguments after ``--`` are validated again here so that no caller can smuggle an erase option.
"""
from __future__ import annotations

import sys

from ios_update_helper.core.paths import expose_libusb
from ios_update_helper.restore import instrument, reconnect
from ios_update_helper.safety.guards import SafetyError, check_restore_args


def main(argv: list[str]) -> int:
    settle = 8.0
    if "--settle" in argv:
        i = argv.index("--settle")
        settle = float(argv[i + 1])
        del argv[i:i + 2]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    try:
        args = check_restore_args(argv)
    except SafetyError as exc:
        print(f"ios-update-helper: {exc}", file=sys.stderr)
        return 2
    patched = reconnect.apply(settle_seconds=settle)
    print(f"ios-update-helper: reconnect patch applied: {patched}", flush=True)
    if not patched and sys.platform == "win32":
        print("ios-update-helper: this pymobiledevice3 version is not supported by the Windows reconnect fix; "
              "stopping before anything is sent to the device.", file=sys.stderr, flush=True)
        return 3
    print(f"ios-update-helper: URLAsset instrumentation applied: {instrument.apply()}", flush=True)
    print(f"ios-update-helper: libusb-1.0 found: {expose_libusb() is not None}", flush=True)
    from pymobiledevice3.__main__ import main as pmd3_main

    sys.argv = ["pymobiledevice3", "restore", "update", *args]
    result = pmd3_main()
    return int(result or 0)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
