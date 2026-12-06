"""Windows fix for pymobiledevice3 reconnecting to a device that changed identity in Recovery Mode.

Observed on Windows 11 with pymobiledevice3 11.70.0: after iBEC is sent the device re-enumerates
(iBoot -> iBEC). pymobiledevice3 then opens a new libusb handle without closing the stale one and
can wait forever. In addition Windows binds the inbox ``usbccgp`` driver again, so libusb cannot open
the device until WinUSB has been re-applied (see ``windows/drivers.py``).

The patch below, applied in-process only (the installed library is not modified):

1. closes the stale handle, with a time limit, in a helper thread, and stops with a clear error
   (instead of reconnecting blindly) if it cannot be closed;
2. waits ``settle_seconds`` so the driver helper can bind WinUSB to the new device instance;
3. calls the original ``reconnect_irecv``.

It refuses to patch a pymobiledevice3 version whose ``Recovery.reconnect_irecv`` does not have the
expected signature.
"""
from __future__ import annotations

import asyncio
import inspect
import logging
import threading

log = logging.getLogger("ios_update_helper.reconnect")


class StaleHandleError(RuntimeError):
    """The previous USB handle could not be closed; reconnecting now could race with it."""


def _close_with_timeout(irecv, seconds: float) -> None:
    """Close ``irecv`` in a helper thread. Raises StaleHandleError on failure or timeout."""
    closer = getattr(irecv, "_close", None) or getattr(irecv, "close", None)
    if closer is None:
        return
    errors: list[BaseException] = []

    def run():
        try:
            closer()
        except BaseException as exc:  # reported to the caller below
            errors.append(exc)

    t = threading.Thread(target=run, daemon=True, name="iuh-close-stale-usb")
    t.start()
    t.join(seconds)
    if t.is_alive():
        raise StaleHandleError(f"The previous USB handle did not close within {seconds:.0f} s. Stopping instead of "
                               "reconnecting blindly; the device stays in Recovery Mode with its data. "
                               "Unplug and reconnect the cable, then start the update again.")
    if errors:
        raise StaleHandleError(f"Closing the previous USB handle failed: {errors[0]!r}") from errors[0]


def apply(settle_seconds: float = 8.0, close_timeout: float = 20.0) -> bool:
    """Install the patch. Returns False (and changes nothing) if the library layout is unexpected."""
    try:
        from pymobiledevice3.restore import recovery
    except Exception as exc:  # pragma: no cover - depends on environment
        log.warning("pymobiledevice3 not importable, reconnect patch not applied: %s", exc)
        return False

    original = getattr(recovery.Recovery, "reconnect_irecv", None)
    if original is None or getattr(original, "_iuh_patched", False):
        return bool(original)
    params = list(inspect.signature(original).parameters)
    if params[:1] != ["self"] or not inspect.iscoroutinefunction(original):
        log.warning("Unexpected Recovery.reconnect_irecv signature %s; patch not applied.", params)
        return False

    async def reconnect_irecv(self, *args, **kwargs):
        stale = getattr(getattr(self, "device", None), "irecv", None)
        if stale is not None:
            await asyncio.to_thread(_close_with_timeout, stale, close_timeout)  # raises on failure
            self.logger.info("[ios-update-helper] stale USB handle closed")
        self.logger.info(f"[ios-update-helper] waiting {settle_seconds:.0f} s for Windows to bind WinUSB")
        await asyncio.sleep(settle_seconds)
        return await original(self, *args, **kwargs)

    reconnect_irecv._iuh_patched = True  # type: ignore[attr-defined]
    recovery.Recovery.reconnect_irecv = reconnect_irecv
    return True
