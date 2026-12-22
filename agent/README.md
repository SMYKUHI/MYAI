# MYAI v3.0.0 Agent Builder導入
1. instructions.mdを本体指示に貼付、dist/の6スキルZIPを個別登録する。
2. initial/の6初期Excelをoperation/direct_save.mdの対応フォルダへアップロード。認可された各専用フォルダリンクをナレッジ設定。データ本体はExcel、元のCSV/JSONは変換・移行用の論理形式。
3. コード実行機能を利用可能にし、参照元の実ファイルを取得してハッシュを確認できるか試験。Copilotから生成済みExcelが同じ指定フォルダへ直接保存できるかもテスト。利用可能なOffice機能/権限に依存し、生成＝保存ではない。
4. operation/test_matrix.mdを通してから運用。PA・Teamsチャネル投稿は不要。直接保存不能な場合はユーザーが次版Excelをアップロードする。
5. starter_prompts.mdを使用。編集元を変更して python agent/build_packages.py で再生成。
