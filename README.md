# MYAI v3.3.0 — Copilot Agent Builder 導入セット
本体指示1、登録用スキル8、初期Excel7、手順書1の17ファイル。必要なスキーマ、CSV、実行スクリプトはスキルZIP内のresources/・scripts/に同梱。外部サービス・Power Automate・Teams中継を前提にしない。
## 1. エージェント登録
1. Agent Builderでエージェントを新規作成または既存MYAIを編集し、instructions.mdを本体指示欄に貼り付ける。
2. skills/内の8 ZIPを解凍せず個別に登録（旧版同名スキルは新版へ差替え）。スキル名が重複しないことを確認する。
3. 以下の会社承認済みSharePoint/OneDriveフォルダを作成または既存のものを使用し、許可範囲のフォルダリンク・メール・Teams・会議等をナレッジに設定する。ファイルのアクセス権は管理者/本人が確認する。実案件データや機密を外部GitHubへ送らない。
4. 既存v3.xからの更新は現在の正本・過去版を引き続き使用する。初期Excelを既存フォルダへ上書きしない。
## 2. 初期Excel（新規導入時だけ）
MYAI配下のフォルダ。初期ファイルの頭文字で識別する。
| 初期Excel | 配置先 | 内容 |
|---|---|---|
| MASTERS_ | Masters/Versions | 設計項目・用語・要因・関連関係 |
| REGISTRY_ | Registry/Versions | 案件台帳 |
| PROJECT_ | Projects/P1/Versions | 架空の空案件1 |
| TASKS_ | Personal/U1/Tasks/Versions | 架空の空の本人タスク1 |
| W_ | Rules/W/Versions | 共通の文章・資料表現ルール |
| R_ | Rules/R/Versions | 共通の確認・レビュー手順 |
| B_ | Rules/B/Versions | 共通の業務・資料作成手順 |
P1/U1は空の初期例。実物件・本人のID、アクセス権、フォルダURLを明示。初期PROJECT/TASKSを別IDの既存データへ置換禁止。台帳の物件番号・フォルダリンクを管理者が更新・検証する。実案件の場合、記憶更新スキル内 resources/project.initial.json を使い init-project で作成。本人番号に合わせ init-tasks で生成。図面台帳は Projects/P<p>/DRAWINGS/Versions に init-drawings で初回生成する（空の例を混ぜない）。資料出力は案件専用Deliverables/内部Draftsなど公開範囲の分けられたフォルダへ。
本人専用の学習ルールは Personal/U<owner_no>/Rules/W/Versions、R/Versions、B/Versions を新設し初回だけ init-rules W 4 <owner_no> <output_dir>（R、Bも同様）で空Excelを生成。scope=[4,owner_no]。共通W/R/Bと混ぜない。既存個人・顧客・案件専用フォルダも適用範囲ごとに分離する。本人のルールは全担当物件に適用できるが、他者や全社ルールを勝手に変更しない。
## 3. 初回のテスト
架空案件で、最新ファイルの完全な一覧・ファイル実体の取得、コード実行、検証済Excelの指定フォルダへの保存と再取得・hash照合を試す。検索による断片取得や書き出しリンクは完全取得/フォルダ保存ではない。Copilot利用環境と権限で未対応の場合、検証済みファイルを利用者が指定フォルダへアップロードする方式にする。保存未確認・親版不明・分岐があれば更新しない。各スコープに単一更新者。旧版は保存し、同名上書きしない。
## 4. 自動タスクの起動
Copilot Chatの定期タスクで本エージェントを利用可能な場合、任意時刻（例: 8:00・13:00・16:30）で実行。会社テナントではスキル、コード、メール/Teams、ファイル保存が定期起動でも使えることを「今すぐ実行」で確認する。利用できなければ同じプロンプトを手動実行。Excelを置くだけでは起動しない。
> MYAIのタスク管理スキルに従って本人の最新TASKSを実体取得・確認し、許可されたメール、Teams、予定、会議、図面等から7種類の業務を抽出・登録、既存タスクを追跡し、期限・優先度に従い処理してください。完了根拠と確認事項を残し、最新の学習ルールを適用して、Excelの次版を指定フォルダに保存・再取得検証してください。未確認・保存不可は明示し、相手への送信、アンケート提出、契約確定等は承認なく行わないでください。
## 5. チェックバック
本人が作業や成果物に改善指示を出すと今回修正に加え、条件・規則・例外・対象業務を抽象化し本人専用W/R/Bへ反映する。業務=00全業務、01議事録、02レジメ、03返信追跡、04アンケート、05雑務、06図面変更履歴、07増減表。対象や条件が限定される場合はその範囲だけに適用。本人の明示的な低リスク改善は追加確認なく更新、事実・法令・安全・権限・判断基準等の変更や曖昧な内容は確認。既存ルールそのものを修正する場合は同じIDを更新、明確に廃止された規則は承認済み経路で廃止。スキルZIPの自己書換えではなく、常時参照する最新ルールExcelを更新する。
次の業務で最新W/R/Bを読み込み適用し、今回修正、学習内容・適用範囲・更新結果を報告。直接保存が実機で利用不能なら未反映とし、アップロード待ちの新版を提示する。
## 6. 実行時の補助ツール（ZIP内部）
実行スクリプトはスキル内 scripts/office_memory.py、関連する project_memory.py / feedback_memory.py / task_memory.py / drawing_memory.py。利用可能なCopilotのコード実行環境で実行する。構造を検証するもので外部権限を自動認証しない。--authorized/--approved等は実際に確認済みの権限・承認入力のみ。
- inspect / latest / export-data: 正本確認と論理データ取得。latestは完全な版一覧を渡す。
- init-project <resources/project.initial.json> <masters.xlsx> <p> <output_dir>、init-tasks <owner> <output_dir>、init-drawings <p> <output_dir>、init-rules <W|R|B> <scope_type> <scope_id> <output_dir>: 新規初期化のみ。
- export-csv <master_or_registry.xlsx> <output_dir> → 管理者が対象CSVを更新 → admin <base.xlsx> <csv_dir> <output_dir> --approved。設計マスター変更時は関連物件のmr移行にmigrate-masterを使用。管理者の認可必須。
- project / tasks / drawings / rule: 各スキルが検証済差分を適用する。tasks/drawings/ruleは必要な全履歴を渡す。restore: 議事録原文復元。drawing-report: 比較単位別の数量・増減を計算する。applicable-rules: タグに対応するルール候補を選ぶが条件評価・最新版確認はエージェント側。
## 7. 実機確認（本番前）
- 議事録の原文・改訂復元、論点参照、772項目・706用語の全件アクセス。
- タスク重複防止・期限・未返信/未回答判定・途中復旧・証拠に基づく完了。
- 図面新旧版の対応・比較精度、数量/価格未確認、単位違い・比較基準混在・二重計上防止。実図面を読めない場合は確認待ち。
- 全7業務で本人の指摘をW/R/Bへ反映し、業務コード限定・全業務適用・再登録防止・既存規則更新/廃止・過去版復元と次回成果物改善を確認。
- スキルや保存機能の制限、更新失敗、競合、権限不足では更新確定しない。
