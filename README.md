# MYAI v2.0.0 — 建築設計業務代理AI
Copilot Agent Builder + Teams + Power Automate。建築の論点・進捗・意思決定の根拠を物件単位JSONで保全し、共通マスターCSVから論点抽出・未確認項目を支援。客先向け議事録を原文のまま復元可能。既存の設計項目番号を維持し、10進数の安定番号を追加した。
## 導入
- [agent/README.md](agent/README.md): 本体指示と5個のスキルZIPの登録。
- [schema/README.md](schema/README.md): 固定配列、データ定義、改訂と履歴。
- [automation/flow_steps.md](automation/flow_steps.md): Teams差分受信、PA検証・確定、マスター管理の設計。
- templates/project.initial.json: 新規物件初期化時に台帳pに合わせる。
- examples/: 架空データ、差分、復元結果。
## v2の変更
従来の全件送信・監視フォルダを廃止。追加・変更・削除のみTeamsへ。物件JSONの全データは社内固定リンクに保持。文章rは不変、議事録vは文章ID順で原文復元。状態履歴表なし。確定差分ログを追跡・復旧に使用する。マスター不足は抽象化候補とし審査・版更新を実施。
## ローカル検証・パッケージ生成
Python 3標準ライブラリのみ。python tools/validate.py; python agent/build_packages.py; python agent/validate_agent.py。
実際のCopilot/PA接続は未設定・未検証。本リポジトリと配布ZIPは定義・架空例のみ。会社データを外部GitHubへ送信しない。
