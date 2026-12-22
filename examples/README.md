# 架空のデモ
project.initial.json（templates）にdelta.01.jsonを適用してproject.rev1.json、そこにdelta.02.jsonを承認付きで適用してproject.rev2.jsonを得る。2版とも同じ見出し記録を再利用し、変更文章のみ追記。minutes.rev1/2.txtは原文復元結果。teams.posts.jsonlはdelta.02の投稿例。会社データを含まない。
参考実装：python agent/scripts/project_memory.py apply examples/project.rev1.json examples/delta.02.json /tmp/rev2.json --approved（ローカル試験用、権限認証ではない）。

## 学習例（架空）
feedback.delta.add.json→feedback.writing.rev1.csv、feedback.delta.update.json→rev2、feedback.delta.retire.json→rev3。feedback.candidate.jsonは用語審査、feedback.teams.posts.jsonlは送信封筒例。実際の初期学習マスターは空。参考実行: python agent/scripts/feedback_memory.py apply masters/writing_rule_master.csv examples/feedback.delta.add.json /tmp/rules.csv --kind W --scope 1 0 --simulate-auto（認証ではない）。
