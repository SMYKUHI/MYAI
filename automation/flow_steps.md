# Power Automate構築手順（v1.2・完全版置換）
自己更新型外部記憶の詳細は[memory_cycle.md](memory_cycle.md)。初期版Currentを案件ごとに登録し、F03以外の書込みを禁止する。
## 0. 共通設定
設定値：SourceDriveOwner（会社アカウント）、SourceFolderId（実機選択）、IngestionStartAt（受信開始日時）、SiteAddress、LibraryName、SnapshotFolder、CurrentFolder、CommittedFolder、Quarantine、MasterRevision、MaxResultBytes（初期5 MiB、実測調整）、FileWaitHours（24）、MaxBatch（10）、PollMinutes（3）、AcceptExcelTransport（初期OFF）。固定の環境値と台帳の信頼済み項目に限る。初回は1つの承認済みアクセス範囲で試験。
SharePointリストは列の内部名を英数字で作り、TitleをJobIdとして必須・一意（インデックス）に設定。RequestKeyには同じ制約。F02/F06がCreate itemで競合した場合、既存の同一JobIdをGet itemsで照合し、同じ案件・成果なら何もしない。既存行の状態を受付処理で巻き戻さない。異なる案件は拒否。権限・接続障害は重複として扱わない。
ジョブIDは小文字正規化済みの36文字のUUID文字列（16進小文字と4つのハイフンのみ、8-4-4-4-12桁）。大文字を含む入力は修正を要求する。PAにはisGuidを仮定しない。length/split、各グループ長、文字列splitとFilter arrayで英数字16進以外を検出。ProjectIdは案件台帳との完全一致、OData条件は信頼済み入力か単一引用符を二重化して使用。環境値で固定したパス以外には書き込まない。

### ファイルの非上書き保証
各 Create file は「同名拒否」をテストで確認する。標準アクションの挙動が上書きになる環境では、SharePointコネクタの Send an HTTP request to SharePoint を使用：POST `_api/web/GetFolderByServerRelativeUrl('固定のサーバー相対フォルダ')/Files/Add(url='検証済みUUID.json',overwrite=false)`。本文は元ファイルのバイト列（アップロード後のバイト照合を必須とする）。サイトURL・フォルダは固定、ファイル名のみ検証済UUIDと固定拡張子。これはSharePoint内の操作でありCopilot/API呼出しではない。会社のポリシーでアクション禁止、かつ非上書き保証不能なら確定処理を有効にしない。参考: https://learn.microsoft.com/en-us/sharepoint/dev/sp-add-ins/working-with-folders-and-files-with-rest

## F01｜廃止
受付チャネルやTeamsコネクタを設定しない。既存の試験用フローがあれば無効化する。

## F02｜OneDrive生成フォルダ受信（唯一のイベント入口）
1. OneDrive for Business / When a file is created (properties only)（新しい非推奨でない方）、Folder=SourceFolderId、Include subfolders=No。実際のCopilot生成フォルダを本人の会社アカウントで選択する。パスの表示言語をハードコードしない。接続権限・DLP・生成ファイルの自動保存を事前確認。フォルダ内移動は新規作成トリガーの対象とならないためF06を併用。
2. ファイルのみ・選択フォルダ直下・受信開始日時以降・サイズ上限内を条件にする。ファイル名は `MYAI_<小文字UUID>.ready.json` の完全一致。例：`MYAI_550e8400-e29b-41d4-a716-446655440000.ready.json`。通常のWord/Excel/PowerPoint、添付、一時ファイル、別名の自動複製（末尾の 1 や (1) など）は無処理。名前がMYAIで始まるが規約外の場合はエラー台帳へファイル名だけ記録。AcceptExcelTransport=ON時は同名規約の.ready.xlsxを[別手順](excel_transport.md)で処理する。
3. OneDrive / Get file metadata、Get file content（File ID）。読み込み前後のメタデータ（ETag/版/サイズ等利用可能な項目）一致を確認。内容が安定しない場合は受付保留。JSONをParse JSON。job_idとファイル名一致、project_idと登録案件、master_revisionを確認。OneDriveの接続所有者と監視フォルダは固定し、MYAI_ProjectsのAllowedSubmittersと一致することを検証。OneDriveメタデータだけでは実際の編集者を断定できないため、専用接続・共有制限を必須とし、許可外共有も確認する。監視元の全ファイル取得・転送はしない。
4. SharePoint / Create item（MYAI_Jobs）：Title=job_id、RequestKey=JOB:job_id、ProjectId、TaskType、Origin=ONEDRIVE、Status=WAITING_FILE、FileIdentifier=OneDrive上のFile ID、SourceFileName、SourceVersion（ETag等）、SourceDriveOwner、SourceFormat、SourceFolderId。競合は共通設定に従う。既存JobIdで案件・File ID・版が一致すればno-op。異なるFile ID/版は原本を上書きせず衝突を記録し、人が確認。異なる案件は拒否。
5. Parse失敗/権限違反はMYAI_IntakeErrorsへ。短時間の作成遅延はF06が再確認。異常ファイルは許可範囲内で隔離コピー（無関係ファイルはコピーしない、原本の削除・移動はしない）。最終名の後の編集・上書きは禁止。

## F03｜唯一の確定処理ワーカー
1. Recurrence、3分間隔。トリガー同時実行制御ON、並列数1。Apply to eachも並列OFF、1回10件程度。F03のみ状態・CommitSeq・確定台帳・Currentファイルを書き込める。処理詰まりはF06で検出。F02/F06は受付のみ、F04は審査記録の新規作成のみ。
2. Get items（indexed Status、待機・審査・COMMITTEDかつProjectionStateまたはPublicationState未完了の回復対象を別々に取得）。各カテゴリを上限付きで処理し、保留中の審査・未着待ちで新規受付を飢餓状態にしない（NextCheckAtを過ぎたもののみ、次回確認時刻／ID順、ページング）。案件の最新確定JobIdを同一ProjectIdかつStatus=COMMITTEDでCommitSeq降順1件取得。初期管理者登録のCommitSeq=0が存在すること。投影と公開が双方DONEになっている最新確定版を参照。いずれか未完了の案件は新規確定を保留。最新番号+1を確定時に採番。
3. WAITING_FILE: 登録済みFileIdentifierでOneDrive / Get file metadata、Get file content。404はFileWaitHoursまでは待機、期限超過ERROR。403/接続異常はリトライ／エラー。F02と同じ所有者・フォルダ・ファイル名・サイズ・登録版を照合する。元ファイルの版変更はCONFLICT（最終名の編集は禁止）。取得前後のメタデータ一致を確認。JSONの場合は同一バイトでSharePointのSnapshots/<job_id>.jsonへ新規作成。Excel搬送が許可済みの場合は[別手順](excel_transport.md)で取り出したJSONを固定する。コピーが存在する再開では原本から再作成せず固定コピーで検証。固定コピーに対する競合は同一バイトのみ許容。スナップショットへの書込みはワーカー専用。
4. Scope VALIDATE（Parse JSONのスキーマはresult.schema.jsonの内容を設定）:
   - snapshot_mode=FULL、project_id、job_id、master_revision、task_type、base_commit_id、成果サイズ、案件の権限を信頼済み台帳と照合。最新確定・公開済み・投影完了job_idがbase_commit_idと一致しなければCONFLICT。初期版登録以外の空base_commit_idは禁止。JSON Schemaだけに依存せず次の条件をフローでも実施する。
   - `tables` の既知22テーブルだけ許す。全22配列の存在を確認（省略禁止、空配列は明示）。各テーブルについて、固定名の配列を参照、各行の列・必須値・enum、主キー全要素を schema/data_schema.json に合わせて検査。追加列・未定義テーブル・空の必須値は拒否。Parse JSONアクションで未対応のschema制約はCondition/Filter arrayで明示検査。テーブルごとにApply to eachを用い、主キー（下記RecordKey）を配列に蓄積、重複を先に検出。PROJECTSの書込は禁止。
   - 各 project_id は案件一致。MASTER/FACTOR_MASTERは管理者が同改訂のCSVを読取専用リストへ取り込んだIDと照合。FKは同一受領バッチまたは確定済み案件状態で解決、空はnullableの場合のみ。PROJECTSは登録台帳。循環や親子階層異常は審査対象。異案件のデータへの書込み不可。
   - RecordKeyは `base64(string(createArray(tableName, key1, key2,...)))` 相当の固定順JSON配列から作る（JSON配列表現は全フローで同一にする）。SharePoint単一行文字列255文字以内を契約とし、超える場合は拒否して短いIDで再作成。曖昧な区切り文字連結は禁止。
   - 過去に確定済みのSOURCES/EVENTS/EVENT_SOURCESは同一キー同一内容の再送だけ許容し、変更は新IDと訂正イベントで表現。すべての旧版キーが今回の完全版に存在することを確認し、欠けた場合はINVALID（誤削除防止）。その他の状態表は根拠・遷移ルール・差分を確認。反映前に旧行と新行の比較を審査画面に出す。承認・決定値は元の根拠を審査（取込承認とは区別）。
   - 全案件共通キーのknowledge_id/change_idは案件ID接頭辞とUUID等で一意にし、他案件の既存キーと衝突する場合は拒否。知識系行も成果案件の権限内に留める。新規KNOWLEDGEはCANDIDATEかつUNVERIFIED/PARTIALで、今回完全版の同案件KNOWLEDGE_EVIDENCE必須。既存の人が承認した知識・変更提案は原則同一内容で保持、新規Master変更提案はCANDIDATE。知識のリンクは完全版内の知識と照合。共有マスターの自動更新はNG。知識の他案件への公開は別途人が審査。
   - 正規のデータであっても法令適合／完了を保証しない。機械検証で扱えない制約は審査必須。未実装チェックがある間は確定処理を有効にしない。
5. VALIDATE成功→SnapshotIdentifier、TaskType、BaseCommitId、ValidatedAtをUpdate item。AutoPublishSafe=false（初期値）または許可リスト外の差分はREVIEW_REQUIRED。AutoPublishSafe=trueかつ[memory_cycle.md](memory_cycle.md)の許可リストを満たす純追加だけならImportMode=AUTO_SAFEとして手順7へ直行。人の審査で承認した場合はImportMode=HUMAN。失敗→INVALIDまたはCONFLICT。スナップショットは版を固定し、審査者に参照先・変更概要を知らせる。提出元の再編集は審査済みの内容を変更しない。
6. REVIEW_REQUIRED: MYAI_Approvalsからjob_id+SnapshotIdentifierに対応する審査記録を取得、許可済みレビュアーが登録したかCreated Byで確認。拒否→REJECTED。承認→最新確定JobIdを再取得、base_commit_id不一致→CONFLICT（新しい現行状態で再出力）。既存行・FK等も現行状態で再検査。審査はデータ取込許可のみ。
7. 確定：Committed/<job_id>.jsonへスナップショットの同一バイトをCreate file（上書き不可。同名は内容一致を確認）。Update itemでCommittedIdentifier、CommitSeq、CommittedAt、ProjectionState=PENDING、PublicationState=PENDING、Status=COMMITTEDを一度に記録。このリスト更新が確定境界。単なるファイル存在では確定と見なさない。クラッシュ後は状態を再取得し、未確定でファイルが存在すれば同一バイトかつ基準コミット一致の場合のみ再開。違えば隔離・審査。JobId重複は再登録しない。
8. 投影: MYAI_Records（本構成では必須）へ、確定順に1コミットずつ新規/更新。Get itemsでRecordKey一致の行を検索、同じLastJobId/LastCommitSeqなら再実行はno-op、新しい番号で既存行をUpdate item、未存在はCreate item。古いコミットの上書き拒否。全行成功後だけProjectionState=DONEとし、同案件の次の確定前に前の投影とCurrent公開完了を待つ。部分投影は読取に使わない。正本からの再構築可能。投影検証・差分比較用にMYAI_Recordsを必須とする本構成では、初回空台帳から投入して以降、投影完了した現況を参照する。
9. **Current参照元を置換**（ProjectionState=DONE後）：案件台帳から登録済みCurrentFileIdentifierを取得。SharePoint / Get file metadata および Get file contentで既存Currentを取得し、親Committedと同一バイトか、再開時に新Committedと同一バイトか確認。いずれでもなければPublicationState=FAILEDとし上書き禁止。親と一致した場合のみ SharePoint / Update file（Site Address=固定サイト、File Identifier=CurrentFileIdentifier、File Content=新CommittedのGet file content）。ファイルを削除・再作成しない。書込みは単一ワーカーのみ、Copilotと利用者は読取専用。更新後に同一ID・新内容・新job_idをGet file contentで確認してPublicationState=DONE、PublishedAt、CurrentVersionを記録。クラッシュ時にすでに新内容と一致ならUpdate fileを再実行せずDONEにする。同案件の未公開コミットがある間は次のコミットを禁止する。バージョン管理と旧Committed保全必須。
10. Scope TRY/CATCH、実行ID・処理段階・エラー区分を台帳へ記録。429/5xx等には上限付きリトライ（既存内容照合後のみ）。INVALID/CONFLICT/REJECTED/権限違反は再送で強行せず人が原因を確認、新job_idで修正。途中停止は次回で再開。無限再試行なし。待機／審査保留のNextCheckAtを先に進める。COMMITTEDで投影／公開失敗時はStatusを戻さずProjectionState/PublicationState=FAILEDとし、上限付きで再開または運用者確認。

## F04｜人による取込審査
専用閲覧・審査リスト/ページ、権限は登録済レビュー担当のみに付与。SharePoint / For a selected item（MYAI_Jobs）から手動実行できる場合は入力としてApprove/Rejectとコメントを指定し、Get itemで状態REVIEW_REQUIREDと固定SnapshotIdentifierを確認。実行ユーザーIDを信頼できるコネクタ情報で確定し、案件レビュアーと照合できる場合にのみMYAI_ApprovalsへCreate item。フロー所有者IDしか取得できない場合はこの方式を使用せず、審査者本人が審査リストに新規行を作成（Created ByをF03が照合、審査列の編集不可、投稿者削除権なし）。Title=JobId=job_id（1ジョブ1最終審査、修正時は別ジョブ）。ジョブや確定データは直接編集しない。理由、固定コピー、差分、出典の確認後に承認。

## F05｜廃止
Teams通知は行わない。MYAI_Jobsの状態・リンク、MYAI_IntakeErrors、Power Automateの実行履歴で結果を確認する。SharePointのビュー（審査待ち、完了、異常、投影未完了）を設定する。Teams通知台帳は新設しない。

## F06｜同じフォルダの保守・再検出
Recurrence（15分）。OneDrive for Business / List files in folder、対象=SourceFolderIdをページングし、受信開始日時以降のMYAI規約ファイルだけをF02同様に検証して未登録job_idを登録。OneDrive内の移動・トリガー停止・生成遅延にも対応する。昔の成果の一括取込は管理者が明示しない限り禁止。既存ジョブは変更しない。同一File ID/版の異常は重複記録しない。長期待機、停止した投影／公開、Currentと最新公開済Committedの不一致、確定行なしのCommittedファイルは保守用ビューに記録。F03以外は確定台帳もジョブ状態も変更しない。回復はF03内の再開処理または新job_idの再提出。確定済元ファイル変更は異常として記録。監視元をフローの出力先にしない。

## Excel表示・追加の自動化（任意）
正本はSharePointの確定データ。Excel Online (Business)標準コネクタ利用時は、承認済みライブラリのExcelに既存23テーブルの同名Tableを用意（PROJECTSは登録台帳から、他22は投影）。ID列は文字列、投影用record_key/last_job_id/last_commit_seq列を加える。F03または別の単一Excelワーカーで確定順のみ、Get a row（Key column record_key）→存在ならUpdate a row、なしならAdd a row into a table。テーブルごとに固定Switch（動的テーブルでは列マッピング解決不能の場合がある）。Excel手動編集と並行書込禁止。ロック時は待機、同じキー再照合、全テーブル成功で投影完了。未完了の版は集計に利用不可。25MB制約や更新遅延があるため大規模案件ではSharePoint等を優先。
フローからTeams投稿、Outlook送信、承認代行、Copilotの起動、客先提出、外部サイトへの送信、図面の変更は行わない。
