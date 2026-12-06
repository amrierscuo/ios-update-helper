; iOS Update Helper installer messages: Italiano.
; SPDX-License-Identifier: GPL-3.0-or-later
; Loaded after the Inno Setup translation for the same language (see ios-update-helper.iss).

[CustomMessages]
TypeFull=Installazione completa
TypeCompact=Installazione compatta (senza helper driver e senza guide)
TypeCustom=Installazione personalizzata
CompProgram=iOS Update Helper (obbligatorio)
CompDriverHelper=Helper driver per la modalità di recupero (iuh-driverctl.exe, usato solo se avvii il watcher dei driver)
CompDocs=Guide rapide
IconDashboard=Dashboard di iOS Update Helper
IconDashboardComment=Apre la dashboard locale nel browser
IconPrompt=Prompt dei comandi di iOS Update Helper
IconDocs=Guida rapida
QuickStartFile=it.md
RunDiagnostics=Mostra la diagnostica dei driver (sola lettura, non modifica nulla)
RunDashboard=Apri subito la dashboard
PrereqTitle=Verifica del computer
PrereqSubtitle=Requisiti trovati su questo computer.
PrereqIntro=Il programma di installazione non modifica nulla di quanto segue. Le voci contrassegnate con [!] si possono sistemare in seguito; il programma spiega cosa manca quando lo usi.
PrereqWindows=Windows: %1
PrereqArch=Windows a 64 bit
PrereqPowerShell=Windows PowerShell %1 (usato dal watcher dei driver, opzionale)
PrereqPowerShellMissing=Windows PowerShell 5.1 non trovato. Serve al watcher opzionale dei driver per la modalità di recupero.
PrereqApple=Driver USB Apple trovato (app Dispositivi Apple o iTunes)
PrereqAppleMissing=Driver USB Apple non trovato. Installa l'app Dispositivi Apple dal Microsoft Store (o iTunes) perché Windows possa comunicare con iPhone o iPad.
PrereqDisk=Spazio su disco: un file firmware (IPSW) richiede 6-10 GB e un backup completo circa lo spazio occupato dai dati del dispositivo. Entrambi vengono salvati solo nelle cartelle che scegli tu.
PrereqNoDrivers=Questo programma di installazione non installa, sostituisce né rimuove mai driver.
UpgradeFrom=È installata la versione %1, che verrà aggiornata. Impostazioni, registro dei driver e log degli aggiornamenti vengono conservati.
Downgrade=È già installata una versione più recente (%1). Installare comunque questa versione precedente?
BusyInstall=In iOS Update Helper è in corso un aggiornamento o un backup. Attendi che finisca, poi riavvia l'installazione.
BusyUninstall=In iOS Update Helper è in corso un aggiornamento o un backup. Attendi che finisca prima di disinstallare.
PendingDrivers=Le modifiche ai driver fatte dal watcher della modalità di recupero sono ancora attive. Prima di disinstallare, apri la dashboard e scegli 'Undo driver changes' (oppure esegui: iuh drivers rollback).%n%nDisinstallare comunque?
DataKept=I tuoi dati sono stati conservati: %1 (registro dei driver e log degli aggiornamenti). File firmware e backup si trovano nelle cartelle che hai scelto e non sono stati toccati. Eliminali tu se non ti servono più.
