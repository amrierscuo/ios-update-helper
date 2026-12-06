# Windows drivers for Recovery Mode

## Why this is needed

| Device state | USB ID | Driver Windows uses | What pymobiledevice3 needs |
|---|---|---|---|
| Normal (iOS running) | `05AC:12A8` (varies) | Apple Mobile Device USB | Apple driver (usbmux) |
| Recovery Mode | `05AC:1281` | `usbccgp` (generic composite) | **WinUSB** (libusb) |
| Restore / update in progress | `05AC:12AC` | Apple Mobile Device USB | Apple driver (usbmux) |
| DFU | `05AC:1227` | – | not used by this tool |

During an update the device leaves and re-enters Recovery Mode (iBoot → iBEC). Each time, Windows binds
`usbccgp` again, so the WinUSB driver must be re-applied to the new instance within seconds.

## One-time setup with Zadig

This project does not ship driver packages. Create one with Zadig (libwdi):

1. Install Apple Devices (Microsoft Store) or iTunes so the Apple driver for normal and restore mode is
   present.
2. Put the device in Recovery Mode (for iPhone 8 and later: volume up, volume down, hold the side button
   until the computer-and-cable screen appears).
3. Download [Zadig](https://zadig.akeo.ie/) and run it.
4. *Options → List All Devices*, and untick *Ignore Hubs or Composite Parents*.
5. Select **Apple Mobile Device (Recovery Mode) (Composite Parent)**, USB ID **05AC 1281**.
   Do not pick an interface (`Interface 0`) and do not pick any other Apple device.
6. Choose **WinUSB** and press *Replace Driver* once.

`iuh drivers status` should now list one `winusb_packages` entry.

## libusb (Recovery Mode only)

In Recovery Mode pymobiledevice3 talks to the device through **libusb-1.0**. iOS Update Helper does not
ship it. Get the official Windows binaries from [libusb.info](https://libusb.info) (64-bit
`libusb-1.0.dll`) and put the DLL in **one** of these places:

- next to `iuh.exe` (installed or portable build),
- `%LOCALAPPDATA%\ios-update-helper\libusb\` (or `data\libusb\` in the portable build),
- any folder on `PATH`.

`iuh preflight` and `iuh drivers status` report whether it was found.

## During the update

```powershell
iuh drivers prepare     # asks for confirmation, then UAC; starts the watcher for 90 minutes
iuh update --ipsw C:\path\to\firmware.ipsw --backup-confirmed
iuh drivers stop        # when the update has finished
```

The watcher (`Watch-RecoveryDevice.ps1`, installed with the program) listens for Plug and Play arrivals through the
native helper (`iuh-driverctl watch`) and binds WinUSB to each new `05AC:1281` composite parent with
`iuh-driverctl install` (`DiInstallDevice`, one instance only). Before each change it writes the
instance's current driver (service and INF) to the journal
`%LOCALAPPDATA%\ios-update-helper\driver-journal.jsonl`, then records whether the change succeeded.
There is no fallback that forces the driver onto every device with the same hardware ID: if the native
helper is missing, the watcher refuses to start. It logs to
`%LOCALAPPDATA%\ios-update-helper\watcher.log` with device instance IDs redacted.

The watcher, rollback and package removal are refused while an update or backup is running.

## Undo

```powershell
iuh drivers rollback
```

This undoes exactly the bindings recorded in the journal, one instance at a time: first with
`DiRollbackDriver` (back to the driver the instance had before), otherwise by removing the device node
(`pnputil /remove-device`) so Windows re-detects it with its default driver on the next connection. Each
undo is journaled too. Driver packages are kept, including any that existed before.

To also remove the WinUSB package that Zadig created (you will need Zadig again for a future recovery
with this tool):

```powershell
iuh drivers status                       # shows the package name, for example oem42.inf
iuh drivers remove-package oem42.inf
```

Only packages listed by `iuh drivers status` as WinUSB packages for `05AC:1281` are accepted. Nothing is
removed automatically.

## If something goes wrong

- *"No WinUSB package … was found"*: repeat the Zadig steps above with the device in Recovery Mode.
- The device is stuck waiting after iBEC: check `watcher.log`; the watcher must be running before the
  update starts.
- Apple Devices no longer sees the device in Recovery Mode: run `iuh drivers rollback`, then reconnect
  the device.
- `iuh status` exits with code 11 while journaled driver changes are still in place.
