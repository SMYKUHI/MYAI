# 初期Excelの配置
operation/direct_save.mdに従い、許可された会社管理のフォルダへ初期Excelを配置する。実案件データは含まない。既存正本がある場合は初期ファイルで置き換えず移行する。
| ファイルの先頭 | 配置先（MYAI配下） |
|---|---|
| MASTERS_ | Masters/Versions |
| REGISTRY_ | Registry/Versions |
| PROJECT_ | Projects/P1/Versions（空の初期例） |
| W_ | Rules/W/Versions |
| R_ | Rules/R/Versions |
| B_ | Rules/B/Versions |
| TASKS_ | Personal/U1/Tasks/Versions（空の個人キュー、実際の所有者に合わせ初期化） |
DATAシートは機械読取用。Excel画面で直接編集せず、論理JSON/CSVをスクリプトで読み書きし検証する。
