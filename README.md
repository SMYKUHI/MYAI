# MYAI v3.0.0 Office直接保存
Microsoft 365 Copilot Agent Builderによる建築設計エージェント。Power AutomateとTeams投稿を廃止し、指定フォルダへExcel次版を直接保存する。
- [導入手順](agent/README.md)／[直接保存](operation/direct_save.md)／[実機試験](operation/test_matrix.md)
- initial/：6種類の初期Excel（共有マスター、案件台帳、空の物件P1、表現・レビュー・行動ルール）
- schema/office_schema.json：1シートの機械可読コンテナ。論理データ構造（物件JSON v2、学習差分 v1、CSVマスター）を保持。
- agent/dist/：6スキルZIP。agent/scripts/office_memory.py：局所生成・検証。会社ネットワークへアクセスしない。
- masters/ と templates/：元となるCSV/JSON。実際のナレッジ正本は指定先Excel。同梱定義は静的初期値。
更新は新しい改訂ファイルを追加。前版を削除・上書きせず、キャッシュや検索断片を最新版としない。Wordは議事録、PowerPointは説明用。コード実行・指定フォルダへの保存・ファイル全件取得はテナント依存で未検証。
