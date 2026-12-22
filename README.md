# MYAI v3.2.0 Office直接保存
Microsoft 365 Copilot Agent Builderによる建築設計エージェント。Power AutomateとTeams投稿を廃止し、指定フォルダへExcel次版を直接保存する。
- [導入手順](agent/README.md)／[直接保存](operation/direct_save.md)／[実機試験](operation/test_matrix.md)
- initial/：7種類の初期Excel（共有マスター、案件台帳、空の物件P1、表現・レビュー・行動ルール、個人タスク）
- schema/office_schema.json：1シートの機械可読コンテナ。論理データ構造（物件JSON v2、学習差分 v1、CSVマスター）を保持。
- agent/dist/：8スキルZIP。agent/scripts/office_memory.py：局所生成・検証。会社ネットワークへアクセスしない。
- masters/ と templates/：元となるCSV/JSON。実際のナレッジ正本は指定先Excel。同梱定義は静的初期値。
更新は新しい改訂ファイルを追加。前版を削除・上書きせず、キャッシュや検索断片を最新版としない。Wordは議事録、PowerPointは説明用。コード実行・指定フォルダへの保存・ファイル全件取得はテナント依存で未検証。

## タスク管理
[タスク運用・定期起動](operation/task_cycle.md)。従来の6種類のExcelはそのまま利用可。本人専用TASKS Excelを追加し、7分類の自動発見・登録・優先処理・完了根拠追跡を行う。定期実行と書込みは会社環境で要検証。

## 図面変更・増減表
[運用](operation/drawing_cycle.md)。8番目のスキル追加。既存7種類の初期Excelは継続使用し、案件毎のDRAWINGS Excelを初回生成（init-drawings）。旧/新版、比較基準、変更/論点、数量・金額、レビュー根拠を別管理。金額不明・未計上・未確認を明示。
