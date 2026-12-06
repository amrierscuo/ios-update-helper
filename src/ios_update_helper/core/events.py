"""Structured events shared by the parsers, the CLI and the dashboard."""
from __future__ import annotations

import json
import threading
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Callable, Iterable


class Phase(str, Enum):
    """Update phases shown in the live monitor, in the order they normally happen."""

    FIRMWARE = "firmware"            # IPSW located / downloaded / verified
    TSS = "tss"                      # Apple signing (TSS) authorization
    DRIVER = "driver"                # WinUSB preparation for Recovery Mode
    RECOVERY = "recovery"            # Recovery Mode, iBEC
    RAMDISK = "ramdisk"              # restore ramdisk, kernel cache, device tree
    RESTORE_MODE = "restore_mode"    # restored daemon reachable
    WKMS = "wkms"                    # URLAsset / decryption key retrieval
    SYSTEM_IMAGE = "system_image"    # ASR filesystem transfer
    PERIPHERAL_FW = "peripheral_fw"  # SE, Savage, Yonkers, Rose, T200...
    BASEBAND = "baseband"
    CRYPTEX = "cryptex"              # Cryptex1 personalization (observed last on iOS 27)
    FINISH = "finish"                # restored reported a final status
    FIRST_BOOT = "first_boot"        # device boots iOS and migrates data
    VERIFY = "verify"                # post-update checks

    @property
    def label(self) -> str:
        return PHASE_LABELS[self]


PHASE_LABELS = {
    Phase.FIRMWARE: "Firmware download and verification",
    Phase.TSS: "Apple TSS authorization",
    Phase.DRIVER: "USB driver preparation",
    Phase.RECOVERY: "Recovery Mode and iBEC",
    Phase.RAMDISK: "Ramdisk transfer",
    Phase.RESTORE_MODE: "Restore mode initialization",
    Phase.WKMS: "WKMS decryption key retrieval",
    Phase.SYSTEM_IMAGE: "System image transfer",
    Phase.CRYPTEX: "Cryptex installation",
    Phase.PERIPHERAL_FW: "Peripheral firmware",
    Phase.BASEBAND: "Baseband firmware",
    Phase.FINISH: "Installation finished",
    Phase.FIRST_BOOT: "First boot and data migration",
    Phase.VERIFY: "Post-update verification",
}


class Level(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class Event:
    """One thing that happened. ``percent`` is only set when the source reported a real value."""

    kind: str                      # "phase", "progress", "usb", "error", "finished", "log"
    message: str
    phase: Phase | None = None
    percent: float | None = None
    level: Level = Level.INFO
    timestamp: float = field(default_factory=time.time)
    source_time: str | None = None  # time as written in the source log, if any
    data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["phase"] = self.phase.value if self.phase else None
        d["level"] = self.level.value
        return d


class EventBus:
    """Thread-safe fan-out of events, with an optional JSON-lines journal and bounded history."""

    def __init__(self, journal: Path | None = None, history: int = 2000):
        self._lock = threading.Lock()
        self._subscribers: list[Callable[[Event], None]] = []
        self._history: list[Event] = []
        self._max = history
        self._journal = journal

    def subscribe(self, callback: Callable[[Event], None]) -> Callable[[], None]:
        """Register ``callback``; returns a function that unsubscribes it."""
        with self._lock:
            self._subscribers.append(callback)
        return lambda: self.unsubscribe(callback)

    def unsubscribe(self, callback: Callable[[Event], None]) -> None:
        with self._lock:
            try:
                self._subscribers.remove(callback)
            except ValueError:
                pass

    @property
    def subscriber_count(self) -> int:
        with self._lock:
            return len(self._subscribers)

    def publish(self, event: Event) -> None:
        from ios_update_helper.reporting.sanitize import sanitize_obj

        with self._lock:
            self._history.append(event)
            if len(self._history) > self._max:
                del self._history[: len(self._history) - self._max]
            subscribers = list(self._subscribers)
            if self._journal:
                # The journal may be attached to a bug report: structured redaction before serialization.
                with self._journal.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(sanitize_obj(event.to_dict()), ensure_ascii=False) + "\n")
        for cb in subscribers:
            try:
                cb(event)
            except Exception:
                pass  # a failing subscriber (e.g. a closed browser stream) must not stop the others

    def publish_many(self, events: Iterable[Event]) -> None:
        for e in events:
            self.publish(e)

    def history(self) -> list[Event]:
        with self._lock:
            return list(self._history)
