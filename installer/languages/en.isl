; iOS Update Helper installer messages: English.
; SPDX-License-Identifier: GPL-3.0-or-later
; Loaded after the Inno Setup translation for the same language (see ios-update-helper.iss).

[CustomMessages]
TypeFull=Full installation
TypeCompact=Compact installation (no driver helper, no guides)
TypeCustom=Custom installation
CompProgram=iOS Update Helper (required)
CompDriverHelper=Recovery Mode driver helper (iuh-driverctl.exe, used only when you start the driver watcher)
CompDocs=Quick-start guides
IconDashboard=iOS Update Helper dashboard
IconDashboardComment=Open the local dashboard in your browser
IconPrompt=iOS Update Helper command prompt
IconDocs=Quick-start guide
QuickStartFile=en.md
RunDiagnostics=Show driver diagnostics (read-only, changes nothing)
RunDashboard=Open the dashboard now
PrereqTitle=Checking your computer
PrereqSubtitle=Requirements found on this computer.
PrereqIntro=Nothing below is changed by the installer. Items marked [!] can be fixed later; the program explains what is missing when you use it.
PrereqWindows=Windows: %1
PrereqArch=64-bit Windows
PrereqPowerShell=Windows PowerShell %1 (used by the optional driver watcher)
PrereqPowerShellMissing=Windows PowerShell 5.1 was not found. The optional Recovery Mode driver watcher needs it.
PrereqApple=Apple USB driver found (Apple Devices app or iTunes)
PrereqAppleMissing=Apple USB driver not found. Install the Apple Devices app from the Microsoft Store (or iTunes) so Windows can talk to the iPhone or iPad.
PrereqDisk=Disk space: a firmware file (IPSW) needs 6-10 GB and a full backup needs about as much space as the data on the device. Both are stored only in folders you choose.
PrereqNoDrivers=This installer never installs, replaces or removes drivers.
UpgradeFrom=Version %1 is installed and will be upgraded. Your settings, driver journal and update logs are kept.
Downgrade=A newer version (%1) is already installed. Install this older version anyway?
BusyInstall=An update or backup is running in iOS Update Helper. Wait until it has finished, then run the installer again.
BusyUninstall=An update or backup is running in iOS Update Helper. Wait until it has finished before uninstalling.
PendingDrivers=Driver changes made by the Recovery Mode watcher are still in place. Before uninstalling, open the dashboard and choose 'Undo driver changes' (or run: iuh drivers rollback).%n%nUninstall anyway?
DataKept=Your data was kept: %1 (driver journal and update logs). Firmware files and backups are stored in the folders you chose and were not touched. Delete them yourself if you no longer need them.
