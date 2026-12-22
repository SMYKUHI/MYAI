# MYAI v2.1 — Agent Builder導入
1. instructions.mdをエージェントの指示へ貼付。
2. dist/にある6個のZIP（source-intake、meeting-minutes、design-review、knowledge-management、memory-dispatch、feedback-learning）を個別のスキルとして追加する。ZIPはエージェント全体のインポート用ではない。
3. ナレッジには会社承認済みの物件台帳、Masters、各物件の固定Currentリンク、許可範囲内の原資料、承認済み知見庫を登録。静的同梱コピーは照合用。更新可否は実際の全文取得・最新版確認を優先する。
4. Teams指定チャネルを用意し、automation/flow_steps.mdに従いPAを構築。受入テストが通るまでは受信のみ。PAからCopilotは起動しない。自動ファイル保存先は使用しない。
5. starter_prompts.mdを参考に操作。定期実行可能なテナントでのみ定期点検を使用する。設定、機能、権限、実際の投稿やJSON全文参照は会社環境で検証が必要。
編集はcanonical sourceを変更し、python agent/build_packages.pyで再生成する。指示8000字、各SKILL.md 20000字未満をビルドで確認する。

## v2.0からの更新
6つのスキルZIPと本体指示を更新。既存物件JSON・共通設計マスターはそのまま。3つの新規学習CSVは固定リンクで参照設定し、[feedback_flow.md](../automation/feedback_flow.md)の分岐を追加する。初期空ファイルで既に蓄積した学習データを上書きしない。テナント内のAutoEnabledは受入完了までfalse。
