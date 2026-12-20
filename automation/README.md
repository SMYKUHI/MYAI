# MYAI / Power Automate設計（v1.0）
2026-12-20。Copilot Studioなし。**Power AutomateからCopilotの起動・呼出・継続指示の自動実行は不可として設計する。**
このディレクトリは手動構築用の仕様・契約・テストであり、インポート可能なPower Automateソリューション実体ではない。実環境の接続、権限、DLP、ライセンス、サイト・チャネル・保管場所は管理者と確認する。

## 構成
Copilot（利用者またはCopilot側で許可された独立の予約実行）→ 分析／議事録／設計レビュー／知識候補 → Teams投稿 OR SharePointファイル作成 → F01/F02 → MYAI_Jobs → F03 → 検証・スナップショット → F04の人による取込許可 → 確定JSON台帳 → F05通知。
F06は漏れ・異常を検出する。Power Automateは判断を生成せず、既存データの検証・登録・管理を担当する。次の論点・推奨作業は結果に記録するだけで、Copilotを起動しない。Copilot自身の次回実行時に参照できる。予定実行でTeams投稿／ファイル作成までできるかは別途実機確認。手動利用でも機能する。

## 導入単位
会社が承認したSharePointサイト（Teamsチャネルに紐づく場合は実際のファイルのサイト／ライブラリを確認）。アクセス権の異なる案件は別サイト／別ライブラリ及び別キュー・フロー接続に隔離。共通マスターは読み取り専用。実案件データをGitHubに送らない。クライアント向け議事録と内部の論点データを別ファイル／別権限にする。
利用する主なコネクタ：Microsoft Teams、SharePoint、スケジュール、データ操作、制御、必要に応じContent Conversion（HTML to text）。承認はSharePointの選択項目フローまたは権限を分離した審査台帳で行う。Premium／Graph API／Copilot Studio／AI Builder／オンプレミス実行は必須にしない。

```
MYAI/
  Masters/              # 読取専用。既存CSVとスキーマ、改訂番号
  Work/                 # Copilotの作業中ファイル
  Inbox/Ready/          # <job_id>.ready.json のみ最終出力、新規作成のみ
  Snapshots/            # 検証した原本の固定コピー（フローのみ書込）
  Committed/            # 確定データ（追記専用、フローのみ書込）
  Outputs/Internal/     # 社内報告・照会データ
  Outputs/ClientDraft/  # 客先提出前の文書案、承認後の配布は別手続
  Quarantine/           # 不正・衝突等の隔離領域、アクセス制限
```
SharePointリストの定義：[sharepoint_lists.json](sharepoint_lists.json)。実データの正本は確定JSONと確定済みジョブの組。MYAI_Recordsは整合性確認用の必須投影、Excelは任意の閲覧用投影。承認されていないデータは設計知見として再利用しない。

## Teams投稿（専用の受付チャネル、新規スレッド）
- `MYAI|READY|DEMO-A|550e8400-e29b-41d4-a716-446655440000`：Readyフォルダの同名ファイルを処理対象として通知。
- `MYAI|DATA|{...}`：同じ結果JSONの本文を直接投稿する独立ルート（初期設定OFF、社内限定、短いJSONのみ、8 KiBは運用上の上限）。ONにする場合はチャネルの機密区分と発信者権限を確認し、F01がReadyファイルを生成する。大きい議事録はファイルを使用する。
- 通知チャネルは受付チャネルと分離。返信・編集・通常会話・Flow bot投稿は起動対象外。チャネル投稿の作成者はプロジェクト登録済みの利用者／接続主体に限定。
- READY投稿だけではデータを作り出せない。ファイルが未着の場合は待機する。元ファイルへの任意URL、任意パス、コマンド、動的API等は受け付けない。

## Copilotの出力契約
[dispatchスキル](copilot_dispatch_skill.md)、[結果JSONスキーマ](result.schema.json)、[架空の出力例](examples/demo.ready.json)。
1案件・1成果・1 job_id。新規の成果は新しいUUID。再送は同じjob_idと同一内容/ファイル名。修正は新job_idで新しい基準コミットを参照する。既存のjob_idの上書き禁止。
既存の `../schema/data_schema.json` の行スキーマ・主キーを維持。PROJECTSと共通マスターは登録対象外。案件を識別する行は同一 project_id のみ。知識候補は案件内に留め、横断利用公開・マスター変更は別の審査。削除・承認状態の自動生成を禁止。新しいイベントは追記、現況表は現行行を更新候補として提出。すべての設計上の判定は出典付き。取込承認は設計・客先の承認とは別。

## 実装
詳細：[flow_steps.md](flow_steps.md)。試験：[test_matrix.md](test_matrix.md)。
最初はテスト用サイトで標準コネクタのみを使い、Teams READY/F02/F03/F04/F05/F06、JSON正本まで導入する。必要に応じDATAルートとExcel投影を追加する。Copilotへの自動起動は全段階で実装しない。

## 公式資料
- Teamsコネクタ: https://learn.microsoft.com/en-us/connectors/teams/
- SharePointコネクタ: https://learn.microsoft.com/en-us/connectors/sharepointonline/
- Excel Online (Business): https://learn.microsoft.com/en-us/connectors/excelonlinebusiness/
- Power Automate制限: https://learn.microsoft.com/en-us/power-automate/limits-and-config
- チャネル投稿: https://learn.microsoft.com/en-us/power-automate/teams/send-a-message-in-teams
