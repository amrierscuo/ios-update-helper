# Case study: error 1109 (06B4.0000) on Windows, recovered without data loss

All identifiers (serial number, UDID, ECID, names, paths) have been removed. Times are local times of
the original session and are only used to show the order of events.

## Setup

| Item | Value |
|---|---|
| Device | iPhone 14 (`iPhone14,7`), 128 GB, approximately 1.99 GB free before the attempt, iOS 26.0.1 |
| Target | iOS 27.2.1, IPSW downloaded from Apple |
| Computer | Windows 11, Apple Devices from the Microsoft Store `1.1792.39682.0`, `CFNetwork.dll 520.59.0.1` |
| Backup | full local backup of 65.31 GB (approximately 60.9 GiB) made before any attempt, kept until the end |

## What happened

1. The update started in Apple Devices. After the firmware was sent and the device entered restore mode,
   it failed with **1109**, fingerprint **06B4.0000**. A second attempt failed the same way. The phone
   stayed in Recovery Mode.
2. Both Apple Devices logs show the same sequence after checkpoint `0x6B4 await_system_image_invert_retry`:
   - three HTTP requests, each ending with `The request timed out. (kCFErrorDomainCFNetwork -1001)` and
     `httpResponseHeader is NULL`;
   - `WKMS: No authorization token available …` and
     `CFError … code:1109 description:Error retrieving WKMS decryption key`;
   - only **afterwards** the USB sockets close (`recv … failed: 10058`, `send … failed: 10054`).
     The USB drop is a consequence, not the cause.
3. Storage checks, chip firmware, Apple signing (TSS) and basic network reachability were all fine.

## Investigation (read-only)

- The Apple Devices log does not print the URL it requested. That the failing request was the key
  download is inferred from the error text and from step 4 below.
- A successful update of a different device (iPhone SE) with the same Apple Devices version contained
  **no** key request at all. Its success therefore says nothing about the key download path.
- A single manual HTTPS request showed that `wkms-public.apple.com` answered with a 301 redirect to
  `fcs-keys-pub-prod.cdn-apple.com`, which answered 200 quickly. No further key requests were made
  by hand.

## Recovery with pymobiledevice3

pymobiledevice3 `restore update` (which keeps user data, `--no-erase`) was used instead of Apple Devices.

> **Which code did this.** The recovery was done with **one-off manual scripts**, not with this
> application: a polling PowerShell loop that forced the WinUSB driver onto the hardware ID (since
> replaced, see [technical assessment](../architecture/technical-assessment.md)) and a small Python
> wrapper that applied the reconnect fix to pymobiledevice3 11.70.0. iOS Update Helper was written
> afterwards from those lessons. Its update path (`iuh update`) has unit and mocked-process tests only and
> **has not yet been run against a real device**; see [compatibility](../compatibility.md).

Two Windows problems had to be solved first:

1. **Recovery Mode driver.** pymobiledevice3 talks to a Recovery Mode device through libusb, which needs
   WinUSB on `USB\VID_05AC&PID_1281`. Windows binds `usbccgp` again every time the device re-enumerates
   (iBoot → iBEC). Solution: create the WinUSB package once with Zadig, then re-apply it to each new
   Recovery Mode instance as it appears. This project does that with an event-driven watcher that only
   touches that device. (The manual script used for this recovery polled and forced the driver onto every
   matching device; the application replaces it with a per-instance, journaled binding.)
2. **Stale USB handle after iBEC.** Without closing the old handle, pymobiledevice3 waited forever for the
   device to come back. Solution: close it with a time limit and wait a few seconds for Windows to bind the
   driver before reconnecting (`restore/reconnect.py`).

Then the update ran end to end:

| Time | Phase |
|---|---|
| 16:53:21 | TSS (signing) |
| 16:53:44 | Ramdisk sent |
| 16:54:09 | Restore mode |
| 16:54:41 | Device asks for the WKMS key as a `URLAsset`; pymobiledevice3 fetches it with Python `requests` (OpenSSL) and hands it over without errors; system image transfer starts |
| 16:54:51 | Baseband |
| 16:59:11 | Cryptex |
| 17:03:23 | `Status: 0`, exit code 0 |

The phone booted into iOS 27.2.1 and photos, messages and app data were present (checked by hand by
the owner; no automated data verification was done).

## Conclusions

- **Confirmed by the logs:** 1109 here means the system image decryption key (WKMS) could not be
  downloaded by Apple Devices. Space, USB, signing and server reachability were not the cause. From the
  same computer and network a different HTTPS client (OpenSSL) obtained the key immediately.
- **Likely, not proven:** the problem is in Apple Devices' HTTPS stack (CFNetwork) talking to the CDN
  host after the redirect. This matches the case published by
  [protomi](https://github.com/protomi/apple-devices-windows-ipad-update-tmp-fix).
- **Unconfirmed hypothesis:** the precise mechanism (TLS 1.3 session tickets arriving in the same packet
  as the HTTP response). No network capture exists. See
  [research/cfnetwork-tls-hypothesis.md](../research/cfnetwork-tls-hypothesis.md).

## What the tool does with this knowledge

- `iuh diagnose` recognises this pattern automatically and marks the USB disconnection as a consequence.
- `iuh update` runs the same pymobiledevice3 path with the driver watcher and the reconnect fix, in update
  mode only, bound to one identified device, after explicit confirmation. This integrated path is tested
  with mocks only so far.
- The tool does **not** apply the hosts-file and TCP relay workaround proposed elsewhere: it changes
  system networking and is not needed when pymobiledevice3 fetches the key itself.
