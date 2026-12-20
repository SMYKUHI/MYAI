# MYAI：Microsoft 365 Copilot Agent Builder 導入用（v1.0）
## 登録するもの
- 本体：[instructions.md](instructions.md) をAgent Builderの「指示」に貼り付ける（8000文字以内）。
- 個別スキル：下記5個のZIPを**それぞれ**「スキル」→ 追加でアップロードする。ZIPを展開してSKILL.mdだけをアップロードする必要はない。エージェント全体をインポートするパッケージではない。
| スキル | 登録用ZIP | 編集元 |
|---|---|---|
| 情報収集・案件識別 | [myai-source-intake.zip](dist/myai-source-intake.zip) | [source_intake_skill.md](source_intake_skill.md) |
| 議事録 | [myai-meeting-minutes.zip](dist/myai-meeting-minutes.zip) | [meeting_minutes_skill.md](../skills/meeting_minutes_skill.md) |
| 設計レビュー | [myai-design-review.zip](dist/myai-design-review.zip) | [design_review_skill.md](../skills/design_review_skill.md) |
| 知識管理 | [myai-knowledge-management.zip](dist/myai-knowledge-management.zip) | [knowledge_management_skill.md](../skills/knowledge_management_skill.md) |
| 記憶更新・生成フォルダ連携 | [myai-memory-dispatch.zip](dist/myai-memory-dispatch.zip) | [memory_dispatch_skill.md](memory_dispatch_skill.md) |
スキル名・説明はYAML front matterに定義。内容とZIPの一覧・文字数・ハッシュは[package_manifest.json](package_manifest.json)。
生成済みの agent/skills/<name>/SKILL.md は確認用。修正は編集元を変更し、パッケージを再生成する。技術的な出力契約は automation と schema の正本を優先。静的参照コピーの版が変わった場合はパッケージも再生成し、古い版を使わない。
## Agent Builder の設定
名前：MYAI — 建築設計業務代理
説明：建築設計のメール・議事録・チャット・会議記録等から設計論点、進捗、判断経緯、確認漏れを整理する。客先用議事録と社内知識を分離し、案件別の固定参照データをPower Automateで継続更新する。
以下はテナント内の手動設定。Copilot Studioは不要。スキル登録機能、利用できる情報源・コード実行・ファイル生成はライセンス/管理者設定に依存。
1. Microsoft 365 Copilot → エージェント作成 → 構成。名前・説明・指示を設定。
2. ナレッジには、次の**会社承認済みSharePoint/OneDriveクラウドリンク**を登録する。GitHubを実案件の保存先や参照口にしない。ファイルのアップロードによる静的埋込をCurrentに使用しない。権限境界ごとにエージェントや参照フォルダを分ける。
   - MYAI_Projects（案件登録台帳）：案件ID、固定CurrentのURL、許可範囲。
   - Masters（共有設計項目・用語・判断要因・依存関係）。
   - Current（案件別最新版ファイル、フォルダ又は各ファイルの共有リンク）。
   - 承認済み横断知見専用の読み取り先（存在する場合のみ）。
   - MYAI_Jobs（利用可能なら。Agent BuilderでSharePointリスト参照数に制限がある場合はProjectsを優先し、Jobsは許可済みの別の取得手段又はユーザー確認。最新性を保証できない場合は更新保留）。
   - 許可された原資料・メール・会議・チャットの参照機能。
  過去版Committed、生成フォルダ、Snapshots、Quarantine、未審査データを最新記憶のナレッジソースに登録しない。
3. 「スキル」から上記5ZIPを追加。コード実行/ファイル作成を、利用者・管理者が必要な範囲で許可。記憶統合スクリプトはネットワークや権限の代替ではない。
4. プレビューで各スキルの発動を確認。JSONのクラウド参照・ファイル実体の全件取得、コード実行、既定フォルダへの自動保存、Power Automateの受信・更新・公開、次回の同一リンク参照を確認。生成フォルダにはMYAI_*.ready.json（検証済Excel搬送のみ.xlsx）だけを受信対象とする。
5. [starter_prompts.md](starter_prompts.md) を開始プロンプトとして運用する。定期実行機能が利用可能な場合のみ、定期点検プロンプトに案件・期間・許可対象・更新許可を指定。Power AutomateからCopilotを呼出さない。
## テスト
[acceptance_tests.md](acceptance_tests.md)。本リポジトリのファイルは定義と架空例のみ。会社環境へエージェント登録・実動作は未実施。JSONがナレッジソースとして全文取得できない場合は監視フローを有効化せず、別の参照方式（例：実機検証済Excel）を検討する。
## 改訂と再生成
Python 3標準ライブラリでリポジトリ直下から次を実行。
```
python tools/validate.py
python automation/check_memory.py
python agent/build_packages.py
python agent/validate_agent.py
```
編集元はバージョン管理し、生成されたSKILL.md・ZIPを再生成する。議事録の文末規則などは既存編集元を変更する。マスターの更新時は schema/master_revision と automation/result.schema.json を整合させてからビルド。実案件データをパッケージに混入させない。
## 公式資料
- エージェント作成・指示8000文字：https://learn.microsoft.com/en-us/microsoft-365-copilot/extensibility/agent-builder-build-agents
- Agent BuilderのスキルZIP登録：https://learn.microsoft.com/en-us/microsoft-365-copilot/extensibility/agent-builder-add-skills
- スキルの上限・ファイル形式：https://learn.microsoft.com/en-us/microsoft-365-copilot/extensibility/declarative-agent-skills
- ナレッジソース：https://learn.microsoft.com/ja-jp/microsoft-365-copilot/extensibility/agent-builder-add-knowledge
