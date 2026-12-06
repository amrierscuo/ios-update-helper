; iOS Update Helper installer messages: Français.
; SPDX-License-Identifier: GPL-3.0-or-later
; Loaded after the Inno Setup translation for the same language (see ios-update-helper.iss).

[CustomMessages]
TypeFull=Installation complète
TypeCompact=Installation compacte (sans assistant pilote ni guides)
TypeCustom=Installation personnalisée
CompProgram=iOS Update Helper (obligatoire)
CompDriverHelper=Assistant pilote du mode de récupération (iuh-driverctl.exe, utilisé uniquement si vous lancez la surveillance des pilotes)
CompDocs=Guides de démarrage rapide
IconDashboard=Tableau de bord iOS Update Helper
IconDashboardComment=Ouvre le tableau de bord local dans votre navigateur
IconPrompt=Invite de commandes iOS Update Helper
IconDocs=Guide de démarrage rapide
QuickStartFile=fr.md
RunDiagnostics=Afficher le diagnostic des pilotes (lecture seule, ne modifie rien)
RunDashboard=Ouvrir le tableau de bord maintenant
PrereqTitle=Vérification de votre ordinateur
PrereqSubtitle=Prérequis trouvés sur cet ordinateur.
PrereqIntro=Le programme d'installation ne modifie rien de ce qui suit. Les éléments marqués [!] peuvent être corrigés plus tard ; le programme indique ce qui manque lorsque vous l'utilisez.
PrereqWindows=Windows : %1
PrereqArch=Windows 64 bits
PrereqPowerShell=Windows PowerShell %1 (utilisé par la surveillance facultative des pilotes)
PrereqPowerShellMissing=Windows PowerShell 5.1 est introuvable. La surveillance facultative des pilotes du mode de récupération en a besoin.
PrereqApple=Pilote USB Apple trouvé (app Appareils Apple ou iTunes)
PrereqAppleMissing=Pilote USB Apple introuvable. Installez l'app Appareils Apple depuis le Microsoft Store (ou iTunes) pour que Windows puisse communiquer avec l'iPhone ou l'iPad.
PrereqDisk=Espace disque : un fichier de firmware (IPSW) occupe 6 à 10 Go et une sauvegarde complète environ autant que les données de l'appareil. Les deux sont enregistrés uniquement dans les dossiers que vous choisissez.
PrereqNoDrivers=Ce programme d'installation n'installe, ne remplace et ne supprime jamais de pilotes.
UpgradeFrom=La version %1 est installée et sera mise à jour. Vos réglages, le journal des pilotes et les journaux de mise à jour sont conservés.
Downgrade=Une version plus récente (%1) est déjà installée. Installer quand même cette version plus ancienne ?
BusyInstall=Une mise à jour ou une sauvegarde est en cours dans iOS Update Helper. Attendez qu'elle se termine, puis relancez l'installation.
BusyUninstall=Une mise à jour ou une sauvegarde est en cours dans iOS Update Helper. Attendez qu'elle se termine avant de désinstaller.
PendingDrivers=Des modifications de pilotes faites par la surveillance du mode de récupération sont toujours en place. Avant de désinstaller, ouvrez le tableau de bord et choisissez « Undo driver changes » (ou exécutez : iuh drivers rollback).%n%nDésinstaller quand même ?
DataKept=Vos données ont été conservées : %1 (journal des pilotes et journaux de mise à jour). Les fichiers de firmware et les sauvegardes se trouvent dans les dossiers que vous avez choisis et n'ont pas été touchés. Supprimez-les vous-même si vous n'en avez plus besoin.
