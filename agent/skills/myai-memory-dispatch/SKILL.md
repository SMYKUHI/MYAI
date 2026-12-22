---
name: myai-memory-dispatch
description: "最新Excelの版確認、差分検証、次版生成、指定フォルダ直接保存。"
---

このスキルの資料は resources/ に同梱する。スキーマは正本、同梱マスターは初期・改訂確認用の静的参照コピー。学習用CSVはクラウドの最新版を参照し、同梱コピーを更新元としない。版・認可が不明なら更新を止める。実案件のCurrentや履歴を同梱しない。MYAI更新は記憶更新スキルへ引き継ぎ、差分から次版Excelを生成し指定フォルダへ直接保存する。

# 記憶更新・Excel直接保存
## 正本と参照
schema/office_schema.jsonのDATA単一シートに格納した論理JSON/CSVを正本とする。物件のスキーマはdata_schema.json（version=2）、学習のスキーマはfeedback_schema.json（version=1）を維持。各物件・各ルール種別・適用範囲の専用フォルダに、初版と全受理版を保存。古い版を削除・上書きしない。保存先・対象・アクセス権は案件台帳とユーザーの認可から確定。
全ファイル一覧と実体を取得できる場合、scripts/office_memory.pyのlatestでkind/scope、rev、base、parent、hash、改訂連鎖を検査。重複同一hashは同一版、異なるhash同一rev、親が欠落、分岐又は別案件は停止。検索結果だけを完全な一覧とみなさない。最新版のファイルがコード実行環境に渡せないときは明示的選択・添付を依頼し、完全性不明なら更新しない。
## 差分と生成
1. 論理JSONの最新p/rev/mr/high/tを確認して、既存の内容との差分だけ計算。ADD=1、UPDATE=2、DELETE=3。従来の差分契約を維持。変更/廃止の旧値・新値・根拠を検査。文章r、議事録版v、決定記録d等は不変。訂正は新r、cr、新v。削除は許可表のみ。案件の事実判断・発行版は人の確認を要する。
2. 学習差分も同様にfeedback_schema.json（scope/最新base/feedback/job/ops）を使用。過去版のDを照合して同一feedback UUID・対象へ再反映しない。現行ルールはstate=1。低リスクの明示規則のみ権限者の指示・認可が確認できれば自動反映。曖昧な内容は候補保存・確認待ち。
3. scripts/office_memory.py のproject/ruleコマンドは読み取った最新版・マスター・差分をローカルで仮適用し、新版Excelを生成。既存の全データを保持し、改訂連鎖、ハッシュ、今回差分Dを格納。出力名はkind/scope/改訂番号/hash。XLSXを再読取してhash、行数、原文、対象、一意性、参照整合を検査。スクリプトはネットワーク接続不可。コード実行やデータ取得不能時は生成・更新済と称さない。
4. 指定フォルダへの実ファイル保存はユーザーが利用可能なCopilotのOfficeファイル保存機能を使う。生成・ダウンロードリンクだけではアップロード済ではない。操作直前にフォルダ最新rev/hashを再確認し、単独更新・新規ファイル名・正しいACLで保存。保存後、クラウド上の当該ファイルを再取得してhash照合。未確認なら未確定、同じファイルの再送は同一hash、別版を作る前に保存済みか確認。上書き・同一revの分岐・新規保存時の実体改変を禁止。保存機能がない場合はユーザーがアップロード。次回は最新版を取得してから使用。
5. Teams投稿・Power Automate・監視フローを使わない。Wordは客先議事録出力、PowerPointは説明資料出力に限定し、内部正本はExcelのみ。内部Excelの客先共有禁止。旧版の復元は最新PROJECT内のv/rを解析し、順番に原文を連結する。

個人TASKSも同様の版管理。schema/task_schema.jsonとtask-managementスキルを使用し、office_memory.pyのtasksで全履歴・差分・所有者番号・認可を検査。個人専用フォルダにのみ保存する。

DRAWINGSはdrawing_schema.jsonの別正本。drawingsコマンドで同案件PROJECTとMASTERS、全履歴、差分、認可を検査して次版を保存。図面比較/数量計算はmyai-drawing-changeへ。
