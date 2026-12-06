; iOS Update Helper installer messages: 日本語.
; SPDX-License-Identifier: GPL-3.0-or-later
; Loaded after the Inno Setup translation for the same language (see ios-update-helper.iss).

[CustomMessages]
TypeFull=フル インストール
TypeCompact=コンパクト インストール (ドライバー ヘルパーとガイドなし)
TypeCustom=カスタム インストール
CompProgram=iOS Update Helper (必須)
CompDriverHelper=リカバリーモード用ドライバー ヘルパー (iuh-driverctl.exe。ドライバー監視を開始した場合のみ使用)
CompDocs=クイックスタート ガイド
IconDashboard=iOS Update Helper ダッシュボード
IconDashboardComment=ローカルのダッシュボードをブラウザーで開きます
IconPrompt=iOS Update Helper コマンド プロンプト
IconDocs=クイックスタート ガイド
QuickStartFile=ja.md
RunDiagnostics=ドライバー診断を表示する (読み取り専用。何も変更しません)
RunDashboard=今すぐダッシュボードを開く
PrereqTitle=コンピューターを確認しています
PrereqSubtitle=このコンピューターで見つかった前提条件です。
PrereqIntro=インストーラーは以下の項目を一切変更しません。[!] の付いた項目は後で対応できます。プログラムの使用時に不足しているものが説明されます。
PrereqWindows=Windows: %1
PrereqArch=64 ビット版 Windows
PrereqPowerShell=Windows PowerShell %1 (任意のドライバー監視で使用)
PrereqPowerShellMissing=Windows PowerShell 5.1 が見つかりません。任意のリカバリーモード用ドライバー監視に必要です。
PrereqApple=Apple USB ドライバーが見つかりました (Apple デバイス アプリまたは iTunes)
PrereqAppleMissing=Apple USB ドライバーが見つかりません。Windows が iPhone や iPad と通信できるよう、Microsoft Store から Apple デバイス アプリ (または iTunes) をインストールしてください。
PrereqDisk=ディスク容量: ファームウェア ファイル (IPSW) には 6～10 GB、フル バックアップにはデバイス上のデータとほぼ同じ容量が必要です。どちらも選択したフォルダーにのみ保存されます。
PrereqNoDrivers=このインストーラーがドライバーをインストール、置き換え、削除することはありません。
UpgradeFrom=バージョン %1 がインストールされており、アップグレードされます。設定、ドライバー ジャーナル、アップデート ログは保持されます。
Downgrade=より新しいバージョン (%1) が既にインストールされています。この古いバージョンをインストールしますか?
BusyInstall=iOS Update Helper でアップデートまたはバックアップが実行中です。完了するまで待ってから、もう一度インストーラーを実行してください。
BusyUninstall=iOS Update Helper でアップデートまたはバックアップが実行中です。完了するまで待ってからアンインストールしてください。
PendingDrivers=リカバリーモード監視によるドライバーの変更がまだ残っています。アンインストールする前にダッシュボードを開いて「Undo driver changes」を選択してください (または iuh drivers rollback を実行)。%n%nそれでもアンインストールしますか?
DataKept=データは保持されました: %1 (ドライバー ジャーナルとアップデート ログ)。ファームウェア ファイルとバックアップは選択したフォルダーにあり、変更されていません。不要になった場合はご自身で削除してください。
