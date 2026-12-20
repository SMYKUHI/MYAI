# Excel搬送形式（任意・初期OFF）
JSONがCopilotの既定の生成ファイル保管場所へ自動保存できず、Excelなら自動保存できる場合の代替。実機でファイル生成、テーブル形成、文字列の完全復元に合格するまで有効化しない。Excelを正本にするものではない。

- ファイル名：MYAI_<job_id>.ready.xlsx
- 1ブックにテーブル MYAI_PAYLOAD を1つ。列名は seq、json_chunk。値は文字列、数式・外部参照・マクロ禁止。
- result.schema.jsonに従う完全版（snapshot_mode=FULL）の同一JSONを1〜10000文字程度の連続した文字列断片に分け、seqは1から始まる連番（文字列）。順番に連結すれば元JSONと完全一致。JSON構文を断片ごとに変更・整形しない。Excelブックで日本語、改行、二重引用符、バックスラッシュ、前後空白が失われないかテストする。
- Power Automateでファイル名・サイズ・版と権限を検証後、原本を保護領域に非上書きでコピー、読み取り用作業コピーからExcel Online (Business) / List rows present in a table（Location、Document Library、File ID、Table=MYAI_PAYLOAD）。ページング有効。全行を取得し、seqを整数として検査。欠番、重複、空、上限超過を拒否。1から順に断片を選んで結合（Apply to eachの同時実行OFF、文字列変数へAppend）。結合結果をParse JSONで検査し、job_id/project_id等を照合。
- F02/F06で取得した結果を登録して、F03で登録済み原本の版に基づく保護コピーから再度同じJSONを復元し固定コピーを作る。Excelコネクタが読取処理でもファイル版を更新する場合があるため、監視元や原本アーカイブではなく読み取り用コピーに接続する。作業コピーは監視元の外に配置する。
- Excelの行しきい値・ロック・25MB制限に注意。完全版JSON契約は変更しない。F03が復元したJSONを固定Current.jsonへ公開する。Excelファイルをそのまま参照元として置き換える方式ではない。復元したJSONのサイズ制限は通常経路と同じ。
- Copilotが指定のExcelテーブルを作成できない、文字列が変わる、既定フォルダに自動保存されない場合はこの経路を採用しない。手動保存・既定フォルダの実機確認に戻る。
