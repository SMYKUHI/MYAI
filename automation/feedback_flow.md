# チェックバック自己学習（MYAI v2.1）
既存MYAI2の物件処理と分離し、同じTeams受信基盤にMYAI_FB2の分岐を追加する。Power AutomateからCopilotを起動しない。新しいフローは手動構築用設計で、テナント実装済みではない。
## 1. 準備
- Masters配下に writing_rule_master.csv、review_rule_master.csv、behavior_rule_master.csv（同梱初期CSV）を作成し、各ファイルを固定リンクでCopilotの参照元にする。空テンプレートから開始。既存業務マスター及び物件JSONはそのまま。CSVはUTF-8/BOMなし/LF/ヘッダー固定、本文1行/レコード。初期CSVは配布物のまま置き、Excelで開いて再保存しない。
- 顧客/物件限定ルールは権限を分離した専用フォルダ・専用CSVと専用チャネルに用意する。対象不明の場合は全案件への昇格禁止。単発の事実訂正はMYAI2物件処理へ。
- RuleTargetsリスト: Key=kind+scope_type+scope_id（ユニーク）、FileIdentifier、CurrentURL、AllowedSender/Group、ChannelID、Enabled、AutoEnabled（初期false）、AuthorizedReviewers。対象キーは台帳でのみ決定する。T/Dは固定の管理者候補キューにマップし直接書込み禁止。汎用化文言のみに限定する。
- FeedbackSourcesリスト（制限付き）：FeedbackUUID、原資料版/レビュー発信者ID/箇所の安定キー、Scope、Author、Explicit、Authorized、ApprovedForAuto、確認者、元資料の許可された参照。チェックバックの識別子と重複防止の台帳。実際のレビュー権限者からの明示的依頼、又は事前に認可した正規チェックバック入口を用いる。ユーザーがCopilotへ直接チェックバックするときは、PA受信時の実投稿者が許可されたレビュー権限者であり、その投稿が当人の意図を反映することを事前に認可した運用で確認する。サービス投稿者しか観測できず、原レビュー発信者と意図を検証できない経路はAutoEnabled=false。本文の自己申告basis、feedback UUIDのみで認可しない。事前に信頼済みの直接フィードバック運用を登録した場合、実投稿者がその権限者本人のIDであることを確認して、初回受信でFeedbackSourcesに当人・チャネル・元メッセージID・feedback UUIDを記録できる（別の事前手作業登録を必須としない）。この経路で確認できるのは本人の承認済み投稿経路であることまでであり、修正意図の意味検証はエージェントの規則・運用試験に依存する。
- 既存Jobs/PartsにTagを追加。Jobが一意、PartsはJob:Part一意とし、Tagも全断片一致。FeedbackApplyリストはFeedbackUUID+kind+scopeを一意キー、CommittedJob、TargetRev、State。曖昧/未承認/廃止/T/DはFeedbackReviewリストに保留。原文・個別顧客情報を共有学習CSVへ載せない。
## 2. 受信
既存TeamsトリガーとHTML→テキストの正規化を共用。tagがMYAI2なら従来フロー、MYAI_FB2なら以下。その他は無視。既存と同じBase64分割、各封筒10000バイト/断片8000文字、全断片のjob/tag/total/bytes/送信者/チャネル一致、一意制約、欠落・矛盾時は隔離。全断片揃った場合のみUTF-8復号し、正規形Base64とバイト数を検査。封筒jobとpayload.jobの照合。再送は同一ジョブ、変更案の再計算は別job（同じfeedback UUID）。ACKタグは受信対象外。
## 3. 学習ルール分岐
- Parse JSONでfeedback_schema.jsonのキー・型を検査。version=1。kind W/R/Bの場合 scope=[1,0]又は[2/3,正整数]。baseは非負整数、basis/mode=1/2、ops=1..100。kind T/Dは候補専用形式（scope=[1,0]のみ）。投稿者/チャネル/原資料の利用許可、Target台帳と照合。実際の証拠をFeedbackSourcesに結び付ける。未確認なら審査キューに送る。原資料を特定できない場合は候補登録も保留できる。
- 受付時にFeedbackApplyの同一feedback+kind+scopeが既にCommittedか確認し、再適用しない。同一案件の別コメントなら別feedback UUID。再送のみ同じjob。競合を再計算する場合は旧jobが終結済み・未確定であることを検査。同一識別子の内容が矛盾する場合は隔離。
- 自動確定条件：W、basis=1、mode=1、AutoEnabled及び信頼済み発信者・sourceの独立確認、ADD/UPDATEのみ、new priority=2/3、UPDATEは分類・優先度・状態不変（旧state=1）、旧値・rev一致。かつ、機密除去・不明点・矛盾なしの正規学習手順を運用上担保した経路であること。PAは意味上の矛盾や法令適合を自動証明できない。AutoEnabledを有効化してもこの条件を満たさない場合は確認待ち。明示した指摘が何でも自動確定するわけではない。
- R/B、推定、T/D、廃止、高優先度、分類変更、矛盾候補はFeedbackReviewへ（審査理由・候補差分・版・認可記録）。承認済みでも基礎規則・機密・事実・法令・安全・権限を上書きしない。審査後は元の承認済み差分とbaseを再取得し、古ければ再提案。
- T/Dは既存用語・設計項目CSVへの抽象化提案。管理者が用語の同音異義・条件、設計マスターの全件重複/分類を審査し、既存管理手順（flow_steps.md C）でCSV改訂。新規設計項目は既存master_id/master_no維持、新ID採番、mr移行・待機ジョブ処理。既存x候補と同一なら統合。候補ACKは更新確定ではない。用語/設計マスターの書き方・列順は維持。
## 4. CSV仮適用（クラウド標準アクション向け）
単一ファイル単一writer。学習CSVにはメタデータ別ファイル不要：base=max(rev)、high=max(id)、初期0。削除はstate=2の墓標なのでrev/highは後退しない。全完了まで書込みしない。Pythonスクリプトは参照検証用。
1. RuleTargetsのFileIdentifierから取得。UTF-8、LF、ヘッダー、終端LFを確認（CRやBOM・Excel編集で変わった場合は隔離）。行分割は LFのみ。初期の各行が正規化済みであることを受入時に検査、サービス接続以外は書込不可。行の先頭は必ず未引用id,rev,category。先頭3列だけsplit(',',)で検査可能。**全CSVをカンマsplitして列配列にしない。** 行に埋込改行禁止。
2. 各opは固定配列 [1,id,new,reason], [2,id,old,new,reason], [3,id,old,reason]。行は9列（id/rev/category/condition/rule/before_example/after_example/priority/state）。整数列は0,1,2,7,8、文字列列3..6。condition/rule非空、文字列最大2000、改行/制御文字・表計算式開始文字を禁止。カテゴリ範囲W1..4/R1..3/B1..3、priority1..3、state1/2。個別の事実/簡略例は例示のみ。id>0、rev>0。
3. 行文字列の正規化：文字列列は concat('"',replace(項目,'"','""'),'"')。整数列はstring()の10進表記。固定9列をconcatでカンマ連結（末尾LFなし）。行の取り出しは旧行の完全正規化文字列と比較（id prefixは startsWith(line,concat(string(id),','))）。ID/列数/旧値タイプチェック、同一ID複数op禁止。新規ID>処理開始時のhigh、new_row.rev=base+1、new state=1。UPDATEでは旧行のstate=1、旧値と新値が同じなら無処理ではなく拒否。DELETEは旧行を維持しrev=base+1、state=2に変更するのみ。退役行の再利用禁止。
4. 既存行ID並び/重複、base=max(rev)、送信base一致を確認。行配列を処理し、変更行の置換/廃止・追加を行い、ID昇順にする（ADDは昇順、既存より大）。仮データの全行を検査し、exact duplicate規則/矛盾候補があればコミット禁止。全行の安全な解析・意味上の審査が必要な場合は自動処理せず管理者に回す。新規テキストを生のCSV列とみなさず上記で再エスケープ。単純な union() を行作成に使わない。
5. header + LF + join(行配列,LF) + LF（空の場合 header+LF）で新CSVを生成する。UTF-8テキストとして保存する。schemaの規則と reference script の結果を比較。利用テナントで検証が完了しなければ受信・審査キューまでに限る。
## 5. 反映とACK
既存ワーカーのPending/Preparing/Committedの仕組みを流用。学習/物件で無関係なrevを混同しない。原差分、匿名化された修正理由、旧値、新値、認可/審査、旧base、新rev、予定ファイル内容をPendingに保存。承認後に再読取しbase/ファイルIDを比較。書き込みは同一ファイルIDへの更新。結果を再読取しバイト一致確認、ログ、FeedbackApply、Jobsを確定。Preparing復旧は旧/予定状態の一致を判定し、未知状態は隔離。一つのワーカー以外の書込禁止。ACK例 {"tag":"MYAI_FB_ACK","job":"UUID","kind":"W","scope":[1,0],"rev":1,"status":"Committed"}。ReviewQueued/Conflict/Rejectedを区別。次回Copilot実行では固定リンクから最新版を読み、適用中規則のみ使用する。実績を確認できなければ未確定と報告する。

## 6. テナント受入条件
明示的低リスクWの自動反映、他カテゴリの審査、認可されない送信者、原証拠なし、他案件scope、重複feedback、旧base、旧値誤り、衝突ID、同じルール、CSV引用符・カンマ・日本語、欠落・順番・再送、廃止、固定リンク最新版、クライアント機密、既存MYAI2の動作を確認。試験前はAutoEnabled=false。
