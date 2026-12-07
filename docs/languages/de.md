# iOS Update Helper — Schnellstart

[English](../../README.md) · [Italiano](it.md) · [Français](fr.md) · Deutsch · [Español](es.md) · [日本語](ja.md)

Analysiert fehlgeschlagene iPhone/iPad-Updates unter Windows und führt, wenn Apple Geräte oder iTunes
nicht weiterkommen, ein **datenerhaltendes Update** mit
[pymobiledevice3](https://github.com/doronz88/pymobiledevice3) durch.

> **Status: frühe Version (0.2.0).** Die nur lesende Diagnose wurde mit echten Geräten verwendet. Update,
> Treiber und Backup sind durch automatische Tests abgedeckt, wurden aber **noch nicht mit einem echten
> Gerät ausgeführt**. Ein Update kann immer fehlschlagen: Erstellen Sie zuerst ein vollständiges Backup.
>
> Dies ist eine Kurzanleitung. Die vollständige Dokumentation, die Programmmeldungen und die Protokolle sind auf Englisch.

## Installation (Windows 10 1809+ / 11, 64 Bit)

- **Installationsprogramm:** Starten Sie `ios-update-helper-0.2.0-setup-x64.exe`. Es installiert nur für
  Ihren Benutzer, ohne Administratorrechte, und ändert keine Treiber. Öffnen Sie
  *iOS Update Helper dashboard* im Startmenü.
- **Portable Version:** ZIP entpacken; die Daten liegen in einem Ordner `data` neben `iuh.exe`.
- Die App **Apple Geräte** (Microsoft Store) oder iTunes wird für den Apple-USB-Treiber benötigt.

## Schritte

1. **Backup.** `iuh backup` listet vorhandene Backups; `iuh backup-create ORDNER` erstellt ein
   vollständiges Backup in einem leeren Ordner Ihrer Wahl; `iuh backup-verify ORDNER` prüft dessen Struktur.
2. **Diagnose.** `iuh diagnose` analysiert die Protokolle von Apple Geräte / iTunes (zum Beispiel Fehler 1109).
3. **Firmware.** `iuh ipsw scan` findet IPSW-Dateien; `iuh ipsw download` lädt einen Build von Apple und
   prüft die Prüfsumme.
4. **Prüfungen.** `iuh preflight --ipsw DATEI` prüft Gerät, Firmware, Netzwerk, Treiber und Sperre.
5. **Treiber für den Wiederherstellungsmodus** (nur wenn das Gerät im Wiederherstellungsmodus ist):
   einmalige Einrichtung mit Zadig, dann `iuh drivers prepare`. Rückgängig machen: `iuh drivers rollback`.
6. **Update ohne Löschen:** `iuh update --ipsw DATEI --backup-confirmed`, dann `yes` eingeben.
7. **Nach dem Update:** `iuh verify --expect-version X` und Fotos, Nachrichten und Apps selbst prüfen.

Alles ist auch im lokalen Dashboard verfügbar: `iuh dashboard`.

## Sicherheit

- Nur Update-Modus: `--no-erase` wird immer hinzugefügt, Löschen ist nicht möglich.
- Immer nur ein Vorgang (exklusive prozessübergreifende Sperre) und ein identifiziertes Gerät.
- Keine Änderung ohne ausdrückliche Bestätigung. Keine Änderungen an DNS, hosts-Datei, Firewall oder Proxy.
- Backups werden nie gelöscht. Berichte entfernen UDID, ECID, Seriennummer und Namen.
- Teilen Sie nie Rohprotokolle, sondern den Bericht von `iuh report`, der sie entfernt.

## Dokumentation (auf Englisch)

[Update-Anleitung](../getting-started/update-walkthrough.md) ·
[Windows-Treiber](../getting-started/windows-drivers.md) ·
[Sicherheitsmodell](../safety/safety-model.md) ·
[Häufige Fehler](../troubleshooting/common-errors.md) ·
[Fallstudie 1109](../case-studies/error-1109-wkms.md)

Nicht mit Apple Inc. verbunden oder von Apple unterstützt. Lizenz GPL-3.0-or-later.
