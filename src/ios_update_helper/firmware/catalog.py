"""Firmware catalog lookup, download and signing pre-check.

* The list of builds for a model comes from the public ipsw.me API (read-only HTTPS GET).
* Downloads are accepted only from Apple's own download hosts, over HTTPS with certificate
  validation. The file is written as ``<name>.part`` and renamed only after its SHA-256 (or SHA-1)
  matches the published value; a mismatch deletes the partial file.
* Signing status from ipsw.me is a **hint**. Apple's signing server (TSS) decides during the update;
  a real TSS request needs the device's ECID and nonce and is left to pymobiledevice3.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

API = "https://api.ipsw.me/v4/device/{}?type=ipsw"
APPLE_HOSTS = {"updates.cdn-apple.com", "appldnld.apple.com", "secure-appldnld.apple.com", "updates-http.cdn-apple.com"}
USER_AGENT = "ios-update-helper/0.2"


@dataclass(frozen=True)
class CatalogBuild:
    product_type: str
    version: str
    build: str
    signed: bool
    url: str
    size: int | None
    sha1: str | None
    sha256: str | None

    @property
    def file_name(self) -> str:
        return Path(urlparse(self.url).path).name

    def to_dict(self) -> dict:
        return {"product_type": self.product_type, "version": self.version, "build": self.build,
                "signed_hint": self.signed, "file": self.file_name, "size": self.size}


def _get_json(url: str, timeout: float = 30.0) -> dict:
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # certificate validation stays on
        return json.loads(resp.read().decode("utf-8"))


def parse_catalog(product_type: str, data: dict) -> list[CatalogBuild]:
    out = []
    for fw in data.get("firmwares", []):
        url = fw.get("url") or ""
        if urlparse(url).hostname not in APPLE_HOSTS:
            continue
        out.append(CatalogBuild(product_type, str(fw.get("version")), str(fw.get("buildid")), bool(fw.get("signed")),
                                url, fw.get("filesize"), fw.get("sha1sum"), fw.get("sha256sum")))
    return out


def list_builds(product_type: str, fetch: Callable[[str], dict] = _get_json) -> list[CatalogBuild]:
    return parse_catalog(product_type, fetch(API.format(product_type)))


def signing_hint(product_type: str, version: str, build: str | None = None,
                 fetch: Callable[[str], dict] = _get_json) -> bool | None:
    """True/False according to ipsw.me, None if the build is unknown. Only a hint: TSS decides."""
    for b in list_builds(product_type, fetch):
        if b.version == version and (build is None or b.build == build):
            return b.signed
    return None


def download(build: CatalogBuild, target_dir: Path, progress: Callable[[int, int | None], None] | None = None,
             opener: Callable = urllib.request.urlopen, chunk: int = 1 << 20) -> Path:
    """Download and verify. Returns the final path. Raises ValueError on a digest mismatch."""
    if urlparse(build.url).scheme != "https" or urlparse(build.url).hostname not in APPLE_HOSTS:
        raise ValueError("Refusing to download firmware from a host that is not Apple's.")
    if not (build.sha256 or build.sha1):
        raise ValueError("No published checksum for this build: refusing to download it unverified.")
    target_dir.mkdir(parents=True, exist_ok=True)
    final = target_dir / build.file_name
    part = final.with_name(final.name + ".part")
    if final.exists():
        raise FileExistsError(f"{final.name} already exists. Verify it with 'iuh ipsw verify'.")
    h = hashlib.sha256() if build.sha256 else hashlib.sha1()
    req = urllib.request.Request(build.url, headers={"User-Agent": USER_AGENT})
    done = 0
    try:
        with opener(req, timeout=60) as resp, part.open("wb") as out:
            total = build.size or int(resp.headers.get("Content-Length") or 0) or None
            while True:
                data = resp.read(chunk)
                if not data:
                    break
                out.write(data)
                h.update(data)
                done += len(data)
                if progress:
                    progress(done, total)
        expected = (build.sha256 or build.sha1 or "").lower()
        if h.hexdigest() != expected:
            raise ValueError("The downloaded file does not match its published checksum. It was deleted.")
        os.replace(part, final)
        return final
    except BaseException:
        part.unlink(missing_ok=True)
        raise
