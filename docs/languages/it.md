# iOS Update Helper — guida rapida

[English](../../README.md) · Italiano · [Français](fr.md) · [Deutsch](de.md) · [Español](es.md) · [日本語](ja.md)

Diagnostica gli aggiornamenti di iPhone/iPad falliti su Windows e, quando Dispositivi Apple o iTunes non
riescono a completarli, esegue un **aggiornamento che conserva i dati** con
[pymobiledevice3](https://github.com/doronz88/pymobiledevice3).

> **Stato: versione iniziale (0.2.0).** La diagnostica in sola lettura è stata usata su dispositivi reali.
> Aggiornamento, driver e backup integrati sono coperti da test automatici ma **non sono ancora stati
> eseguiti su un dispositivo reale**. Un aggiornamento può sempre fallire: fai prima un backup completo.
>
> Questa è una guida rapida. La documentazione completa, i messaggi del programma e i log sono in inglese.

## Installazione (Windows 10 1809+ / 11, 64 bit)

- **Installer:** esegui `ios-update-helper-0.2.0-setup-x64.exe`. Installa solo per il tuo utente, senza
  diritti di amministratore, e non modifica alcun driver. Apri *iOS Update Helper dashboard* dal menu Start.
- **Versione portatile:** estrai lo ZIP; i dati restano in una cartella `data` accanto a `iuh.exe`.
- Serve l'app **Dispositivi Apple** (Microsoft Store) o iTunes, per il driver USB Apple.

## Passi

1. **Backup.** `iuh backup` elenca i backup esistenti; `iuh backup-create CARTELLA` crea un backup completo
   in una cartella vuota scelta da te; `iuh backup-verify CARTELLA` ne controlla la struttura.
2. **Diagnosi.** `iuh diagnose` analizza i log di Dispositivi Apple / iTunes (per esempio l'errore 1109).
3. **Firmware.** `iuh ipsw scan` trova i file IPSW; `iuh ipsw download` scarica una build da Apple e ne
   verifica il checksum.
4. **Controlli.** `iuh preflight --ipsw FILE` verifica dispositivo, firmware, rete, driver e blocco.
5. **Driver per la modalità di recupero** (solo se il dispositivo è in modalità di recupero): configurazione
   una tantum con Zadig, poi `iuh drivers prepare`. Per annullare: `iuh drivers rollback`.
6. **Aggiornamento senza cancellazione:** `iuh update --ipsw FILE --backup-confirmed`, poi digita `yes`.
7. **Dopo l'aggiornamento:** `iuh verify --expect-version X` e controlla a mano foto, messaggi e app.

Tutto è disponibile anche nella dashboard locale: `iuh dashboard`.

## Sicurezza

- Solo modalità aggiornamento: `--no-erase` viene sempre aggiunto, la cancellazione non è possibile.
- Una sola operazione alla volta (blocco esclusivo tra processi) e un solo dispositivo identificato.
- Nessuna modifica senza conferma esplicita. Nessuna modifica a DNS, file hosts, firewall o proxy.
- Nessun backup viene mai cancellato. I report rimuovono UDID, ECID, numero di serie e nomi.
- Non condividere mai i log grezzi: condividi il report di `iuh report`, che li rimuove.

## Documentazione (in inglese)

[Guida all'aggiornamento](../getting-started/update-walkthrough.md) ·
[Driver Windows](../getting-started/windows-drivers.md) ·
[Modello di sicurezza](../safety/safety-model.md) ·
[Errori comuni](../troubleshooting/common-errors.md) ·
[Caso di studio 1109](../case-studies/error-1109-wkms.md)

Non affiliato né approvato da Apple Inc. Licenza GPL-3.0-or-later.
