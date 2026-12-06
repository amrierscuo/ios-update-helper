# Common errors

`iuh diagnose` recognises these patterns in Apple Devices / iTunes updater logs. "Consequence" findings
happened after the primary failure and are not its cause.

| Diagnosis id | Typical log lines | Meaning | What to do |
|---|---|---|---|
| `wkms_key_retrieval` | `Error retrieving WKMS decryption key`, error **1109**, fingerprint `06B4.0000` | Apple Devices could not download the system image decryption key | Use the pymobiledevice3 path (`iuh update`). See the [case study](../case-studies/error-1109-wkms.md). |
| `network_timeout` | `kCFErrorDomainCFNetwork -1001`, `httpResponseHeader is NULL` | HTTP requests got no response | `iuh network`; try another network. Often appears together with 1109. |
| `firmware_signing` | TSS errors, 3194 | Apple no longer signs this firmware for the device, or the request was refused | Use the currently signed iOS version. Downgrades are not possible. |
| `insufficient_storage` | `not enough space`, `ENOSPC` | Device or computer is out of space | Free space on the computer; an update in place needs some free space on the device too. |
| `usb_communication` | `recv … failed: 10054/10058/10060`, `closed with explicit RST` | USB connection lost | If it is a consequence, ignore it. Otherwise change cable/port (rear port, no hub). |
| `driver_reassignment` | device waits forever after iBEC (pymobiledevice3) | Windows bound `usbccgp` again | [windows-drivers.md](../getting-started/windows-drivers.md) |
| `firmware_verification` | digest mismatch, bad zip | IPSW corrupt or incomplete | Download it again; `iuh ipsw verify`. |
| `filesystem` | ASR / APFS errors | Device-side write/verify error | Retry once in update mode; if it repeats, seek repair. Do not erase before backing up. |

## Other situations

- **Device not detected:** use a data cable, unlock the device and tap *Trust*. In Recovery Mode the
  device is not visible to `iuh devices` in normal mode, only as USB `05AC:1281`.
- **Update stopped with a non-zero status in pymobiledevice3:** the tool does not retry. Read the last
  phase in the dashboard and the log, then open an issue with `iuh report`.
- **Stuck on Apple logo with progress bar after Status 0:** that is the first boot and data migration.
  Wait; it can take long on full devices.
