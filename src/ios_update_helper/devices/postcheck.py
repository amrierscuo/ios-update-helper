"""Post-update verification (read-only).

Installation success (Status 0) is not the end of an update: the device must boot, finish migrating
data and run the expected iOS version. This module checks what a computer can check; the user still
has to confirm that their data is present.
"""
from __future__ import annotations

from dataclasses import dataclass

from ios_update_helper.devices.info import DeviceInfo, read_device_info

USER_CHECKLIST = [
    "Unlock the device with its passcode.",
    "Open Photos and check that recent photos and videos are present.",
    "Open Messages and the chat apps you use; check recent conversations.",
    "Check Contacts, Notes and Calendar.",
    "Open the apps whose data matters to you (banking apps may ask you to sign in again).",
    "Keep your backup until you are satisfied.",
]


@dataclass
class PostCheck:
    reachable: bool
    product_type: str | None
    version_ok: bool | None
    build_ok: bool | None
    found_version: str | None
    found_build: str | None

    @property
    def ok(self) -> bool:
        return self.reachable and self.version_ok is not False and self.build_ok is not False

    def to_dict(self) -> dict:
        d = dict(self.__dict__)
        d["ok"] = self.ok
        return d


def evaluate(info: DeviceInfo | None, expected_version: str | None, expected_build: str | None) -> PostCheck:
    if info is None:
        return PostCheck(False, None, None, None, None, None)
    return PostCheck(True, info.product_type,
                     None if not expected_version else info.product_version == expected_version,
                     None if not expected_build else info.build_version == expected_build,
                     info.product_version, info.build_version)


def verify(expected_version: str | None, expected_build: str | None = None) -> PostCheck:
    return evaluate(read_device_info(), expected_version, expected_build)
