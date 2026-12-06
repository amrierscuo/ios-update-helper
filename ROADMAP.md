# Roadmap

## 0.2 (current)
- Apple Devices / iTunes log diagnostics (1109/WKMS, timeouts, TSS, storage, USB, firmware, filesystem)
- Data-preserving update through pymobiledevice3, bound to one identified device, under an exclusive lock
- Recovery Mode WinUSB watcher with a per-instance journal and rollback (Windows)
- Guided full backup, backup structure check, firmware download with checksum verification, preflight,
  post-update version check
- Local dashboard, anonymized reports, privacy scanner
- Windows installer (six languages) and portable build

## Next
- **First real-device runs of the integrated update path** and a compatibility table built from user reports
- Code signing for the installer, `iuh.exe` and `iuh-driverctl.exe`
- Translations of the dashboard and CLI messages (the installer and quick-start guides are already translated)
- More log patterns from user reports (error codes 9, 14, 4013, 4000)
- Optional decryption-free backup checks with stronger guarantees (for example comparing file sizes
  recorded in `Manifest.db`)

## Research
- Confirm or reject the CFNetwork TLS 1.3 hypothesis with packet captures ([note](docs/research/cfnetwork-tls-hypothesis.md))

## Out of scope
- Erase restores, downgrades, jailbreak, bypassing activation lock or any security feature
- Redistributing Apple software, firmware, libusb or third-party driver packages
