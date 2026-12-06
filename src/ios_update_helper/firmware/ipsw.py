"""Find, inspect and verify IPSW firmware files that are already on the computer. Read-only."""
from __future__ import annotations

import hashlib
import os
import plistlib
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable


@dataclass
class Ipsw:
    path: Path
    size: int
    product_version: str | None = None
    build_version: str | None = None
    supported_product_types: list[str] = field(default_factory=list)
    has_update_identity: bool = False     # contains a non-erase BuildIdentity
    error: str | None = None

    def supports(self, product_type: str) -> bool:
        return product_type in self.supported_product_types

    def to_dict(self) -> dict:
        return {"file": self.path.name, "size": self.size, "product_version": self.product_version,
                "build_version": self.build_version, "supported_product_types": self.supported_product_types,
                "has_update_identity": self.has_update_identity, "error": self.error}


def inspect_ipsw(path: Path) -> Ipsw:
    path = Path(path)
    info = Ipsw(path, path.stat().st_size)
    try:
        with zipfile.ZipFile(path) as z:
            manifest = plistlib.loads(z.read("BuildManifest.plist"))
    except (zipfile.BadZipFile, KeyError, OSError, plistlib.InvalidFileException) as exc:
        info.error = f"Not a readable IPSW: {exc.__class__.__name__}"
        return info
    info.product_version = manifest.get("ProductVersion")
    info.build_version = manifest.get("ProductBuildVersion")
    info.supported_product_types = list(manifest.get("SupportedProductTypes", []))
    for identity in manifest.get("BuildIdentities", []):
        behavior = identity.get("Info", {}).get("RestoreBehavior")
        if behavior == "Update":
            info.has_update_identity = True
    return info


def default_search_dirs() -> list[Path]:
    dirs = []
    local = os.environ.get("LOCALAPPDATA", "")
    for pkg in (Path(local) / "Packages").glob("AppleInc.AppleDevices_*"):
        dirs.append(pkg / "LocalCache/Roaming/Apple/AMPDevicesAgent/iPhone Software Updates")
        dirs.append(pkg / "LocalCache/Roaming/Apple/AMPDevicesAgent/iPad Software Updates")
    appdata = os.environ.get("APPDATA", "")
    dirs += [Path(appdata) / "Apple Computer/iTunes/iPhone Software Updates",
             Path(appdata) / "Apple Computer/iTunes/iPad Software Updates",
             Path.home() / "Downloads"]
    return [d for d in dirs if d.is_dir()]


def scan(dirs: list[Path] | None = None, max_depth: int = 2) -> list[Ipsw]:
    found = []
    for base in dirs or default_search_dirs():
        base_depth = len(base.parts)
        for root, subdirs, files in os.walk(base):
            if len(Path(root).parts) - base_depth >= max_depth:
                subdirs.clear()
            for f in files:
                if f.lower().endswith(".ipsw"):
                    found.append(inspect_ipsw(Path(root) / f))
    return found


def file_digest(path: Path, algorithm: str = "sha1", progress: Callable[[int, int], None] | None = None) -> str:
    """Stream the file; ``progress(done, total)`` is called about every 64 MiB."""
    h = hashlib.new(algorithm)
    total = Path(path).stat().st_size
    done = 0
    with open(path, "rb") as f:
        while chunk := f.read(8 * 1024 * 1024):
            h.update(chunk)
            done += len(chunk)
            if progress and done % (64 * 1024 * 1024) < len(chunk):
                progress(done, total)
    return h.hexdigest()


def verify(path: Path, expected_sha1: str | None = None) -> tuple[bool, str]:
    """Structural check always; digest check when an expected SHA-1 is known (e.g. from Apple's catalog)."""
    info = inspect_ipsw(path)
    if info.error:
        return False, info.error
    try:
        with zipfile.ZipFile(path) as z:
            bad = z.testzip() if expected_sha1 is None else None
    except zipfile.BadZipFile as exc:
        return False, str(exc)
    if bad:
        return False, f"Corrupt member inside IPSW: {bad}"
    if expected_sha1:
        actual = file_digest(path)
        if actual.lower() != expected_sha1.lower():
            return False, "SHA-1 does not match the expected value."
        return True, "Structure and SHA-1 verified."
    return True, "Structure verified (every member CRC checked). No reference SHA-1 was provided."
