# MYAI / Power Automate設計（v1.2）
2026-12-20。**入口はCopilotの生成ファイルのフォルダ監視のみ。Teamsへの投稿・投稿監視・通知は廃止。Power AutomateからCopilotは起動できない。**
このディレクトリは手動構築用の仕様・契約・テストであり、インポート可能なPower Automateソリューション実体ではない。実環境の接続、権限、DLP、ライセンス、サイト・保管場所は管理者と確認する。

## まず実機で保存先を確認
Microsoft 365 Copilot Chatの生成ファイルは、環境によってOneDrive for Businessの「マイ ファイル/ドキュメント/Copilot/作成済み（Created）」に保存される事例がある。実際のフォルダは表示名ではなく、OneDriveのファイル詳細とPower Automateのフォルダ選択で確認する。MicrosoftはPowerPointのOneDrive保存を明記しているが、Word/Excelの全環境での同一フォルダ保存やJSONの自動保存は保証していない。添付用のMicrosoft Copilot Chat Filesと混同しない。
1. 会社アカウントのCopilotで `MYAI_PROBE_20261220.xlsx` を生成。ダウンロードせずWeb版OneDriveで探し、保存パスを確認。
2. 同じCopilot実行方法（スキル/通常チャット/予約実行）でJSONのテスト生成を行い、同じ場所へファイルとして自動保存されるか確認。
3. OneDrive for Businessの接続でそのフォルダを選び、試験用フローを起動。その後新規テストファイルを生成し、受信履歴を確認する。
4. JSONが保存できない場合はExcel搬送形式（[excel_transport.md](excel_transport.md)）を検証する。どちらも保存できない場合は許可済みフォルダへの利用者による保存を要し、完全自動とは扱わない。Copilotの予約実行でも保存先と生成可否を別途確認する。

## 構成
Copilot（利用者またはCopilot側で許可された独立の予約実行）→ 分析／議事録／設計レビュー／知識候補 → 既定の生成ファイル保管フォルダ → F02 → MYAI_Jobs → F03 → 検証・固定コピー → F04の人による取込許可 → 確定JSON台帳 → **固定Currentファイルを置換** → Copilotの次回独立実行が更新版を参照。
F06は漏れ・異常を検出する。結果・審査・エラーはSharePoint台帳のビューで確認する。F01(Teams受付)とF05(Teams通知)は廃止し、番号は互換性のため欠番。Power Automateは判断を生成せず、次の推奨作業は結果に記録するだけでCopilotを起動しない。

## 導入単位
監視元＝実機で確認した会社OneDriveのCopilot生成フォルダ（個人用OneDriveではない）。確定先＝社内承認済みSharePointサイト。アクセス権の異なる案件は別サイト／別ライブラリ及び別キュー・フロー接続で隔離する。OneDrive接続は対象利用者本人の許可されたアカウントに限定。共有された他人のドライブを横断監視しない。共通マスターは読み取り専用。実案件データをGitHubに送らない。
利用する主なコネクタ：OneDrive for Business、SharePoint、スケジュール、データ操作、制御、任意でExcel Online (Business)。Premium／Graph API／Copilot Studio／AI Builder／オンプレミス実行は必須にしない。
```
OneDrive for Business/
  Documents/Copilot/Created/  # 正確なフォルダは実機で確認。唯一の監視元
SharePoint/MYAI/
  Masters/              # 読取専用マスター・改訂番号
  Current/<project_id>.json # Copilotの固定参照先、F03のみ既存内容更新
  Snapshots/            # 検証した結果JSONの固定コピー
  Committed/            # 確定データ（追記専用、フローのみ書込）
  Outputs/Internal/     # 社内報告・照会データ
  Outputs/ClientDraft/  # 客先提出前案（配布は別手続）
  Quarantine/           # 異常データの隔離領域・アクセス制限
```
既定フォルダは通常のCopilot成果も含むため、MYAI専用ファイル名とJSON構造の両方で選別。他の成果や添付資料を移動・削除・転送しない。フロー自体の書込先は監視元と分離。SharePointリストの定義：[sharepoint_lists.json](sharepoint_lists.json)。正本＝確定JSON＋確定済みジョブ。MYAI_Recordsは整合性確認用の必須投影、Excel台帳は任意の閲覧用投影。未承認データは設計知見として再利用しない。

## Copilotの出力契約
[dispatchスキル](copilot_dispatch_skill.md)、[結果JSONスキーマ](result.schema.json)、[架空の出力例](examples/demo.ready.json)。
ファイル名：`MYAI_<job_id>.ready.json`（Excel搬送試験に合格した場合のみ `MYAI_<job_id>.ready.xlsx` を許可）。1案件・1成果・1job_id。新しい成果は小文字UUID。snapshot_mode=FULL、全22配列を出力し、旧版を保持して追記する。base_commit_idは固定Currentのjob_id。再送は同じjob_id、同一内容に限定。修正は新job_id、新しい基準コミットを参照。既存ファイルの上書き禁止。Copilotに任意のフォルダへの自動保存を仮定しない。
既存の `../schema/data_schema.json` の行スキーマ・主キーを維持。PROJECTSと共通マスターは書込対象外。案件を識別する行は同一project_idのみ。知識候補は案件内に留め、横断利用公開・マスター変更は別の審査。削除・承認状態の自動生成は禁止。新イベントは追記、現況表は現行行を修正候補として提出し、既存の全行を保持する。根拠を記録。取込承認は設計・客先の承認とは別。

## 自己更新型外部記憶
[メモリ更新仕様](memory_cycle.md) を標準とする。F03が固定CurrentファイルをUpdate fileで置換する。初期は全件取込審査、試験後に限定的な自動公開を許可できる。参照ファイルのクラウド知識ソースとしての利用可否・最新性・全件読取を必ず実機確認。旧版参照や欠落は上書き拒否。

## 実装
詳細：[flow_steps.md](flow_steps.md)。試験：[test_matrix.md](test_matrix.md)。OneDriveフォルダ選択・対応形式の実機検証を最優先。トリガーが内部移動ファイルを検知しない場合に備え、F06は同一フォルダの定期巡回を行う。Copilotの起動・Teams投稿は全段階で実装しない。

## 公式資料
- Copilot Chat保護と生成ファイル: https://learn.microsoft.com/en-us/copilot/privacy-and-protections
- OneDrive for Businessコネクタ: https://learn.microsoft.com/en-us/connectors/onedriveforbusiness/
- SharePointコネクタ: https://learn.microsoft.com/en-us/connectors/sharepointonline/
- Excel Online (Business): https://learn.microsoft.com/en-us/connectors/excelonlinebusiness/
- Power Automate制限: https://learn.microsoft.com/en-us/power-automate/limits-and-config
保存実例（非公式）: https://ai-portalize.com/news/ai-knowledge-615
