"""Log-only instrumentation of pymobiledevice3's URLAsset (WKMS key) handling.

pymobiledevice3 logs when the device asks for a URLAsset and when it connects to the data port, but
not whether the HTTP request succeeded or whether the response reached the device. This wrapper adds
three log lines, without changing behaviour and without logging the URL (it contains a key id):

* ``[ios-update-helper] URLAsset HTTP status <code>``
* ``[ios-update-helper] URLAsset response delivered``
* ``[ios-update-helper] URLAsset failed: <exception type>``
"""
from __future__ import annotations

import functools
import inspect
import logging

log = logging.getLogger("ios_update_helper.instrument")

STATUS_LINE = "[ios-update-helper] URLAsset HTTP status"
DELIVERED_LINE = "[ios-update-helper] URLAsset response delivered"
FAILED_LINE = "[ios-update-helper] URLAsset failed"


def apply() -> bool:
    try:
        from pymobiledevice3.restore.restore import Restore
    except Exception as exc:  # pragma: no cover - depends on environment
        log.warning("URLAsset instrumentation not applied: %s", exc)
        return False
    original = getattr(Restore, "send_url_asset", None)
    if original is None or getattr(original, "_iuh_instrumented", False):
        return bool(original)
    if not inspect.iscoroutinefunction(original):
        return False

    @functools.wraps(original)
    async def send_url_asset(self, message, *args, **kwargs):
        url = (message.get("Arguments") or {}).get("RequestURL") if isinstance(message, dict) else None
        try:
            result = await original(self, message, *args, **kwargs)
        except BaseException as exc:
            self.logger.error(f"{FAILED_LINE}: {type(exc).__name__}")
            raise
        cache = getattr(self, "_url_assets_cache", {}) or {}
        response = cache.get(url) if url else None
        code = getattr(response, "status_code", None)
        self.logger.info(f"{STATUS_LINE} {code}")
        if code == 200:
            self.logger.info(DELIVERED_LINE)
        else:
            self.logger.error(f"{FAILED_LINE}: HTTP {code}")
        return result

    send_url_asset._iuh_instrumented = True  # type: ignore[attr-defined]
    Restore.send_url_asset = send_url_asset
    return True
