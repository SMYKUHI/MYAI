# PAクラウドフロー構築手順（標準アクションを想定）
## 0. 準備
社内の制限付きSharePointに Current/P{p}.json、Masters、Logs/Committed、Logs/Pending、Quarantine を作る。Currentは物件台帳に登録した固定ファイルで初期化。更新時は同じファイルIDに対する「ファイルの更新」を使う。削除・再作成や共有リンクの再発行をしない。バージョン管理を有効化。受信ログとCurrentは社内のみ、公開リポジトリには定義と架空例のみ。
SharePointリスト:
- Projects: P（数値一意）、FileIdentifier、CurrentURL、AllowedSender/Group、Enabled。
- Jobs: Job（文字列一意）、Total、Bytes、Sender、Channel、ReceivedAt、Status（Receiving/Ready/Review/Preparing/Committed/Rejected/Conflict/Quarantine）、P、Base、TargetRev、PendingPath、承認者・結果、エラー。
- Parts: Key（Job+":"+Part一意）、Job、Part、Total、Bytes、Data（複数行プレーンテキスト）、MessageId、Sender。インデックスはJob。
- MasterCandidates: Project、Issue、Candidate、抽象項目、審査、登録番号、改訂、連携状態。管理者のみ承認・採番。
権限のある専用フローサービス接続だけがCurrentを更新する。実際のチーム/チャネル/投稿者IDを許可リストに登録。実案件専用・権限境界別チャネル。フロー自身の投稿・ACK・一般会話は除外。

## A. 受信フロー（新しいチャネルメッセージが追加されたとき）
1. チーム・チャネルを固定し、実際の送信者/接続ID、本文取得可否を実機確認する。返信トリガーは想定しない。実行同時実行数1、トリガー制限に留意。投稿者IDを本文の自己申告で認証しない。
2. 投稿本文をコンテンツ変換「HTML からテキスト」へ。出力に自動改行が入る場合はASCII封筒全体から空白・CR・LF・タブを除去（本文差分そのものには行わない）。例：replace(replace(replace(replace(body('HTML_to_text'), ' ', ''),decodeUriComponent('%0A'),''),decodeUriComponent('%0D'),''),decodeUriComponent('%09'),'')。アクションの内部名は実際の名前へ変更。
3. MYAI2タグは従来処理、MYAI_FB2タグはfeedback_flow.mdに分岐する。その他は無視。Parse JSONで tag/job/part/total/bytes/data を必須とし、追加プロパティ禁止。整数・範囲1<=part<=total<=1000、data長1..8000、本文長<=10000、Job形式を確認。デコード失敗や変換による混入は隔離。
4. Job単位でSender/Channel/Total/Bytesが一致することを確認。Partsキーが存在すればdata等が完全一致する場合のみ無処理。一致しなければ隔離し、既存確定データは上書きしない。一意制約競合は再取得して比較。未着のpartを補完できるまでCurrentに触れない。
5. 受信数と1..totalの連続性を確認。Readyに更新。受信期限を超えた不完全ジョブはエラー通知し、保留または隔離。同一jobの再送は同一断片に限る。

## B. 確定ワーカー（定期実行、同時実行1）
ワーカーだけがCurrentとマスター移行を更新する。長時間の承認待ちは別フローに分離し、承認済ジョブを再取得する。
1. ReadyなJobを取得し、PartsをPart昇順で取得（ページング有効）。Apply to eachの同時実行をOFFにして文字列変数encodedへ連結。count=total、重複なし、全part一致を再確認。
2. base64ToString(variables('encoded')) でUTF-8を復元。ASCII Base64の正規形と長さはbase64(復元文字列)がencodedと一致すること、Base64長から末尾パディングを引いたバイト数がBytesと一致することで検査。Parse JSONでdeltaを検査。封筒jobとdelta.jobの一致、PをProjectsから検索、投稿者の物件権限を検証。ユーザー指定パスへ直接書き込まない。
3. CurrentをファイルIDで読み、json()で解析。version=2、p、rev=base、mr一致、現在承認済みマスター版、矛盾や重複を確認。baseが古い場合はConflict、再送ではなくCopilotが最新データを読み直し新jobを作る。複数物件間のID参照を禁止。
4. 差分の内容を承認者へ提示（原文・旧→新・根拠・削除）。受理前に人が確認。マスター審査は別。承認後、Currentのrevが承認時と同じか再取得。変化していればConflict。
5. 仮適用：CurrentのtをObject変数、highをObject変数として格納。各表の列/参照/不変/削除・管理者制約はdata_schema.jsonを参照（固定列順の正本）。各opについて対象表はallowlistで照合、操作コードと長さ、ID/列型を検査。Filter arrayで行の先頭IDを検索。add: 既存なし、ID>処理開始時high、行長・ID一致、high=max。update: 既存1件、列位置1..列数-1、不変表/管理者列禁止、旧値厳密一致、理由ID有、同一列重複なし。delete: n/imのみ、旧行厳密一致、理由ID有、既存1件。変更行は Select/適用ループで固定位置を置換する（take/skip/unionは重複値を消す場合があるため行の連結にunionを使わない。0..列数-1をrangeで走査、Append to array variableで順序・重複を保持）。対象表も元行順に走査して更新/削除し、addは末尾へ。Objectの更新はCompose setProperty(variables('Tables'),表名,新表) → Set variable Tables（自己参照を回避）。Current側の初期値とhighは別変数に保存。すべての操作を仮適用する。
6. 最終グラフ検査：各表の長さ/ID一意、高水位、型/enum、全整数・配列参照（0例外）、MASTER/FACTORの存在（現在CSVの安全な読取方法を構築）、状態根拠、会議所属/改訂連番/公開範囲、原文不変、循環対象、判断案、削除参照、追加記録の根拠。Python参考実装とschemaを受入テストの比較基準にする。CSVは単純split(',')不可（引用符と改行）。PAで安全なCSV解析を構築できない場合、管理者がCSV版から生成した許可ID一覧を同時に版管理する。**会社環境で全検証が実装・テストできるまでは、自動確定させない。受信のみ有効化し、検証済みの管理者処理に回す。**
7. 書込前に rev=base+1 の完全状態をPendingファイルへ保存し、原差分/承認記録/予定revとともにJob=Preparing。Currentのファイル実体とrevを再取得。同一revかつ唯一の書込ワーカーであることを確認して「ファイルの更新」。再読取し一致確認。Committedログを保存（job・全文差分・旧値・新値・原文の新規変更・承認・時刻・base/targetRev）。JobをCommittedにし、ACKを投稿する。
8. Preparingの再開: Currentが予定状態と完全一致ならログ/Job確定のみ再開。旧状態なら同じ保留済み状態を書き込める。いずれでもなければ隔離。確定済Jobは同一受信としてACKのみ。ログ/ファイル/リストの複数書込は分散トランザクションではないため、途中失敗をこの手順で回復する。一般利用者の直接書込は不可。エラー時は元データを保持する。
9. ACKは {"tag":"MYAI_ACK","job":"...","p":1,"rev":1,"status":"Committed"} 等。Copilotが確定ACK・次回最新revを確認。無限トリガー化しない。

## C. マスター管理（管理者）
候補xを全CSVの同義・階層・重複、機密情報でレビュー。承認した新規項目はCSV末尾へ安定master_idと未使用master_noを追加。既存番号を変更/再採番しない。改訂表と参照用ID一覧を同時に更新。通常受信ワーカーを停止し、Currentのmrを管理者移行（前後版とログを記録）してから候補を承認・該当論点を再ひも付けする。旧候補を却下/類似既存項目へ接続する場合も理由記録。旧mrの待機ジョブはConflict。スキルの静的資料も再ビルド。共通CSVに案件情報を混入させない。
