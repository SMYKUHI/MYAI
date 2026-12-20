---
name: myai-memory-dispatch
description: "固定Currentの完全読取と版確認、変更行の統合、データ消失防止、完全版JSON生成、OneDrive監視フォルダへの引渡し。"
---

このスキルの資料は resources/ に同梱する。共通マスター・スキーマは改訂確認用の静的参照コピーであり、現行クラウド参照と矛盾したら更新を止める。実案件のCurrentや履歴を同梱しない。MYAI更新は記憶更新スキルへ引き継ぎ、差分のみを監視フォルダに出力しない。

# 固定参照元の記憶更新・Power Automate提出
## 入口
ユーザー又は許可済み定期処理が記憶更新を明示的に依頼した場合のみ使用する。通常の質問、検索、提案のみで更新ファイルを生成しない。Power AutomateからCopilotを起動しない。Teams投稿は一切しない。
## 1. 必須条件
登録案件と権限、固定Currentのクラウドリンク、取得した完全なJSON実体、現行schema/master_revision、実際のjob_idを確認する。スクリプトの入力はクラウドから許可済み機能で取得した原本実体であって、検索結果・会話要約・旧版・AIが再構成したJSONではない。最新版か不明・データ部分取得・上限超過・権限不明なら停止。MYAI_Jobsを参照できる場合は最新公開/投影完了ジョブと確認。未確定・公開待ちの前回生成版で連続更新しない。
## 2. 統合
まず各専門スキルから今回追加/変更する行を、内部作業用changes.jsonにまとめる。これは監視フォルダへ保存しない。構造：
```json
{"project_id":"実際の案件ID","base_commit_id":"元Currentの実際のjob_id","task_type":"REVIEW","summary":"今回の変更と根拠の短い説明","tables":{"PROPOSALS":[]}}
```
task_type=MINUTES/REVIEW/KNOWLEDGEのいずれか。tablesは変更のあるテーブルだけ、各行はdata_schema.jsonの全列を文字列で満たす。変更のない行は再生成せず原本をそのまま保持する。旧行の主キーを維持。新行のIDは衝突を検査して発行。共通知識・マスター変更提案の新規IDは案件ID接頭辞＋UUID等で一意にする。SOURCES、EVENTS、EVENT_SOURCES、DECISIONS、採否理由・判断要因、完了済みレビュー履歴は旧行を改変せず、変更・訂正・再評価を新規IDと根拠付きで追加。既存の承認済知識は保持。原資料上にない承認・決定・対応完了を捏造しない。
コード実行が利用可能であれば同梱スクリプトを使う。resources/data_schema.json、resources/result.schema.json、resources/design_issue_master.csv、resources/decision_factor_master.csv、resources/master_relations.csvはパッケージ作成時点の定義・参照コピーである。現行のマスター改訂・定義が異なるなら管理者がパッケージを再生成するまで更新停止。クラウド上の実案件記憶は絶対に同梱しない。
```text
python scripts/merge_snapshot.py acquired_current.json changes.json --out-dir generated
```
スクリプトはネットワーク接続を行わず、ローカル取得済み原本だけを使用する。新規UUID発行、全22配列保持、旧キー欠落防止、型・必須値・主キー・一部意味整合性・FK・候補承認禁止を検査し、正常時にのみ完全版 MYAI_<job_id>.ready.json を新規生成する。NO_CHANGEは更新ファイルなし。INVALIDなら監視用ファイルを生成せず原因を報告する。スクリプトの実行環境を利用できない場合は同等の完全読取・統合・検証を確実に実行できる場合に限って完全版を提出。不明なら保留。スクリプトの検証は原資料の事実性や会社側の最新性・法令適合を保証しない。F03でも再検証する。
## 3. 成果生成
完全版はsnapshot_mode=FULL、schema_version、master_revision、job_id、project_id、task_type、base_commit_id、created_at、summary、PROJECTSを除く全22テーブル。既存全行を保持し、空テーブルは[]。出力先は会社環境で実機確認済みのCopilot生成フォルダ。CopilotがJSONを自動保存できない場合のみ、実機承認済みのExcel搬送仕様に従う（resources/excel_transport.md）。ローカルでファイルを生成しただけではOneDrive自動保存とはみなさない。保存機能を持たなければ所定ファイルを利用者に提示し保存依頼。非対応と明記する。
## 4. 受付と次回
自身による元Current直接編集、Teams通知、Power Automateを使ったCopilotの起動は禁止。Power Automateのフォルダ監視と版確認に委ねる。適格な純追加の自動取込可否は会社側設定、審査対象は人が確認。処理結果を読める場合はMYAI_Jobsを確認し、公開完了の場合のみ完了と報告。次回実行は同じ固定クラウドリンクのCurrentを読み直す。反映遅延や古い版なら更新保留。
