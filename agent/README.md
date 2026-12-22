# MYAI v3.2.0 Agent Builder導入
1. instructions.mdを本体指示に貼付、dist/の8スキルZIPを個別登録する。
2. initial/の7初期Excelをoperation/direct_save.mdの対応フォルダへアップロード。認可された各専用フォルダリンクをナレッジ設定。データ本体はExcel、元のCSV/JSONは変換・移行用の論理形式。
3. コード実行機能を利用可能にし、参照元の実ファイルを取得してハッシュを確認できるか試験。Copilotから生成済みExcelが同じ指定フォルダへ直接保存できるかもテスト。利用可能なOffice機能/権限に依存し、生成＝保存ではない。
4. operation/test_matrix.mdを通してから運用。PA・Teamsチャネル投稿は不要。直接保存不能な場合はユーザーが次版Excelをアップロードする。
5. starter_prompts.mdを使用。編集元を変更して python agent/build_packages.py で再生成。

6. operation/task_cycle.md に従い、個人専用タスクフォルダの初期Excelを配置。既存v3の6正本はそのまま。定期実行は本人環境で実機テストし、未対応なら手動プロンプト。

7. 新規作業時にoperation/drawing_cycle.mdのDRAWINGS案件専用フォルダと原本図面のリンクを設定。既存タスクExcelは追加種別を使用できる。
