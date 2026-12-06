"""Safety rules that every state-changing operation must pass through.

Rules enforced here (see docs/safety/safety-model.md):

* Only data-preserving updates exist. Arguments that can erase a device are rejected.
* Nothing that changes the device or the computer runs without an explicit confirmation
  that names the exact action.
* Diagnostic actions are marked as such and never need confirmation.
"""
from __future__ import annotations

import re
import secrets
import time
from dataclasses import dataclass
from enum import Enum


class SafetyError(RuntimeError):
    """Raised when an operation would violate a safety rule."""


class ActionKind(str, Enum):
    DIAGNOSTIC = "diagnostic"          # read-only
    COMPUTER_CHANGE = "computer"      # e.g. driver install, file creation
    DEVICE_CHANGE = "device"          # e.g. firmware update


# Strict allowlist for ``pymobiledevice3 restore update``. Anything else is refused, including options
# added by future pymobiledevice3 versions. Values are validated; erase is impossible because
# ``--no-erase`` is mandatory and ``--erase``/``--dfu``/``--variant``/``--beta``... are not allowed.
_ECID = re.compile(r"^(0x[0-9a-fA-F]{1,16}|[0-9]{1,20})$")
ALLOWED_RESTORE_OPTIONS = {
    "-i": "path", "--ipsw": "path",
    "--ecid": "ecid",
    "-v": None, "--verbose": None,
    "--no-erase": None,
}
# Kept for documentation and clearer error messages.
FORBIDDEN_RESTORE_ARGS = {
    "--erase": "erases the device (factory reset)",
    "--variant": "can select an erase BuildIdentity",
    "--dfu": "DFU restores are not supported",
    "--manual": "only meaningful together with --dfu",
    "--ignore-fdr": "debug option",
    "--beta": "beta firmware is not supported",
    "--ipsw-dir": "downloads are handled by ios-update-helper, not during the restore",
    "--tss": "custom SHSH blobs are not supported",
}


def check_restore_args(args: list[str]) -> list[str]:
    """Validate a ``restore update`` argument list against the allowlist.

    Requirements: exactly one local ``.ipsw`` file (no URL), exactly one ``--ecid`` (the update is bound
    to one identified device) and ``--no-erase``. Returns the list with ``--no-erase`` appended if missing.
    """
    out: list[str] = []
    seen: dict[str, int] = {}
    i = 0
    while i < len(args):
        raw = args[i]
        key, eq, inline = raw.partition("=")
        if key in FORBIDDEN_RESTORE_ARGS:
            raise SafetyError(f"Refusing argument {key}: {FORBIDDEN_RESTORE_ARGS[key]}.")
        if key not in ALLOWED_RESTORE_OPTIONS:
            raise SafetyError(f"Refusing argument {raw!r}: not in the allowlist.")
        kind = ALLOWED_RESTORE_OPTIONS[key]
        canon = {"-i": "--ipsw", "-v": "--verbose"}.get(key, key)
        seen[canon] = seen.get(canon, 0) + 1
        if kind is None:
            if eq:
                raise SafetyError(f"Option {key} takes no value.")
            out.append(canon)
            i += 1
            continue
        if eq:
            value = inline
            i += 1
        else:
            if i + 1 >= len(args):
                raise SafetyError(f"Option {key} needs a value.")
            value = args[i + 1]
            i += 2
        if kind == "path":
            if value.lower().startswith(("http://", "https://")) or not value.lower().endswith(".ipsw"):
                raise SafetyError("The firmware must be a local .ipsw file.")
        elif kind == "ecid" and not _ECID.match(value):
            raise SafetyError("Invalid ECID value.")
        out += [canon, value]
    for opt in ("--ipsw", "--ecid", "--no-erase", "--verbose"):
        if seen.get(opt, 0) > 1:
            raise SafetyError(f"Option {opt} given more than once.")
    if seen.get("--ipsw") != 1:
        raise SafetyError("Exactly one --ipsw file is required.")
    if seen.get("--ecid") != 1:
        raise SafetyError("The update must be bound to one device (--ecid).")
    if "--no-erase" not in out:
        out.append("--no-erase")
    return out


@dataclass(frozen=True)
class PlannedAction:
    kind: ActionKind
    title: str            # short, e.g. "Update iPhone to iOS 27.2.1 without erasing"
    details: str          # what will change, how to undo it
    reversible: bool


class ConfirmationGate:
    """Issues single-use, expiring confirmation codes for planned actions.

    The CLI shows the action and asks the user to type ``yes``; the dashboard shows the action and
    a code which the browser must send back. A code is valid for one action only and for ``ttl``
    seconds. Only one code per action kind can be pending: a new request replaces the old one.
    """

    def __init__(self, ttl: float = 300.0) -> None:
        self.ttl = ttl
        self._pending: dict[str, tuple[PlannedAction, float]] = {}

    def _expire(self) -> None:
        now = time.monotonic()
        for code, (_, t) in list(self._pending.items()):
            if now - t > self.ttl:
                del self._pending[code]

    def request(self, action: PlannedAction) -> str:
        if action.kind is ActionKind.DIAGNOSTIC:
            return ""
        self._expire()
        for code, (a, _) in list(self._pending.items()):
            if a.kind is action.kind:
                del self._pending[code]   # never two pending device updates at once
        code = secrets.token_hex(8)
        self._pending[code] = (action, time.monotonic())
        return code

    def pending(self, kind: ActionKind) -> bool:
        self._expire()
        return any(a.kind is kind for a, _ in self._pending.values())

    def confirm(self, code: str, action: PlannedAction) -> None:
        if action.kind is ActionKind.DIAGNOSTIC:
            return
        self._expire()
        stored = self._pending.pop(code, None)
        if stored is None or stored[0] != action:
            raise SafetyError("This action was not confirmed by the user, or the confirmation expired.")


def ask_cli(action: PlannedAction, input_fn=input, print_fn=print) -> bool:
    """Ask on the console. Returns True only if the user types exactly 'yes'."""
    if action.kind is ActionKind.DIAGNOSTIC:
        return True
    print_fn("")
    print_fn(f"About to: {action.title}")
    print_fn(action.details)
    print_fn("This can be undone." if action.reversible else "This cannot be undone.")
    return input_fn("Type 'yes' to continue: ").strip().lower() == "yes"
