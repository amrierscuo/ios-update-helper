"""Read-only data collection shared by the CLI, the report and the dashboard."""
from __future__ import annotations

from pathlib import Path

from ios_update_helper.backup.manifest import find_backups
from ios_update_helper.devices.info import read_device_info
from ios_update_helper.devices.usb import list_apple_devices
from ios_update_helper.diagnostics.apple_devices import analyze_file, find_logs
from ios_update_helper.firmware.ipsw import scan
from ios_update_helper.network.checks import check_all, detect_proxy
from ios_update_helper.reporting.report import ReportData, attempt_to_dict
from ios_update_helper.windows import drivers


def driver_status() -> dict:
    return drivers.status()


def collect(network: bool = True, logs: list[Path] | None = None, ipsw_dirs: list[Path] | None = None,
            last_attempts: int = 3) -> ReportData:
    data = ReportData()
    info = read_device_info()
    data.device = info.public() if info else None
    try:
        data.usb = [d.to_dict() for d in list_apple_devices()]
    except Exception as exc:  # the USB listing is best effort
        data.notes.append(f"USB listing failed: {exc}")
    try:
        data.backups = [b.to_dict() for b in find_backups()]
    except Exception as exc:
        data.notes.append(f"Backup search failed: {exc}")
    data.firmware = [i.to_dict() for i in scan(ipsw_dirs)]
    if data.device:
        model = data.device.get("product_type")
        for f in data.firmware:
            f["matches_device"] = model in (f.get("supported_product_types") or [])
    if network:
        data.network = [c.__dict__ for c in check_all()]
        data.proxy = detect_proxy()
    attempts = []
    for log in logs if logs is not None else find_logs():
        attempts += analyze_file(log)
    data.attempts = [attempt_to_dict(a) for a in attempts if a.findings or a.finished_status is not None][-last_attempts:]
    try:
        data.drivers = driver_status()
    except Exception as exc:
        data.notes.append(f"Driver status unavailable: {exc}")
    for b in data.backups:
        if not b.get("complete"):
            data.notes.append("A backup was found that is not marked as finished. Do not rely on it.")
    return data
