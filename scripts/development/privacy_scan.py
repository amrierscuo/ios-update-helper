"""Fails when the repository contains personal or device-identifying data.

Usage:
    python scripts/development/privacy_scan.py [--terms FILE]

* Applies the same rules as the report sanitizer (UDID, ECID, serial numbers, IMEI, tokens, e-mail
  addresses, user profile paths, ...).
* ``--terms FILE`` adds private words that must never appear (your name, device names, real
  identifiers). Keep that file OUTSIDE the repository; one term per line.
* The local Windows user name and computer name are always added.
* A line containing ``privacy-scan: allow`` is skipped; a file containing ``privacy-scan: allow-file``
  is skipped entirely (used by the sanitizer tests, whose identifiers are invented).
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.path.abspath(__file__)).parents[2]
sys.path.insert(0, str(ROOT / "src"))

from ios_update_helper.reporting.sanitize import _local_names, find_identifiers  # noqa: E402

TEXT_SUFFIXES = {".py", ".md", ".txt", ".ps1", ".psm1", ".psd1", ".cpp", ".h", ".rc", ".manifest", ".cmd", ".bat",
                 ".toml", ".json", ".yml", ".yaml", ".ts", ".mjs", ".js", ".html", ".css", ".svg", ".iss", ".spec",
                 ".log", ".cfg", ".ini", ".gitignore", ".gitattributes", ""}
SKIP_DIRS = {".git", "build", "dist", "node_modules", "__pycache__", ".venv", "venv"}
# Hosts and words that look like identifiers but are public.
ALLOW = re.compile(r"(?i)noreply@anthropic\.com|@example\.(org|com)|contributor-covenant")


def _long(p: Path) -> Path:
    """Allow paths longer than MAX_PATH on Windows without changing system settings."""
    s = str(p)
    return Path("\\\\?\\" + s) if os.name == "nt" and len(s) >= 240 and not s.startswith("\\\\") else p


def candidate_files() -> list[Path]:
    try:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.splitlines()
        files = [ROOT / f for f in out]
    except Exception:
        files = [p for p in ROOT.rglob("*") if p.is_file()]
    return [f for f in files if not (set(f.relative_to(ROOT).parts) & SKIP_DIRS)
            and (f.suffix.lower() in TEXT_SUFFIXES or f.name in {"LICENSE"})]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--terms", type=Path, help="file with private terms (keep it outside the repository)")
    args = ap.parse_args()
    terms = list(_local_names())
    if args.terms:
        terms += [t.strip() for t in args.terms.read_text(encoding="utf-8").splitlines() if t.strip()]
    term_rx = [re.compile(re.escape(t), re.I) for t in terms if len(t) >= 3]

    problems = 0
    files = candidate_files()
    for f in files:
        rel = f.relative_to(ROOT).as_posix()
        if f.name == "LICENSE":
            continue
        try:
            text = _long(f).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            print(f"{rel}: binary or unreadable file in a text location")
            problems += 1
            continue
        if "privacy-scan: allow-file" in text:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if "privacy-scan: allow" in line:
                continue
            hits = [(r, m) for r, m in find_identifiers(line) if not ALLOW.search(m)]
            hits += [("private-term", "<term>") for rx in term_rx if rx.search(line)]
            for rule, match in hits:
                shown = match if rule != "private-term" else match
                print(f"{rel}:{n}: {rule}: {shown[:60]}")
                problems += 1
    binaries = [f.relative_to(ROOT).as_posix() for f in ROOT.rglob("*.exe")
                if not (set(f.relative_to(ROOT).parts) & SKIP_DIRS)]
    print(f"Scanned {len(files)} files: {problems} problem(s).")
    if binaries:
        print("Note: built binaries present (must stay untracked): " + ", ".join(binaries))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
