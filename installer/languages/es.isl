; iOS Update Helper installer messages: Español.
; SPDX-License-Identifier: GPL-3.0-or-later
; Loaded after the Inno Setup translation for the same language (see ios-update-helper.iss).

[CustomMessages]
TypeFull=Instalación completa
TypeCompact=Instalación compacta (sin asistente de controladores ni guías)
TypeCustom=Instalación personalizada
CompProgram=iOS Update Helper (obligatorio)
CompDriverHelper=Asistente de controladores del modo de recuperación (iuh-driverctl.exe, solo se usa si inicias la vigilancia de controladores)
CompDocs=Guías de inicio rápido
IconDashboard=Panel de iOS Update Helper
IconDashboardComment=Abre el panel local en el navegador
IconPrompt=Símbolo del sistema de iOS Update Helper
IconDocs=Guía de inicio rápido
QuickStartFile=es.md
RunDiagnostics=Mostrar el diagnóstico de controladores (solo lectura, no cambia nada)
RunDashboard=Abrir el panel ahora
PrereqTitle=Comprobando el equipo
PrereqSubtitle=Requisitos encontrados en este equipo.
PrereqIntro=El instalador no cambia nada de lo siguiente. Los elementos marcados con [!] se pueden resolver más adelante; el programa explica qué falta cuando lo usas.
PrereqWindows=Windows: %1
PrereqArch=Windows de 64 bits
PrereqPowerShell=Windows PowerShell %1 (lo usa la vigilancia opcional de controladores)
PrereqPowerShellMissing=No se encontró Windows PowerShell 5.1. La vigilancia opcional de controladores del modo de recuperación lo necesita.
PrereqApple=Controlador USB de Apple encontrado (app Dispositivos Apple o iTunes)
PrereqAppleMissing=No se encontró el controlador USB de Apple. Instala la app Dispositivos Apple desde Microsoft Store (o iTunes) para que Windows pueda comunicarse con el iPhone o iPad.
PrereqDisk=Espacio en disco: un archivo de firmware (IPSW) ocupa 6-10 GB y una copia de seguridad completa aproximadamente lo mismo que los datos del dispositivo. Ambos se guardan solo en carpetas que tú eliges.
PrereqNoDrivers=Este instalador nunca instala, sustituye ni elimina controladores.
UpgradeFrom=La versión %1 está instalada y se actualizará. Se conservan los ajustes, el registro de controladores y los registros de actualización.
Downgrade=Ya hay instalada una versión más reciente (%1). ¿Instalar de todos modos esta versión anterior?
BusyInstall=Hay una actualización o copia de seguridad en curso en iOS Update Helper. Espera a que termine y vuelve a ejecutar el instalador.
BusyUninstall=Hay una actualización o copia de seguridad en curso en iOS Update Helper. Espera a que termine antes de desinstalar.
PendingDrivers=Los cambios de controladores hechos por la vigilancia del modo de recuperación siguen aplicados. Antes de desinstalar, abre el panel y elige «Undo driver changes» (o ejecuta: iuh drivers rollback).%n%n¿Desinstalar de todos modos?
DataKept=Tus datos se han conservado: %1 (registro de controladores y registros de actualización). Los archivos de firmware y las copias de seguridad están en las carpetas que elegiste y no se han tocado. Elimínalos tú si ya no los necesitas.
