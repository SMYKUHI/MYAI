# v3コンテナと論理スキーマ
office_schema.jsonに従うDATA単一シート。section,id,part,parts,value。J:接頭辞のJSON断片を連結・復号し、ハッシュで欠落検査。物件の論理JSONはdata_schema.json (v2) そのまま。学習ルールはfeedback_schema.json (v1) そのまま。CSVは不変の見出し順・行順をJSON配列へ移し、Excelの自動型変換を防ぐ。マスターのIDは従来通り、既存772件・706用語・20要因。改訂の親hash及びD（差分ログ）はExcel内に保持。詳細はoperation/direct_save.md。
