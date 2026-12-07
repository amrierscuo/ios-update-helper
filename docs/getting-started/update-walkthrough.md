# Update walkthrough

The full path from "the update failed" to "the device booted with its data".

1. **Do not panic and do not erase.** A device in Recovery Mode after a failed update still has its data
   in most cases. Do not choose *Restore* in Apple Devices/iTunes: that erases.
2. **Diagnose.** `iuh diagnose` reads the Apple Devices/iTunes logs and names the likely cause.
   See [common errors](../troubleshooting/common-errors.md).
3. **Backup.** If the device still boots, make a full local backup (Apple Devices, or
   `pymobiledevice3 backup2 backup --full <folder>`), then `iuh backup <folder>` must say *complete*.
   An unencrypted backup does not include passwords, Health and some app data; consider encryption.
   If the device is already in Recovery Mode, no new backup is possible: rely on existing ones.
4. **Firmware.** Download the IPSW for your exact model from Apple. `iuh ipsw verify FILE` checks that it
   is intact and contains an update identity; the update command checks that it supports your model.
5. **Network.** `iuh network` checks the Apple signing, key and download hosts (read-only).
6. **Drivers (Recovery Mode only).** One-time Zadig setup, then `iuh drivers prepare`.
   See [windows-drivers.md](windows-drivers.md).
7. **Update.** `iuh update --ipsw FILE --backup-confirmed`, or use the *Update* screen in
   `iuh dashboard`. Read the confirmation and type `yes`.
8. **Wait.** Phases: TSS → Recovery/iBEC → ramdisk → restore mode → WKMS key → system image →
   peripheral firmware → baseband → cryptex → finished. Some phases are silent for many minutes. The tool
   warns after 12 silent minutes but never interrupts. **Do not unplug the cable.**
9. **First boot.** After `Status 0` the device reboots and migrates data. This can take a long time with
   a progress bar on the device. Only then is the update really done.
10. **Verify and clean up.** Unlock the device, check photos, messages and apps. Then
    `iuh verify --expect-version X` confirms the iOS version the device reports (it does not check your
    data). Then `iuh drivers stop` and, if you want Apple Devices to handle Recovery Mode again,
    `iuh drivers rollback`.
    Keep the backup until you are satisfied.
11. **Report (optional).** `iuh report --out report.md` creates a report with identifiers removed that you can attach to
    an issue. Read it before sharing.
