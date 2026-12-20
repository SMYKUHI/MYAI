# 自己更新型外部記憶（v1.2・現在の標準仕様）
## 原則
Copilotは会社内の固定参照ファイルを読んで、既存全レコードを保持したまま新しい事実・論点・履歴を加えた**完全版スナップショット**を生成する。Power AutomateはOneDriveのCopilot生成フォルダから受け取り、検証して同じ参照ファイルの中身だけを置き換える。エージェントから直接書き込ませない。Power AutomateからCopilotを起動しない。Teams投稿なし。

## 保管先
```
SharePoint/MYAI/                         # 会社の許可されたサイト
  Masters/                               # 共通772項目等、読み取り専用
  Current/
    DEMO-A.json                          # 案件Aの固定参照元（実データは社内のみ）
    DEMO-B.json                          # 案件Bの固定参照元
  Snapshots/<job_id>.json                # 受領内容、固定
  Committed/<job_id>.json                # 確定版、全量、変更不可
  Quarantine/                            # 異常
OneDrive/Copilot/Created/                 # 実機で特定する生成フォルダ
  MYAI_<job_id>.ready.json                # 更新版、毎回新しいID
```
案件ごとに固定したファイルIDをMYAI_Projects.CurrentFileIdentifierに登録。CopilotにはCurrentの該当ファイル（または許可されたCurrentフォルダ）とMastersのクラウドURLを知識として設定し、ファイルを添付して静的コピーを埋め込む方式にしない。履歴、受領フォルダ、隔離、未承認データを最新状態の知識ソースに登録しない。案件横断の承認済知見は別の公開用読取専用ファイル/リスト。
初期導入は各案件を管理者が登録し、空22テーブル（または審査済既存データ）の初期スナップショットを新UUIDで作成、CommittedとCurrentに同一バイト、MYAI_JobsにCOMMITTED/ProjectionState=DONE/PublicationState=DONE・CommitSeq=0、初期のMYAI_Recordsを整合させる。Currentファイルを毎回作成し直さず、既存ファイル識別子を使用。初期版のbase_commit_idのみ空を許可し、以降のCopilot出力は必ず現在のjob_idを指定。

## 参照と生成
- currentのjob_idが実質的な版番号。Copilotの生成版job_idは新UUID、base_commit_idは実際に読めたcurrentのjob_id。全22配列必須、空配列は明示。task_typeは従来どおり。
- 新しい設計項目・イベントは追加。現在状態を変更する場合も元イベントや採否の経緯は保持。既存主キーの削除は禁止。要約だけを生成して元ファイルを置き換える行為は禁止。全件読み取れない場合は更新せず、不足を明示。
- Copilotは最新のCurrentクラウドリンクを毎回参照し、案件ID・版IDを出力。取得できない、参照が不完全、前回チャットだけの内容、現在版か不明なら更新ファイルを作成しない。MYAI_Jobsの最新公開済み・投影完了IDを読める場合は照合する。検索インデックスの反映を保証しないため、Power Automateでも現在版を再確認する。
- 生成ファイルは従来の命名で作成し、フォルダ監視で処理。予定実行はCopilot側のみ。定期実行が利用できない場合は人が開始する。
- JSONを既定フォルダへ保存できないがExcelは保存できる場合、[Excel搬送](excel_transport.md)で完全版JSONを復元し、Current.jsonを更新する。JSONをクラウド参照元として読めるか、最新の版・全レコードを取得できるかは会社のAgent Builder/利用形態で必ず試験する。不可の場合は固定のExcel参照ファイルを採用する別途の検証（単一シートの構造化データ、元キー保持、全件抽出・完全版生成・非破壊上書き）を行う。未試験のままJSONやExcel参照を保証しない。最初は1案件で小さく検証。肥大化時は案件/棟/領域単位で明示的な境界を設ける設計変更を行う。既存全件を読めないのに無理に全量置換しない。

## 置換フロー（F03の最後、唯一の書込み主体）
1. 受領ファイルをSnapshot化、現行Committedと比較。現在の公開済・投影完了job_idとbase_commit_id一致、同案件、全22表、旧キー残存、履歴不変、主キー/外部キー、根拠・状態遷移を検証。不一致はCONFLICT、欠落・不正はINVALID、上書きしない。旧版が参照されていても新しい版を消さない。
2. 内部データの取込判定：初期運用は全件審査（AutoPublishSafe=false）。試験後に管理者がtrueにした場合だけ、**新規の情報収集・候補の追記のみ**を自動許可（下記）。他の変更は人の取込審査。客先承認／法令適合／設計決定を代行しない。
3. Committed/<job_id>.jsonへ新規作成（既存不可）。JobをCOMMITTED、ProjectionState=PENDING、PublicationState=PENDINGで確定。公開が完了するまで同案件の次の確定を停止。旧Currentは依然使用可能だが、それを基にした新規結果は古い版として拒否され得る。
4. MYAI_Recordsを投影してDONE。旧版Committedファイルを保全。CurrentのFileIdentifier、実際の現在内容、版を取得。現行が親版Committedと同一バイトであること（又は再開時に新Committedと既に同一であること）を検査。必要ならEtag前後照合。CurrentのファイルIDとサイトは案件登録台帳固定値のみを使い、受領JSONから任意パス／任意IDを指定させない。
5. SharePoint / **Update file**: Site Address=承認済みサイト、File Identifier=CurrentFileIdentifier、File Content=Get file content（新Committedの同一バイト）。ライブラリのバージョン管理ON。削除＋再作成／別場所への移動は行わない。Currentの書込権限はF03接続だけ、人・Copilotは読取専用。単一ワーカー以外の書込みを許す環境では非条件付きUpdate fileによる自動置換を有効にしない。
6. Get file content/metadataで同一バイトおよびjob_idを確認後、PublicationState=DONE、PublishedAt、CurrentVersionをMYAI_Jobsへ記録。旧版・新Committed以外の内容ならPublicationState=FAILEDとして停止。失敗・途中停止後は同じjob_id/同じ親版・新内容を照合し再開。先に新内容が正しく反映されていればUpdate fileを繰り返さずDONE。確定後の失敗でStatusを戻さない。
7. ロールバックは人が指示し、旧版を参照して新しいjob_idと現在base_commit_idを持つ訂正スナップショットを審査・追記。受付済履歴の消失は許さない。災害復旧としてのバックアップ復元は管理者が台帳/Currentを一体で復旧して再開。過去バージョンを勝手に上書きしない。

## 自動公開の許可リスト（任意、初期無効）
F03が旧版と新完全版を比較し、既存行すべての内容が同じであること、新規行がすべて次の条件のみに合致することを確認する。ひとつでも外れる場合はREVIEW_REQUIRED。イベント・根拠・各FK検証は省かない。
- SOURCES、EVENT_SOURCES
- EVENTS: REQUEST, PROPOSAL, EXPLANATION, QUESTION, REPLY, OPINION, CHECK, TASK_REQUEST, REVIEW, OTHERのみ、state_afterは空/OPEN/IN_REVIEW/WAITING/UNKNOWNのみ（OTHERは自由文に確定行為を混在させない。内容上の疑義があれば人が確認）
- PROPOSALS: proposal_state=SUGGESTED
- KNOWLEDGE: review_status=CANDIDATEかつverification_status=UNVERIFIED/PARTIAL、および新規知識に紐づくKNOWLEDGE_EVIDENCE/KNOWLEDGE_MASTER_LINKS
- その他（新規論点、既存進捗の変更、決定・承認・検証状態等）は初期ルールでは人の審査。運用実績を見て低リスク項目を明示的に追加できる。構造検証だけで内容の事実性は保証しない。

## 公式資料
- SharePoint Update file/Get file content: https://learn.microsoft.com/sharepoint/dev/business-apps/power-automate/sharepoint-connector-actions-triggers
- Agent Builder のクラウド参照・反映準備: https://learn.microsoft.com/en-us/microsoft-365-copilot/extensibility/agent-builder-add-knowledge
- Copilot対応形式: https://support.microsoft.com/ja-jp/microsoft-365-copilot/file-formats-supported-by-microsoft-365-copilot
