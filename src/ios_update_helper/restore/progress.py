"""Turns pymobiledevice3 restore log lines into structured progress events.

The parser is pure (no I/O) so it can be replayed on sanitized fixtures in tests. Percentages are only
emitted when pymobiledevice3 printed a real progress value; otherwise the dashboard shows an
indeterminate bar for the active phase.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field

from ios_update_helper.core.events import Event, Level, Phase
from ios_update_helper.restore.instrument import DELIVERED_LINE, FAILED_LINE, STATUS_LINE

# (phase, regex). The first match wins; order matters for overlapping keywords.
_RULES: list[tuple[Phase, re.Pattern[str]]] = [
    (Phase.TSS, re.compile(r"fetching TSS record|Sending TSS request\.\.\.$")),
    (Phase.RECOVERY, re.compile(r"Sending iBEC|device booted into recovery|iBoot build-version|waiting for device to reconnect")),
    (Phase.RAMDISK, re.compile(r"Sending (RestoreRamDisk|RestoreDeviceTree|RestoreKernelCache|RestoreSEP)|ramdisk-size")),
    (Phase.RESTORE_MODE, re.compile(r"hardware info:|Starting FDR listener|About to send RootTicket|Sending NORData")),
    (Phase.SYSTEM_IMAGE, re.compile(r"about to send filesystem|connecting to ASR|validating the filesystem|filesystem validated|sending filesystem now")),
    (Phase.CRYPTEX, re.compile(r"\(Cryptex1\)|Sending Cryptex1")),
    (Phase.BASEBAND, re.compile(r"BasebandData|Baseband TSS request|bbfw")),
    (Phase.PERIPHERAL_FW, re.compile(r"get_device_generated_firmware_data \((?!Cryptex)[^)]+\)|Sending (SE|Savage|Yonkers|Rose|T200) TSS")),
]

_RANK = {p: i for i, p in enumerate(Phase)}
_TIME = re.compile(r"^(\d{4}-\d\d-\d\d )?(\d\d:\d\d:\d\d)")
_PERCENT = re.compile(r"(?<!\d)(\d{1,3})%(?:\|| )")
_STATUS = re.compile(r"status message: (\{.*)")
_CHECKPOINT = re.compile(r"'CHECKPOINT_NAME': '([a-z0-9_]+)'")
_ERROR = re.compile(r"\b(ERROR|CRITICAL)\b|Traceback|USBError|ConnectionAbortedError|NoDeviceConnectedError")
_FAIL_URL = re.compile(r"Got status code (\d+)")
_WKMS_STATUS = re.compile(re.escape(STATUS_LINE) + r" (\w+)")


@dataclass
class ProgressState:
    phase: Phase | None = None
    phases_seen: list[Phase] = field(default_factory=list)
    percent: float | None = None
    last_checkpoint: str | None = None
    final_status: int | None = None
    wkms: str | None = None          # None, "requested", "http_completed", "delivered", "failed"
    errors: list[str] = field(default_factory=list)

    @property
    def finished_ok(self) -> bool:
        return self.final_status == 0


class RestoreLogParser:
    """Feed lines with :meth:`feed`; collect events. Keeps a small state for the dashboard."""

    def __init__(self) -> None:
        self.state = ProgressState()

    def feed(self, line: str) -> list[Event]:
        out: list[Event] = []
        if not line.strip() or "warnings.warn" in line:
            return out
        m = _TIME.match(line)
        when = m.group(2) if m else None

        # The WKMS key request runs in parallel with the filesystem transfer, so it is tracked as a milestone
        # with its own states: requested -> http_completed -> delivered, or failed. Connecting to the data
        # port proves nothing about the HTTP request, so it does not change the state.
        wkms_line = False
        if " DEBUG " not in line:
            wkms_line = True
            if "send_url_asset" in line:
                self._wkms("requested", "Device requested the WKMS decryption key (URLAsset).", when, out)
            elif m := _WKMS_STATUS.search(line):
                code = int(m.group(1)) if m.group(1).isdigit() else None
                if code == 200:
                    self._wkms("http_completed", "WKMS key download completed (HTTP 200).", when, out)
                else:
                    self._wkms("failed", f"WKMS key download failed (HTTP {m.group(1)}).", when, out, Level.ERROR)
            elif DELIVERED_LINE in line and self.state.wkms == "http_completed":
                self._wkms("delivered", "WKMS key response delivered to the device.", when, out)
            elif FAILED_LINE in line or (_FAIL_URL.search(line) and "URLAsset" in line):
                if self.state.wkms != "failed":
                    self._wkms("failed", "WKMS key could not be delivered.", when, out, Level.ERROR)
            else:
                wkms_line = False

        # DEBUG lines dump whole request dictionaries that mention every data type; never use them for phases.
        rules = [] if " DEBUG " in line else _RULES
        for phase, rx in rules:
            if rx.search(line):
                # Phases only move forward: TSS requests and data requests also happen inside later phases.
                if self.state.phase is None or _RANK[phase] > _RANK[self.state.phase]:
                    self.state.phase = phase
                    self.state.percent = None
                    if phase not in self.state.phases_seen:
                        self.state.phases_seen.append(phase)
                    out.append(Event("phase", phase.label, phase=phase, source_time=when))
                break

        if m := _CHECKPOINT.search(line):
            self.state.last_checkpoint = m.group(1)

        if m := _PERCENT.search(line):
            pct = float(m.group(1))
            if 0 <= pct <= 100 and pct != self.state.percent:
                self.state.percent = pct
                out.append(Event("progress", f"{pct:.0f}%", phase=self.state.phase, percent=pct, source_time=when))

        if m := _STATUS.search(line):
            status = _parse_status(m.group(1))
            if status is not None:
                self.state.final_status = status
                ok = status == 0
                if ok and self.state.wkms in ("requested", "http_completed"):
                    # Older logs have no instrumentation lines: a successful restore implies the key arrived.
                    self._wkms("delivered", "WKMS key delivery inferred from the successful restore.", when, out)
                out.append(Event("finished", "Restore reported success (Status 0)." if ok else f"Restore reported status {status}.",
                                 phase=Phase.FINISH, level=Level.INFO if ok else Level.ERROR,
                                 source_time=when, data={"status": status}))

        if wkms_line:
            return out
        if m := _FAIL_URL.search(line):
            out.append(Event("error", f"HTTP status {m.group(1)} while serving a device request.", phase=self.state.phase,
                             level=Level.ERROR, source_time=when))
        elif _ERROR.search(line) and " INFO " not in line and " DEBUG " not in line:
            msg = line.strip()[-300:]
            self.state.errors.append(msg)
            out.append(Event("error", msg, phase=self.state.phase, level=Level.ERROR, source_time=when))
        return out

    def _wkms(self, state: str, message: str, when: str | None, out: list[Event], level: Level = Level.INFO) -> None:
        self.state.wkms = state
        if Phase.WKMS not in self.state.phases_seen:
            self.state.phases_seen.append(Phase.WKMS)
        if level is Level.ERROR:
            self.state.errors.append(message)
        out.append(Event("milestone", message, phase=Phase.WKMS, level=level, source_time=when,
                         data={"wkms": state}))

    def feed_many(self, lines: list[str]) -> list[Event]:
        events: list[Event] = []
        for line in lines:
            events += self.feed(line)
        return events


def _parse_status(text: str) -> int | None:
    m = re.search(r"'Status': (-?\d+)", text)
    if m:
        return int(m.group(1))
    try:
        return int(ast.literal_eval(text).get("Status"))
    except Exception:
        return None
