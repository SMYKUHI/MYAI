# Power Automate構築手順
## 0. 共通設定
設定値：SiteAddress、LibraryName、ReadyFolder、SnapshotFolder、CommittedFolder、Quarantine、InputTeamId、InputChannelId、OutputTeamId、OutputChannelId、MasterRevision、MaxResultBytes（初期5 MiB、実測調整）、FileWaitHours（24）、MaxBatch（10）、PollMinutes（3）。固定の環境値と台帳の信頼済み項目に限る。初回は1つの承認済みアクセス範囲で試験。
SharePointリストは列の内部名を英数字で作り、TitleをJobIdとして必須・一意（インデックス）に設定。RequestKeyには同じ制約。F01/F02/F06がCreate itemで競合した場合、既存の同一JobIdをGet itemsで照合し、同じ案件・成果なら何もしない。既存行の状態を受付処理で巻き戻さない。異なる案件は拒否。権限・接続障害は重複として扱わない。
ジョブIDは小文字正規化済みの36文字のUUID文字列（16進小文字と4つのハイフンのみ、8-4-4-4-12桁）。大文字を含む入力は修正を要求する。PAにはisGuidを仮定しない。length/split、各グループ長、文字列splitとFilter arrayで英数字16進以外を検出。ProjectIdは案件台帳との完全一致、OData条件は信頼済み入力か単一引用符を二重化して使用。環境値で固定したパス以外には書き込まない。

### ファイルの非上書き保証
各 Create file は「同名拒否」をテストで確認する。標準アクションの挙動が上書きになる環境では、SharePointコネクタの Send an HTTP request to SharePoint を使用：POST `_api/web/GetFolderByServerRelativeUrl('固定のサーバー相対フォルダ')/Files/Add(url='検証済みUUID.json',overwrite=false)`。本文は元ファイルのバイト列（アップロード後のバイト照合を必須とする）。サイトURL・フォルダは固定、ファイル名のみ検証済UUIDと固定拡張子。これはSharePoint内の操作でありCopilot/API呼出しではない。会社のポリシーでアクション禁止、かつ非上書き保証不能なら確定・直接DATA取込を有効にしない。参考: https://learn.microsoft.com/en-us/sharepoint/dev/sp-add-ins/working-with-folders-and-files-with-rest

## F01｜Teams受信
1. Microsoft Teams / When a new channel message is added（チーム、専用受付チャネル選択）。このトリガーは新規ルート投稿用、返信は除外。
2. 投稿本文・投稿ID・作成者IDを取得（必要に応じGet message details）。HTML to textで本文を平文化、trim。改行やリンクの自動整形による不正JSONは拒否。
3. Condition: startsWith(body,'MYAI|READY|') または設定ON時のみ startsWith(body,'MYAI|DATA|')。通常会話、通知、ロボット、未知の種類は無視。
4. READY: split本文を4要素に分割、案件IDとjob_idを検証。MYAI_Projectsを参照し、Active、許可チャネル、作成者の許可を確認。JobIdをTitle、RequestKeyを 'JOB:' + job_id、OriginをTEAMS、状態WAITING_FILEとし、Create item。ファイル未着でも受付。
5. DATA: prefixを除いてParse JSON（result.schema.json）。JobId/ProjectId/作成者/サイズを照合。存在する同名ファイルは読んで同一内容であることを確認、異なる内容は隔離候補。新規のみSharePoint / Create file（ReadyFolder、job_id.ready.json）。F02に登録させる。F01の許可済みサービス接続で書かれたファイルのみ、F02の作成者照合でサービス主体を許可する。ファイル作成の競合時は既存を再取得して照合。SharePoint側のバイト列を正本とし、空白等の違いも衝突とみなす。DATAは初期OFF。
6. Catch Scope（Configure run after: failed/timed out）: MYAI_IntakeErrorsに理由・投稿IDを記録し機密本文を載せない。成功の通知はF05に集約。

## F02｜SharePointフォルダ受信
1. SharePoint / When a file is created (properties only)、Site Address、Library Name、Folder=ReadyFolder（実際のライブラリ階層を選択）。古い非推奨フォルダトリガーを使用しない。
2. ファイルのみ、Ready直下、末尾 '.ready.json'、UUID名、サイズ制限、作成主体とサイト範囲を検証。下位・出力・作業・一時ファイルは無視。
3. Get file content（Identifier）。読み込み前後のメタデータ（バージョン/ETag/サイズ）一致を確認。Parse JSON。job_idとファイル名一致、範囲内のproject_idと登録/作成者権限、master_revisionを検査。必要なら遅延再取得。元ファイルに変更があれば受信保留、F06で再確認。
4. SharePoint / Create item（MYAI_Jobs）：Title=job_id、RequestKey=JOB:job_id、ProjectId、TaskType、Origin=FOLDER、Status=WAITING_FILE、FileIdentifier等。競合は共通設定に従う。F01登録済みの案件と明示値が異なる場合は新しい行を作らずエラー。
5. Parse失敗/権限違反はMYAI_IntakeErrorsへ。短時間の作成遅延はF06が再確認。異常ファイルは権限境界を保って隔離（コピー、原本の削除はしない）。ファイルが最終名の後に編集される運用は禁止。

## F03｜唯一の確定処理ワーカー
1. Recurrence、3分間隔。トリガー同時実行制御ON、並列数1。Apply to eachも並列OFF、1回10件程度。F03のみ状態・CommitSeq・確定台帳を書き込める。処理詰まりはF06で検出。F01/02は受付のみ、F04は審査記録の新規作成のみ。
2. Get items（indexed Status、待機・審査・COMMITTEDかつProjectionState未完了の回復対象を別々に取得）。各カテゴリを上限付きで処理し、保留中の審査・未着待ちで新規受付を飢餓状態にしない（NextCheckAtを過ぎたもののみ、次回確認時刻／ID順、ページング）。案件の最新確定JobIdを同一ProjectIdかつStatus=COMMITTEDでCommitSeq降順1件取得。初回は空。最新番号+1を確定時に採番。
3. WAITING_FILE: 確定名からSharePoint / Get file metadata using path、Get file content using path。404はFileWaitHoursまでは待機継続。403/接続異常はリトライ／エラー。未着期限超過はERROR。ファイル作成者・権限・サイズ・実際のライブラリ／フォルダもF02と同様に照合する（Teams経由の待機ジョブも例外なし）。メタデータ前後照合し、固定コピーをSnapshots/<job_id>.jsonへ新規作成。同名があれば元バイト一致のみ許容（Get file contentの同じ形式の出力を比較。バイト列のBase64表現、文字コード変換後の文字列を混同しない）。コピーがある場合は原本を使わず固定コピーで検証を再開。異なる内容はCONFLICT。スナップショットへの書込みはワーカー専用。
4. Scope VALIDATE（Parse JSONのスキーマはresult.schema.jsonの内容を設定）:
   - project_id、job_id、master_revision、task_type、base_commit_id、成果サイズ、案件の権限を信頼済み台帳と照合。JSON Schemaだけに依存せず次の条件をフローでも実施する。
   - `tables` の既知22テーブルだけ許す。各テーブルについて、固定名の配列を参照（未出力は空配列）、各行の列・必須値・enum、主キー全要素を schema/data_schema.json に合わせて検査。追加列・未定義テーブル・空の必須値は拒否。Parse JSONアクションで未対応のschema制約はCondition/Filter arrayで明示検査。テーブルごとにApply to eachを用い、主キー（下記RecordKey）を配列に蓄積、重複を先に検出。PROJECTSの書込は禁止。
   - 各 project_id は案件一致。MASTER/FACTOR_MASTERは管理者が同改訂のCSVを読取専用リストへ取り込んだIDと照合。FKは同一受領バッチまたは確定済み案件状態で解決、空はnullableの場合のみ。PROJECTSは登録台帳。循環や親子階層異常は審査対象。異案件のデータへの書込み不可。
   - RecordKeyは `base64(string(createArray(tableName, key1, key2,...)))` 相当の固定順JSON配列から作る（JSON配列表現は全フローで同一にする）。SharePoint単一行文字列255文字以内を契約とし、超える場合は拒否して短いIDで再作成。曖昧な区切り文字連結は禁止。
   - 過去に確定済みのSOURCES/EVENTS/EVENT_SOURCESは同一キー同一内容の再送だけ許容し、変更は新IDと訂正イベントで表現。その他の状態表は明示された行だけ更新対象で、省略は削除しない。反映前に旧行と新行の比較を審査画面に出す。承認・決定値は元の根拠を審査（取込承認とは区別）。
   - 全案件共通キーのknowledge_id/change_idは案件ID接頭辞とUUID等で一意にし、他案件の既存キーと衝突する場合は拒否。知識系行も成果案件の権限内に留める。KNOWLEDGEはCANDIDATEかつUNVERIFIED/PARTIALで、今回バッチの同案件KNOWLEDGE_EVIDENCE必須、KNOWLEDGE_MASTER_LINKSは今回知識のみ、Master変更提案もCANDIDATE。共有マスターの自動更新はNG。知識の他案件への公開は別途人が審査。
   - 正規のデータであっても法令適合／完了を保証しない。機械検証で扱えない制約は審査必須。未実装チェックがある間は確定処理を有効にしない。
5. VALIDATE成功→SnapshotIdentifier、TaskType、BaseCommitId、ValidatedAt、状態REVIEW_REQUIREDをUpdate item。失敗→INVALIDまたはCONFLICT。スナップショットは版を固定し、審査者に参照先・変更概要を知らせる。提出元の再編集は審査済みの内容を変更しない。
6. REVIEW_REQUIRED: MYAI_Approvalsからjob_id+SnapshotIdentifierに対応する審査記録を取得、許可済みレビュアーが登録したかCreated Byで確認。拒否→REJECTED。承認→最新確定JobIdを再取得、base_commit_id不一致→CONFLICT（新しい現行状態で再出力）。既存行・FK等も現行状態で再検査。審査はデータ取込許可のみ。
7. 確定：Committed/<job_id>.jsonへスナップショットの同一バイトをCreate file（上書き不可。同名は内容一致を確認）。Update itemでCommittedIdentifier、CommitSeq、CommittedAt、ProjectionState=PENDING、Status=COMMITTEDを一度に記録。このリスト更新が確定境界。単なるファイル存在では確定と見なさない。クラッシュ後は状態を再取得し、未確定でファイルが存在すれば同一バイトかつ基準コミット一致の場合のみ再開。違えば隔離・審査。JobId重複は再登録しない。
8. 投影: MYAI_Records（本構成では必須）へ、確定順に1コミットずつ新規/更新。Get itemsでRecordKey一致の行を検索、同じLastJobId/LastCommitSeqなら再実行はno-op、新しい番号で既存行をUpdate item、未存在はCreate item。古いコミットの上書き拒否。全行成功後だけProjectionState=DONEとし、同案件の次の確定前に前の投影完了を待つ。部分投影は読取に使わない。正本からの再構築可能。投影検証・差分比較用にMYAI_Recordsを必須とする本構成では、初回空台帳から投入して以降、投影完了した現況を参照する。
9. Scope TRY/CATCH、実行ID・処理段階・エラー区分を台帳へ記録。429/5xx等には上限付きリトライ（既存内容照合後のみ）。INVALID/CONFLICT/REJECTED/権限違反は再送で強行せず人が原因を確認、新job_idで修正。途中停止は次回で再開。無限再試行なし。待機／審査保留のNextCheckAtを先に進める。COMMITTEDで投影失敗時はStatusを戻さずProjectionState=FAILEDとし、上限付きで再開または運用者確認。

## F04｜人による取込審査
専用閲覧・審査リスト/ページ、権限は登録済レビュー担当のみに付与。SharePoint / For a selected item（MYAI_Jobs）から手動実行できる場合は入力としてApprove/Rejectとコメントを指定し、Get itemで状態REVIEW_REQUIREDと固定SnapshotIdentifierを確認。実行ユーザーIDを信頼できるコネクタ情報で確定し、案件レビュアーと照合できる場合にのみMYAI_ApprovalsへCreate item。フロー所有者IDしか取得できない場合はこの方式を使用せず、審査者本人が審査リストに新規行を作成（Created ByをF03が照合、審査列の編集不可、投稿者削除権なし）。Title=JobId=job_id（1ジョブ1最終審査、修正時は別ジョブ）。ジョブや確定データは直接編集しない。理由、固定コピー、差分、出典の確認後に承認。

## F05｜結果通知
Recurrence（5分）。専用結果チャネルにTeams / Post message in a chat or channel、Post as Flow bot（利用不可なら許可構成のユーザーとして投稿）、対象JobId・案件ID・状態・件数・審査/原因への社内リンク。生のメール、トランスクリプト、内部知見は転記しない。通知のみ、Copilot呼出なし。
MYAI_Notificationsで Title（NotificationKey）=job_id+':'+state の一意行を作成して送信管理。送信成功後に送信済み記録。途中失敗は再通知可能だが、Teams投稿成功後に記録失敗した場合は重複通知の可能性がある（JobId+状態で識別）。通知障害で確定を取り消さない。

## F06｜保守・再検出
Recurrence（15分）。Get files (properties only)でReady直下をページングし、未登録job_idをF02同様に検証し登録。既存ジョブは変更しない。受領異常を重複キー（ファイル識別子と版）で記録。長期待機、停止した投影、失敗した通知、確定行なしのCommittedファイルは運用者へ報告。F03以外は確定台帳もジョブ状態も変更しない。回復はF03内の再開処理または新job_idの再提出。確定済元ファイル変更は改ざん疑いとして記録。

## Excel表示・追加の自動化（任意）
正本はSharePointの確定データ。Excel Online (Business)標準コネクタ利用時は、承認済みライブラリのExcelに既存23テーブルの同名Tableを用意（PROJECTSは登録台帳から、他22は投影）。ID列は文字列、投影用record_key/last_job_id/last_commit_seq列を加える。F03または別の単一Excelワーカーで確定順のみ、Get a row（Key column record_key）→存在ならUpdate a row、なしならAdd a row into a table。テーブルごとに固定Switch（動的テーブルでは列マッピング解決不能の場合がある）。Excel手動編集と並行書込禁止。ロック時は待機、同じキー再照合、全テーブル成功で投影完了。未完了の版は集計に利用不可。25MB制約や更新遅延があるため大規模案件ではSharePoint等を優先。
F03/F05等からOutlook送信、承認代行、Copilotの起動、客先提出、外部サイトへの送信、図面の変更は行わない。
