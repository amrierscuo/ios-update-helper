# PyInstaller spec: one-folder Windows build of the CLI and dashboard.
# Build with:  pyinstaller --noconfirm scripts/build/ios-update-helper.spec
# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

root = Path(SPECPATH).parents[1]
src = root / "src" / "ios_update_helper"

# Same relative layout as the installed package, so core/paths.py finds everything when frozen.
datas = [(str(src / "web" / "static"), "ios_update_helper/web/static"),
         (str(src / "windows" / "ps"), "ios_update_helper/windows/ps"),
         (str(root / "LICENSE"), "."),
         (str(root / "THIRD_PARTY_NOTICES.md"), ".")]
binaries = [(str(p), "ios_update_helper/bin") for p in (src / "bin").glob("*.exe")]
hidden = []
for pkg in ("pymobiledevice3",):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hidden += h

a = Analysis([str(src / "__main__.py")], pathex=[str(root / "src")], datas=datas, binaries=binaries,
             hiddenimports=hidden + ["ios_update_helper.restore.pmd3_entry",
                                     "ios_update_helper.restore.instrument",
                                     "ios_update_helper.backup.create"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="iuh", console=True,
          version=None, uac_admin=False)
coll = COLLECT(exe, a.binaries, a.datas, name="ios-update-helper")
