# iOS Update Helper — guide de démarrage rapide

[English](../../README.md) · [Italiano](it.md) · Français · [Deutsch](de.md) · [Español](es.md) · [日本語](ja.md)

Diagnostique les mises à jour d'iPhone/iPad qui échouent sous Windows et, lorsque Appareils Apple ou
iTunes n'y parviennent pas, effectue une **mise à jour qui conserve les données** avec
[pymobiledevice3](https://github.com/doronz88/pymobiledevice3).

> **État : version précoce (0.2.0).** Les diagnostics en lecture seule ont été utilisés sur de vrais
> appareils. La mise à jour, les pilotes et la sauvegarde intégrés sont couverts par des tests
> automatisés mais **n'ont pas encore été exécutés sur un appareil réel**. Une mise à jour peut toujours
> échouer : faites d'abord une sauvegarde complète.
>
> Ceci est un guide rapide. La documentation complète, les messages du programme et les journaux sont en anglais.

## Installation (Windows 10 1809+ / 11, 64 bits)

- **Programme d'installation :** lancez `ios-update-helper-0.2.0-setup-x64.exe`. Il installe pour votre
  seul utilisateur, sans droits d'administrateur, et ne modifie aucun pilote. Ouvrez
  *iOS Update Helper dashboard* depuis le menu Démarrer.
- **Version portable :** extrayez le ZIP ; les données restent dans un dossier `data` à côté de `iuh.exe`.
- L'app **Appareils Apple** (Microsoft Store) ou iTunes est nécessaire pour le pilote USB Apple.

## Étapes

1. **Sauvegarde.** `iuh backup` liste les sauvegardes ; `iuh backup-create DOSSIER` crée une sauvegarde
   complète dans un dossier vide de votre choix ; `iuh backup-verify DOSSIER` en vérifie la structure.
2. **Diagnostic.** `iuh diagnose` analyse les journaux d'Appareils Apple / iTunes (par exemple l'erreur 1109).
3. **Firmware.** `iuh ipsw scan` trouve les fichiers IPSW ; `iuh ipsw download` télécharge une version
   depuis Apple et vérifie sa somme de contrôle.
4. **Vérifications.** `iuh preflight --ipsw FICHIER` contrôle l'appareil, le firmware, le réseau, les
   pilotes et le verrou.
5. **Pilote du mode de récupération** (uniquement si l'appareil est en mode de récupération) : configuration
   unique avec Zadig, puis `iuh drivers prepare`. Pour annuler : `iuh drivers rollback`.
6. **Mise à jour sans effacement :** `iuh update --ipsw FICHIER --backup-confirmed`, puis tapez `yes`.
7. **Après la mise à jour :** `iuh verify --expect-version X`, puis vérifiez vous-même photos, messages et apps.

Tout est aussi disponible dans le tableau de bord local : `iuh dashboard`.

## Sécurité

- Mode mise à jour uniquement : `--no-erase` est toujours ajouté, l'effacement est impossible.
- Une seule opération à la fois (verrou exclusif entre processus) et un seul appareil identifié.
- Aucune modification sans confirmation explicite. Aucune modification du DNS, du fichier hosts, du pare-feu ou du proxy.
- Aucune sauvegarde n'est jamais supprimée. Les rapports retirent UDID, ECID, numéro de série et noms.
- Ne partagez jamais les journaux bruts : partagez le rapport de `iuh report`, qui les retire.

## Documentation (en anglais)

[Guide de mise à jour](../getting-started/update-walkthrough.md) ·
[Pilotes Windows](../getting-started/windows-drivers.md) ·
[Modèle de sécurité](../safety/safety-model.md) ·
[Erreurs courantes](../troubleshooting/common-errors.md) ·
[Étude de cas 1109](../case-studies/error-1109-wkms.md)

Non affilié à Apple Inc. ni approuvé par elle. Licence GPL-3.0-or-later.
