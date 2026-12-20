# データモデル v1.0.0

共通マスターは全案件に一つ。案件の実体は必ず project_id を付す。PROJECT_ITEMSは project_id・master_id・scope_id の組を原則一意とする。同一案件で同じ項目を複数の室・系統に展開できる。
```mermaid
flowchart TD
    M[MASTER 全案件共通] --> PI[PROJECT_ITEMS 案件別設計項目]
    P[PROJECTS] --> PI
    P --> L[LOCATIONS]
    L --> PI
    PI <-->|ISSUE_ITEM_LINKS| I[ISSUES 論点]
    I --> E[EVENTS 協議・変更履歴]
    S[SOURCES 原資料] --> E
    I --> R[REQUIREMENTS 要求・制約]
    I --> O[OPTIONS 比較案]
    O --> V[EVALUATIONS 評価]
    I --> D[DECISIONS 意思決定]
    D --> F[DECISION_FACTORS 要因]
    D --> DR[DECISION_OPTION_RESULTS 採否理由]
    I --> A[ACTIONS 対応]
    E --> K[KNOWLEDGE_EVIDENCE 知見根拠]
    D --> K
    K --> N[KNOWLEDGE 共通知識]
    N <-->|KNOWLEDGE_MASTER_LINKS| M
    M --> C[COVERAGE 照合結果]
    C --> PP[PROPOSALS 確認候補]
```

## 運用規則
- data_schema.json と templates が列の正本。各CSVは1行1レコード、ID・コードは文字列。IDは台帳で衝突確認して発行する。project_idが不明なら保留。
- 案件固有テーブルの主キー・外部キーには project_id を含める。共通マスターと知見のIDにproject_idを付さず、KNOWLEDGE_EVIDENCEで根拠案件に遡る。
- MASTER_RELATIONS は「入力候補 → 影響先」の向きで管理する。双方向の関係や循環はあり得るため、依存関係から自動決定しない。
- 同一論点の主項目はISSUES.primary_item_id及びISSUE_ITEM_LINKSのPRIMARYで一致させ、RELATEDは複数許容する。マスター外論点の主項目は空欄可。
- 原資料の発信日とイベントの日を区別。日付はISO 8601を使用。単位・条件は保持。空欄は情報不明又は未適用を区別して説明し、状態はUNKNOWNを使用する。
- EVENTSは原資料に基づく事実・発言。決定、承認、検証、対応完了、対象外にするには根拠イベントが必要。情報不足は未知のまま保持。既存決定の変更・訂正は新規履歴及び参照を追加し、古い履歴を消さない。
- DECISIONSは一回の意思決定、DECISION_OPTION_RESULTSはその決定時点の案ごとの採否理由。決定要因は分類ID＋文章＋根拠。複数の要因は別行とする。理由が原資料で確認できない場合、作らない。AIの推察はPROPOSALSへ分離する。
- CURRENTの情報は便宜上PROJECT_ITEMS、ISSUES、OPTIONS、ACTIONSに保存するが、根拠のあるイベントから再構成する。重複取込時はsource_id、原資料内位置、対象、発言内容、訂正関係を照合する。連番発行と競合処理は取込側で実装する。
- COVERAGEは全件を処理した実績。未処理master_idは当該review_idのCOVERAGEとMASTERの差分。資料不足はUNKNOWN、検索範囲内で見つからない場合はNOT_FOUND、明示的な未協議のみNOT_DISCUSSED。全件処理と全件決定を混同しない。
- KNOWLEDGEは候補として生成し、人が承認。根拠案件のアクセス権限・共有範囲を確認する。不明な適用条件や反例を省略しない。別案件へ採用値を転用する場合は現在案件での評価・決定・承認を別途記録。
- 実際の案件データは会社許可済みの保存先に置く。本リポジトリに投入しない。

## 旧版との互換
旧ISSUES.master_id／ISSUE_MASTER_LINKSは、対象別PROJECT_ITEMSのitem_idとISSUE_ITEM_LINKSへ移行する。旧location文字列はLOCATIONSへ対応させる。旧master_id、project_id、issue_id、source_id、event_id、action_idは保持する。旧PROPOSALSの列は正本の定義へ対応させ、根拠・推察・確認先を失わない。実データの移行・Excelコネクタ変更は行っていない。
