; iOS Update Helper installer messages: Deutsch.
; SPDX-License-Identifier: GPL-3.0-or-later
; Loaded after the Inno Setup translation for the same language (see ios-update-helper.iss).

[CustomMessages]
TypeFull=Vollständige Installation
TypeCompact=Kompakte Installation (ohne Treiber-Hilfsprogramm und Anleitungen)
TypeCustom=Benutzerdefinierte Installation
CompProgram=iOS Update Helper (erforderlich)
CompDriverHelper=Treiber-Hilfsprogramm für den Wiederherstellungsmodus (iuh-driverctl.exe, nur verwendet, wenn Sie die Treiberüberwachung starten)
CompDocs=Schnellstart-Anleitungen
IconDashboard=iOS Update Helper Dashboard
IconDashboardComment=Öffnet das lokale Dashboard im Browser
IconPrompt=iOS Update Helper Eingabeaufforderung
IconDocs=Schnellstart-Anleitung
QuickStartFile=de.md
RunDiagnostics=Treiberdiagnose anzeigen (nur lesend, ändert nichts)
RunDashboard=Dashboard jetzt öffnen
PrereqTitle=Computer wird geprüft
PrereqSubtitle=Auf diesem Computer gefundene Voraussetzungen.
PrereqIntro=Das Setup ändert nichts von dem Folgenden. Mit [!] markierte Punkte lassen sich später beheben; das Programm erklärt bei der Verwendung, was fehlt.
PrereqWindows=Windows: %1
PrereqArch=64-Bit-Windows
PrereqPowerShell=Windows PowerShell %1 (für die optionale Treiberüberwachung)
PrereqPowerShellMissing=Windows PowerShell 5.1 wurde nicht gefunden. Die optionale Treiberüberwachung für den Wiederherstellungsmodus benötigt es.
PrereqApple=Apple-USB-Treiber gefunden (App Apple Geräte oder iTunes)
PrereqAppleMissing=Apple-USB-Treiber nicht gefunden. Installieren Sie die App Apple Geräte aus dem Microsoft Store (oder iTunes), damit Windows mit dem iPhone oder iPad kommunizieren kann.
PrereqDisk=Speicherplatz: Eine Firmware-Datei (IPSW) braucht 6-10 GB, ein vollständiges Backup etwa so viel wie die Daten auf dem Gerät. Beides wird nur in Ordnern gespeichert, die Sie auswählen.
PrereqNoDrivers=Dieses Setup installiert, ersetzt oder entfernt niemals Treiber.
UpgradeFrom=Version %1 ist installiert und wird aktualisiert. Ihre Einstellungen, das Treiberjournal und die Update-Protokolle bleiben erhalten.
Downgrade=Eine neuere Version (%1) ist bereits installiert. Diese ältere Version trotzdem installieren?
BusyInstall=In iOS Update Helper läuft ein Update oder Backup. Warten Sie, bis es abgeschlossen ist, und starten Sie das Setup dann erneut.
BusyUninstall=In iOS Update Helper läuft ein Update oder Backup. Warten Sie vor der Deinstallation, bis es abgeschlossen ist.
PendingDrivers=Von der Überwachung des Wiederherstellungsmodus vorgenommene Treiberänderungen sind noch aktiv. Öffnen Sie vor der Deinstallation das Dashboard und wählen Sie „Undo driver changes“ (oder führen Sie aus: iuh drivers rollback).%n%nTrotzdem deinstallieren?
DataKept=Ihre Daten wurden behalten: %1 (Treiberjournal und Update-Protokolle). Firmware-Dateien und Backups liegen in den von Ihnen gewählten Ordnern und wurden nicht verändert. Löschen Sie sie selbst, wenn Sie sie nicht mehr benötigen.
