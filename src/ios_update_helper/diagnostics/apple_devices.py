"""Reads Apple Devices (AMPDevicesAgent) updater logs and explains why an update failed.

Error 1109 is a generic code: it is reported whenever the restore state machine aborts while
handling a device request. The real cause is in the lines *before* the error. This module looks
for those lines and classifies the failure. Several causes can match; each finding carries the
log lines that support it so a person can check the reasoning.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class Cause(str, Enum):
    WKMS_KEY = "wkms_key_retrieval"
    NETWORK_TIMEOUT = "network_timeout"
    SIGNING = "firmware_signing"
    STORAGE = "insufficient_storage"
    USB = "usb_communication"
    DRIVER = "driver_reassignment"
    FIRMWARE_VERIFY = "firmware_verification"
    FILESYSTEM = "filesystem"
    UNKNOWN = "unknown"


CAUSE_TEXT = {
    Cause.WKMS_KEY: "The device asked for the system image decryption key (WKMS) and Apple Devices could not "
                    "download it. The update stops at that point.",
    Cause.NETWORK_TIMEOUT: "HTTP requests made by Apple Devices timed out without receiving any response headers.",
    Cause.SIGNING: "Apple's signing server (TSS) refused or did not authorize this firmware for the device.",
    Cause.STORAGE: "The device or the computer does not have enough free space.",
    Cause.USB: "The USB connection to the device was lost while the restore was in progress.",
    Cause.DRIVER: "Windows did not bind a usable driver to the device after it changed mode.",
    Cause.FIRMWARE_VERIFY: "The firmware file failed verification (corrupt or incomplete IPSW).",
    Cause.FILESYSTEM: "The device reported an error while writing or verifying its filesystem.",
    Cause.UNKNOWN: "No known pattern matched. Check the evidence lines.",
}


@dataclass
class Finding:
    cause: Cause
    confidence: str            # "confirmed by log", "likely", "possible"
    explanation: str
    evidence: list[str] = field(default_factory=list)
    is_consequence: bool = False   # True when this happened *after* the primary failure


@dataclass
class Attempt:
    """One restore attempt found in a log file."""

    log_file: str
    started: str | None = None
    finished_status: int | None = None
    fingerprint: str | None = None     # e.g. 06B4.0000 = checkpoint 0x6B4
    last_checkpoint: str | None = None
    error_description: str | None = None
    app_versions: dict = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)

    @property
    def succeeded(self) -> bool:
        return self.finished_status == 0

    @property
    def primary(self) -> Finding | None:
        for f in self.findings:
            if not f.is_consequence:
                return f
        return None


_TS = re.compile(r"^\[(\d\d:\d\d:\d\d)")
_STATUS = re.compile(r"Restore completed, status: (-?\d+)")
_FINGERPRINT = re.compile(r"Restore Checkpoint Fingerprint: ([0-9A-F]{4}\.[0-9A-F]{4})")
_CHECKPOINT = re.compile(r"Started checkpoint id: (0x[0-9A-F]+) \(([^)]+)\)")
_CFERROR = re.compile(r"CFError domain:(\S+) code:(-?\d+) description:(.+)")
_VERSION = re.compile(r"AMPDevicesAgent: (?:(Apple Mobile Device) version: |)([0-9.]+)$")
_TIMEOUT = re.compile(r"kCFErrorDomainCFNetwork -1001|The request timed out")
_NOHEADER = re.compile(r"httpResponseHeader is NULL")
_WKMS = re.compile(r"WKMS|Error retrieving WKMS decryption key", re.I)
_ASYNC = re.compile(r"AsyncDataRequestMsg")
_SOCKET = re.compile(r"(recv|send)\(\d+\) failed: (10054|10058|10060)|closed with explicit RST|ASRServerHandleConnection failed")
_TSS_BAD = re.compile(r"(?i)(tss.*(not authorized|declined|status 94|This device isn't eligible))|AMAuthInstall.*error 3194|\b3194\b")
_SPACE = re.compile(r"(?i)(not enough (free )?space|requires at least .* free space|ENOSPC|No space left)")
_VERIFY = re.compile(r"(?i)(digest mismatch|failed to verify|corrupt(ed)? (ipsw|archive)|bad zip)")
_FS = re.compile(r"(?i)(ASR.*(fail|error)|apfs.*(fail|error)|filesystem.*(fail|error))")
_NO_DEVICE = re.compile(r"(?i)(device (was )?(removed|disconnected)|No device found|waiting for device.*timed out)")


def _versions(lines: list[str]) -> dict:
    v = {}
    for line in lines[:40]:
        m = re.search(r"AMPDevicesAgent: (\d[\d.]+)$", line)
        if m:
            v["AMPDevicesAgent"] = m.group(1)
        m = re.search(r"Apple Mobile Device version: ([\d.]+)", line)
        if m:
            v["AppleMobileDevice"] = m.group(1)
        m = re.search(r"Current software version: (\S+)", line)
        if m:
            v["installed_build"] = m.group(1)
        m = re.search(r"Software payload version: (\S+)", line)
        if m:
            v["target_build"] = m.group(1)
    return v


def analyze_lines(lines: list[str], log_file: str = "<memory>") -> Attempt:
    a = Attempt(log_file=log_file, app_versions=_versions(lines))
    timeouts, noheaders, wkms, sockets, tss, space, verify, fs = [], [], [], [], [], [], [], []
    error_index = None
    for i, line in enumerate(lines):
        if a.started is None:
            m = _TS.match(line)
            if m:
                a.started = m.group(1)
        if m := _CHECKPOINT.search(line):
            a.last_checkpoint = f"{m.group(1)} ({m.group(2)})"
        if m := _STATUS.search(line):
            a.finished_status = int(m.group(1))
        if m := _FINGERPRINT.search(line):
            a.fingerprint = m.group(1)
        if m := _CFERROR.search(line):
            a.error_description = f"{m.group(1)} {m.group(2)}: {m.group(3).strip()}"
            if error_index is None:
                error_index = i
        if _TIMEOUT.search(line):
            timeouts.append((i, line))
        if _NOHEADER.search(line):
            noheaders.append((i, line))
        if _WKMS.search(line):
            wkms.append((i, line))
        if _SOCKET.search(line):
            sockets.append((i, line))
        if _TSS_BAD.search(line):
            tss.append((i, line))
        if _SPACE.search(line):
            space.append((i, line))
        if _VERIFY.search(line):
            verify.append((i, line))
        if _FS.search(line):
            fs.append((i, line))

    if a.succeeded:
        return a
    if a.finished_status is None and a.error_description is None and a.last_checkpoint is None:
        return a  # the log never reached a restore (e.g. a cancelled session)

    def ev(items, n=4):
        return [line.strip() for _, line in items[:n]]

    if any("decryption key" in line for _, line in wkms):
        a.findings.append(Finding(
            Cause.WKMS_KEY, "confirmed by log", CAUSE_TEXT[Cause.WKMS_KEY],
            ev([x for x in wkms if "WKMS" in x[1]], 3)))
    if timeouts:
        f = Finding(Cause.NETWORK_TIMEOUT, "confirmed by log", CAUSE_TEXT[Cause.NETWORK_TIMEOUT],
                    ev(timeouts, 3) + ev(noheaders, 1))
        f.explanation += f" {len(timeouts)} timeout(s) found."
        if noheaders:
            f.explanation += (" 'httpResponseHeader is NULL' only says no HTTP response was received; it does not "
                              "show whether DNS, TCP, TLS or the server stalled.")
        a.findings.append(f)
    if tss:
        a.findings.append(Finding(Cause.SIGNING, "likely", CAUSE_TEXT[Cause.SIGNING], ev(tss)))
    if space:
        a.findings.append(Finding(Cause.STORAGE, "likely", CAUSE_TEXT[Cause.STORAGE], ev(space)))
    if verify:
        a.findings.append(Finding(Cause.FIRMWARE_VERIFY, "likely", CAUSE_TEXT[Cause.FIRMWARE_VERIFY], ev(verify)))
    if fs and not wkms:
        a.findings.append(Finding(Cause.FILESYSTEM, "possible", CAUSE_TEXT[Cause.FILESYSTEM], ev(fs)))
    if sockets:
        first_socket = sockets[0][0]
        after_error = error_index is not None and first_socket >= error_index - 2
        after_net = bool(timeouts) and first_socket > timeouts[-1][0]
        a.findings.append(Finding(
            Cause.USB, "confirmed by log", CAUSE_TEXT[Cause.USB] + (
                " In this log the USB sockets close only after the failure above, so the disconnection is a "
                "consequence, not the cause." if (after_error or after_net) else ""),
            ev(sockets, 3), is_consequence=after_error or after_net))
    if not a.findings:
        a.findings.append(Finding(Cause.UNKNOWN, "possible", CAUSE_TEXT[Cause.UNKNOWN],
                                  [a.error_description or "no error description found"]))
    # Primary first: real causes before consequences, WKMS before the timeouts that explain it.
    order = list(Cause)
    a.findings.sort(key=lambda f: (f.is_consequence, order.index(f.cause)))
    return a


def analyze_file(path: Path) -> list[Attempt]:
    """A log file may contain several attempts; split on the restore library banner."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    starts = [i for i, l in enumerate(lines) if "restore library built" in l] or [0]
    starts.append(len(lines))
    return [analyze_lines(lines[s:e], str(path)) for s, e in zip(starts, starts[1:]) if e > s]


def default_log_dirs() -> list[Path]:
    local = os.environ.get("LOCALAPPDATA", "")
    dirs = []
    pkg_root = Path(local) / "Packages"
    if pkg_root.exists():
        for pkg in pkg_root.glob("AppleInc.AppleDevices_*"):
            dirs.append(pkg / "LocalCache/Roaming/Apple/AMPDevicesAgent/iPhone Updater Logs")
    appdata = os.environ.get("APPDATA", "")
    dirs.append(Path(appdata) / "Apple Computer/iTunes/iPhone Updater Logs")
    return [d for d in dirs if d.exists()]


def find_logs() -> list[Path]:
    logs = []
    for d in default_log_dirs():
        logs += sorted(d.glob("*.log"), key=lambda p: p.stat().st_mtime)
    return logs
