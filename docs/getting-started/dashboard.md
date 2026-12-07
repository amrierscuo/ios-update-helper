# Dashboard

```powershell
iuh dashboard
```

Opens `http://127.0.0.1:<port>/` in the default browser. The page only works with the link printed in
the console (it carries a session token) and only from this computer.

| Screen | Content | Changes anything? |
|---|---|---|
| Overview | device model and iOS version, USB mode and bound driver, backups, IPSW files, Apple service checks, Windows driver state | no |
| Update | start a data-preserving update (after confirmation), or follow an existing pymobiledevice3 log; phase timeline, real percentages, event list | only after confirmation |
| Diagnose | analysis of the Apple Devices / iTunes logs on this computer | no |
| Drivers | start/stop the Recovery Mode watcher, remove WinUSB packages | only after confirmation (administrator) |
| Report | Markdown report with identifiers removed, copy button | no |

Percentages are shown only when the device or pymobiledevice3 reports them. Otherwise only the current
phase is highlighted: the tool does not invent progress.

Light and dark mode follow the system setting.
