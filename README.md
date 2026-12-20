# MYAI
コパイロット用の疑似自立型エージェント

## 建築設計管理・設計ナレッジ基盤（初版）
議事録、メール、Teamsチャット、社内外の会議文字起こし、図面・仕様書等を横断し、設計項目を基準に論点を抽出する。案件ごとの要求・設計値・判断経緯を追跡し、過去案件の採用／不採用理由や検証結果を再利用して、確認漏れや設計上の課題を提案する。

### ファイル構成
|場所|役割|
|---|---|
| [masters/design_issue_master.csv](masters/design_issue_master.csv) | 全案件共通の設計項目772件・16列（既存ID維持） |
| [masters/architecture_abbreviations.csv](masters/architecture_abbreviations.csv) | 建築・設備用語辞書706件 |
| [masters/decision_factor_master.csv](masters/decision_factor_master.csv) | 意思決定要因20種類 |
| [masters/master_relations.csv](masters/master_relations.csv) | 既存マスターの関連入力58件を関係表に転記（暫定） |
| [skills/meeting_minutes_skill.md](skills/meeting_minutes_skill.md) | 客先提出用議事録・論点抽出・根拠データ |
| [skills/design_review_skill.md](skills/design_review_skill.md) | 全件照合・横断分析・潜在論点提案 |
| [skills/knowledge_management_skill.md](skills/knowledge_management_skill.md) | 設計知識の抽出・審査・再利用 |
| [schema/data_schema.json](schema/data_schema.json) | データ構造の正本（列、キー、参照、区分値） |
| [schema/README.md](schema/README.md) | ID、状態、記録及び移行ルール |
| [templates/](templates/) | 23テーブルのヘッダー付き空CSV（UTF-8 BOM） |
| [examples/](examples/) | 架空の案件の記入例 |
| [tools/validate.py](tools/validate.py) | CSV・サンプルの構造／参照整合性の基本検証 |

### 処理の流れ
1. 案件ID・対象範囲・取得可能な資料を特定する。
2. 共通マスター全772件を照合し、用途で除外しない。
3. 設計項目 → 案件別設計項目 → 論点 → イベントを対応付ける。
4. 比較案、要求、制約、評価、採否、意思決定要因、検証を記録する。
5. 事実と別に潜在論点を提案する。
6. 許可された過去案件を共通master_idで検索し、適用条件と判断理由を比較する。
7. 人の審査を経て再利用可能な知見を承認する。

### 導入
各スキルのMarkdownと必要なマスター・スキーマを、会社で許可されたCopilotの参照先に配置する。相互参照ファイルが読めるかを検証する。台帳をExcelで運用する場合はCSVを同名のテーブルへ取り込み、ID列を文字列として扱う。Power Automateによる取込・ID発行・重複防止・アクセス制御は別途実装する。
このリポジトリには定義、空テンプレート及び架空の例だけを置く。実際の案件・顧客・社内メール等は会社の承認されたデータ保管場所に保存し、実データをここへ自動送信しない。非表示シートは機密保護とみなさず、客先提出用は内部情報を除いた別ファイルとする。

### 検証
Python 3で `python tools/validate.py` を実行する。検証は構造・参照整合性の基本チェックであり、建築法令適合や設計完了を保証しない。マスターの各項目と法令条文の照合及びCopilot・Power Automate実動作は未検証。

### Power Automate連携（設計）
[automation/README.md](automation/README.md) — 会社OneDriveのCopilot生成ファイル保管フォルダだけを監視する疑似自立型エージェントのフロー仕様。Teams投稿は廃止、Power AutomateからCopilotは呼び出さない。保存先・生成可能形式は実機確認が必要。固定参照元を上書きして次回Copilotが更新済み記憶を使用する[自己更新仕様](automation/memory_cycle.md)、完全版JSON契約、Copilot出力スキル、SharePoint台帳定義、フロー構築手順、受入試験を収録。実フローはテナント内で手動構築・試験する。

### Copilotエージェント本体・登録用スキル
[agent/README.md](agent/README.md) — Agent Builderの本体指示、5つの個別スキルZIP、設定手順、開始プロンプト、統合スクリプト、試験。Copilot Studio不要。最新記憶は承認済みクラウドリンクで参照し、生成フォルダ監視のPower Automateで固定Currentを更新する。
