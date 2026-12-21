# 架空のデモ
project.initial.json（templates）にdelta.01.jsonを適用してproject.rev1.json、そこにdelta.02.jsonを承認付きで適用してproject.rev2.jsonを得る。2版とも同じ見出し記録を再利用し、変更文章のみ追記。minutes.rev1/2.txtは原文復元結果。teams.posts.jsonlはdelta.02の投稿例。会社データを含まない。
参考実装：python agent/scripts/project_memory.py apply examples/project.rev1.json examples/delta.02.json /tmp/rev2.json --approved（ローカル試験用、権限認証ではない）。
