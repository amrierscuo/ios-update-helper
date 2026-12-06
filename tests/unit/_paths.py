import plistlib
import zipfile
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def make_ipsw(path: Path, behaviors=("Erase", "Update"), models=("iPhone14,7",), version="27.2.1",
              build="24C101") -> Path:
    """A tiny structurally valid IPSW (BuildManifest only) for tests."""
    manifest = {
        "ProductVersion": version, "ProductBuildVersion": build,
        "SupportedProductTypes": list(models),
        "BuildIdentities": [{"Info": {"RestoreBehavior": b, "Variant": f"Customer {b}"}} for b in behaviors],
    }
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("BuildManifest.plist", plistlib.dumps(manifest))
        z.writestr("Restore.plist", plistlib.dumps({}))
    return path
