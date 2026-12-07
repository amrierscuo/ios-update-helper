# iOS Update Helper — クイックスタート

[English](../../README.md) · [Italiano](it.md) · [Français](fr.md) · [Deutsch](de.md) · [Español](es.md) · 日本語

Windows で失敗した iPhone/iPad のアップデートを診断し、Apple デバイス アプリや iTunes で完了できない場合に
[pymobiledevice3](https://github.com/doronz88/pymobiledevice3) を使って**データを保持したままアップデート**します。

> **状態: 初期バージョン (0.2.0)。** 読み取り専用の診断機能は実機で使用されています。統合された
> アップデート、ドライバー、バックアップ機能は自動テストで確認済みですが、**まだ実機では実行されていません**。
> アップデートは失敗することがあります。必ず先に完全なバックアップを作成してください。
>
> これは簡易ガイドです。詳細なドキュメント、プログラムのメッセージ、ログは英語です。

## インストール (Windows 10 1809 以降 / 11、64 ビット)

- **インストーラー:** `ios-update-helper-0.2.0-setup-x64.exe` を実行します。現在のユーザーのみに、管理者権限なしで
  インストールされ、ドライバーは一切変更しません。スタート メニューから *iOS Update Helper dashboard* を開きます。
- **ポータブル版:** ZIP を展開します。データは `iuh.exe` と同じ場所の `data` フォルダーに保存されます。
- Apple USB ドライバーのために **Apple デバイス** アプリ (Microsoft Store) または iTunes が必要です。

## 手順

1. **バックアップ。** `iuh backup` で既存のバックアップを一覧表示し、`iuh backup-create フォルダー` で選択した空の
   フォルダーに完全バックアップを作成し、`iuh backup-verify フォルダー` で構造を確認します。
2. **診断。** `iuh diagnose` で Apple デバイス / iTunes のログを解析します (例: エラー 1109)。
3. **ファームウェア。** `iuh ipsw scan` で IPSW ファイルを探し、`iuh ipsw download` で Apple からダウンロードして
   チェックサムを検証します。
4. **事前確認。** `iuh preflight --ipsw ファイル` でデバイス、ファームウェア、ネットワーク、ドライバー、ロックを確認します。
5. **リカバリーモード用ドライバー** (デバイスがリカバリーモードの場合のみ): Zadig で一度だけ設定し、
   `iuh drivers prepare` を実行します。元に戻すには `iuh drivers rollback` を使います。
6. **消去しないアップデート:** `iuh update --ipsw ファイル --backup-confirmed` を実行し、`yes` と入力します。
7. **アップデート後:** `iuh verify --expect-version X` を実行し、写真、メッセージ、アプリをご自身で確認します。

すべての機能はローカル ダッシュボードからも使えます: `iuh dashboard`

## 安全性

- アップデート モードのみ: `--no-erase` が常に付加され、消去はできません。
- 同時に実行できる操作は 1 つだけ (プロセス間の排他ロック) で、対象は識別済みの 1 台のみです。
- 明示的な確認なしには何も変更しません。DNS、hosts ファイル、ファイアウォール、プロキシは変更しません。
- バックアップを削除することはありません。レポートからは UDID、ECID、シリアル番号、名前が除去されます。
- 生のログは共有しないでください。識別情報を除いた `iuh report` のレポートを共有してください。

## ドキュメント (英語)

[アップデート手順](../getting-started/update-walkthrough.md) ·
[Windows ドライバー](../getting-started/windows-drivers.md) ·
[安全モデル](../safety/safety-model.md) ·
[よくあるエラー](../troubleshooting/common-errors.md) ·
[事例: エラー 1109](../case-studies/error-1109-wkms.md)

Apple Inc. とは提携しておらず、承認も受けていません。ライセンス: GPL-3.0-or-later。
