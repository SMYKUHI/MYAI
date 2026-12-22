# Power Automate：Teams差分受信方式
Copilot→Teamsチャネル→PA→社内SharePointの固定Current。PA→Copilotは不可。Copilotの生成ファイル保存先も使用しない。
[flow_steps.md](flow_steps.md) はテナントで手動構築する設計書。実際のフローインポート用ZIPではない。会社の接続、権限、承認、アクション利用可否、Teams投稿とクラウドJSON全件参照を実機確認してから有効化する。Pythonはローカル参考実装・試験用であり、PAクラウドがPythonを実行できる前提ではない。

## v2.1 学習
[feedback_flow.md](feedback_flow.md): 既存Teams受信にMYAI_FB2の分岐を追加し、明示的な低リスクW表現ルールを自動反映する構築手順。物件JSONと独立、他分類は審査。
