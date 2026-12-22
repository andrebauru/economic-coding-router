[English](../README.md#english) · 日本語 · [Português brasileiro](../README.md#portugues)

# Economic Coding Router

![Economic Coding Router](../assets/icons/router.png)

[![Preview](https://img.shields.io/badge/status-preview-orange)](../tests/reports/TEST_REPORT.md)
[![v0.1.0-preview.1](https://img.shields.io/badge/tag-v0.1.0--preview.1-blue)](https://github.com/andrebauru/economic-coding-router/tree/v0.1.0-preview.1)
[![Windows](https://img.shields.io/badge/Windows-Desktop-0078D4)](#installation)
[![Stack](https://img.shields.io/badge/Python-PySide6%20%7C%20FastAPI%20%7C%20SQLite-3776AB)](../README.md)
[![言語](https://img.shields.io/badge/UI-en--US%20%7C%20ja--JP%20%7C%20pt--BR-526782)](#desktop)

Economic Coding Router は、VS Code の Continue と OpenRouter をローカル API で接続する Windows 用の常駐アプリです。モデルの互換性、公開料金、評価、ローカルの実績を使って候補を選びます。タスク分類には追加の AI リクエストが不要です。現在はプレビュー版です。長期間の連続稼働や最新変更を含むエディター経由の推論には検証が必要です。

### Continue のリクエスト拒否から復旧する

[接続マネージャーのプレビュー](screenshots/ja-JP/connection-manager.png)

**接続マネージャー**で最後のリクエストエラーを確認し、必要に応じて機密情報を除いた診断をコピーします。400 と 413 はリクエストやサイズの問題、401 と 403 は認証や権限、402 は支払い、404 はモデルやエンドポイント、429 はレート制限、5xx はサービスの障害を示します。送信前の拒否は推論費用ゼロです。使用量が返らない上流の拒否は費用不明として扱います。自動再送は行いません。

コンテキスト上限を超えた場合は新しい会話を開始するか、タスクを分割します。オプションの互換性エラーではルーティングプロファイルとモデルの機能を確認します。推定トークン数とカタログ情報には、実際のエンドポイントとの差が生じる場合があります。

Continue の **Local Config** で対象のローカル YAML を確認し、適用後に Continue で管理対象モデルを選択します。OpenRouter への直接接続には、選択したモデルと Continue のシークレット参照が必要です。ルーターのモデル選択、課金の承認、プロジェクト集計、分析、モデル制限を経由せず、OpenRouter の料金が発生する場合があります。ルーターのキーは DPAPI で保護されます。

初回設定の復元では最初の検証済み管理バックアップを使用します。直前の設定や既存の旧バックアップも確認できます。外部で編集した場合は変更を確認してから承認してください。現在の設定は置換前に暗号化して保存されます。

### ルール同期、ストレージ、システム状態

Continue 2.0.0 のグローバル同期では既存の 5 ルールを保持し、トークン節約、セキュリティ、国際化、GitHub 公開、ストレージ管理の 5 ルールを追加しました。ルールマネージャーで同梱版との比較、管理対象の更新、バックアップからの復元、有効・無効の切り替えができます。反映されない場合は Continue を再読み込みするか新しいチャットを開始してください。

[ストレージマネージャー](screenshots/ja-JP/storage-manager.png) · [システム状態](screenshots/ja-JP/system-health.png)

ストレージマネージャーではログ、メトリクス、アーカイブ、キャッシュ、一時ファイル、バックアップの容量を確認できます。削除前に対象と容量を表示します。ログは 5 MiB、未圧縮世代数は 3 が既定です。詳細メトリクスを 7 日間保持し、それより古いデータは日別に集約します。アーカイブは 30 日、一時ファイルは 24 時間が既定の判定基準です。自動削除は既定で無効です。財務履歴と安定性テストの証跡は保持されます。完了した CSV は `tests/reports/stability/` に保存します。

システム状態では API、監視プロセス、稼働時間、最終確認時刻、ルーターの CPU とメモリを確認できます。アイドル時は既定で 30 秒から 300 秒にメトリクスの間隔を延ばします。API の監視と復旧は継続します。

ワークスペース警告は認証済みクライアントが解決可能なパスを `X-ECR-Workspace` で明示した場合のみ利用できます。構造化されたツール引数の絶対パスを確認します。コマンドや JSON の書き換えは行いません。実際のファイルアクセス制御はクライアント側で行ってください。

## 画面

実際の PySide6 アプリを、デモ用プロジェクトと一時データで起動して撮影しました。

![ダッシュボード](screenshots/ja-JP/dashboard.png)

[使用状況と分析](screenshots/ja-JP/usage-analytics.png) · [モデル情報](screenshots/ja-JP/model-intelligence.png) · [プロジェクト別使用状況](screenshots/ja-JP/project-usage.png) · [履歴](screenshots/ja-JP/history.png) · [ルール管理](screenshots/ja-JP/rules-manager.png) · [表示言語](screenshots/ja-JP/language-selector.png) · [OpenRouter の認証情報](screenshots/ja-JP/openrouter-credential.png) · [Continue 連携の確認](screenshots/ja-JP/continue-integration.png)

<a id="installation"></a>
## インストールと起動

Windows のデスクトップ環境、Git、Python 3.12、VS Code と Continue 拡張機能を用意します。PowerShell で実行してください。

~~~powershell
git clone https://github.com/andrebauru/economic-coding-router.git
cd economic-coding-router
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
~~~

1. ポート 8000 が空いていることを確認し、`Iniciar.cmd` を起動します。
2. **OpenRouter の認証情報…** に既存の API キーを入力します。推論を伴わないキー確認が成功すると、Windows DPAPI で保護して保存します。サーバーを再起動すると新しいキーが使われます。環境変数 `OPENROUTER_API_KEY` を設定した場合は、その設定が優先されます。
3. **Continue に適用…** を選択して確認すると、`~/.continue/config.yaml` をバックアップしてルーターのモデルを追加または更新します。**Continue の YAML をコピー** では独立した設定をコピーできます。Continue にはルーターのローカルトークンが渡されます。トークンやバックアップは安全に管理してください。
4. Continue の設定を再読み込みし、ローカルプロファイルの **Economic Router · AUTO ECONOMIC** を選びます。既存の他のプロバイダーを選ぶと、ルーターを経由しない場合があります。
5. 推論なしで `Invoke-RestMethod http://127.0.0.1:8000/health` を実行できます。`ready`、`inference_ready`、`valid`、`connected`、`issue` を確認します。

## ルーティングと費用

| Continue のモデル ID | ポリシー |
|---|---|
| `economic-coder` | AUTO ECONOMIC。タスクに合った候補を選択 |
| `auto-coding` | AUTO CODING。技術評価を重視 |
| `auto-creative` | AUTO CREATIVE。デザイン評価を重視 |
| `auto-reasoning` | AUTO REASONING。推論への適合性を重視 |
| `auto-security` | AUTO SECURITY。ツールを利用できるレビュー向け |
| `auto-free` | AUTO FREE。カタログで有料の候補を除外 |
| `premium-manual` | PREMIUM MANUAL。明示的に承認された固定モデル |
| `custom` | CUSTOM。承認された固定モデル |

旧 ID の `economic-router` はトレイで有効なプロファイルに従います。互換性、コンテキスト、料金、公開評価やローカルの SQLite 履歴を用いて候補を比較します。自動プロファイルでも承認内容に応じて課金が発生することがあります。モデルと同等料金の範囲を明示的に承認すると、その範囲に収まる現在および将来のモデルが対象になります。送信前にプロバイダーの料金を確認します。失敗した推論を自動で再送しません。費用の扱いは[英語版の詳細](../README.md#profiles-and-cost)に記載しています。

Chat、Edit、Apply に対応します。Agent のツール呼び出しには対応モデルが必要です。旧形式の補完 API を使った自動補完は実験的です。

<a id="desktop"></a>
## デスクトップとデータ

- **表示言語**から English、日本語、Português (Brasil) を選択できます。保存済みの選択を優先し、初回は対応する Windows の表示言語を使います。その他の言語では英語になります。一部の診断、ルール本文、エクスポート項目は元の言語で表示されます。
- **使用状況と分析**では入力・出力・合計トークン、キャッシュ、推論、リクエスト件数と費用を確認できます。確定費用と推定額は別扱いです。不明な値はゼロと区別します。履歴には最新 500 件、コピー・保存には絞り込んだ全レコードが含まれます。CSV、JSON、Markdown に対応します。
- **モデル情報**には公開評価と既存のローカル実績が表示されます。新しい推論による評価は行いません。
- **プロジェクト別使用状況**では専用クライアントの `x-session-id` で集計します。Continue 2.0.0 のモデル設定では `requestOptions.headers` を使います。プロジェクトの開始、一時停止、再開、終了ができます。関連付けられない通信は未割り当てになります。
- **Continue のルール**には 8 種類のルールが同梱されています。Continue 2.0.0 の確認済み構成で、確認付きインストールと更新、バックアップや復元が可能です。カスタムルールは保護されます。著者プロフィールは別途ローカルに保存できます。

## 構成とセキュリティ

PySide6 の UI、独立した Windows 監視プロセス、FastAPI のワーカーが別プロセスで動作し、認証付き IPC を使います。API は `127.0.0.1` に限定されます。OpenRouter 用の認証情報とローカル API トークンは目的別に管理されます。設定、SQLite の履歴、ログ、DPAPI 保護ファイルの既定の保存先は `%LOCALAPPDATA%\EconomicCodingRouter` です。画面を閉じるとトレイに格納され、サーバーは動き続けます。トレイからアプリとサーバーを終了できます。

動作しない場合はポート、トレイの状態、`router.log`、`server.log` を確認してください。ログやローカルトークンを公開しないでください。

ルートにはランチャーと Python モジュール、`resources/i18n/` には翻訳、`rules/` には Continue のルール、`docs/` と `tests/reports/` には文書と検証結果があります。[設計](ARCHITECTURE.md) · [変更履歴](CHANGELOG.md) · [テスト手順と結果](../tests/reports/TEST_REPORT.md)

## ライセンスと開発者

このチェックアウトにトップレベルのライセンスファイルはありません。ライセンスの選択は保留中です。

**開発者 André Silva**
ソフトウェアエンジニア | 自動化・バックエンド開発・業務向けソフトウェア・AI 統合
FinanceSelf Japan

[ウェブサイト](https://financeself.jp) · [GitHub](https://github.com/andrebauru) · [LinkedIn](https://www.linkedin.com/in/andretscjp/) · [お問い合わせ](mailto:hello@financeself.jp)
