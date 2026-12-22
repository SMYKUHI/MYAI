"""Build uploadable Agent Builder skill ZIPs from canonical repository texts."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import hashlib, json, re

A=Path(__file__).resolve().parent
ROOT=A.parent
schema='schema/data_schema.json'
office_schema='schema/office_schema.json'
masters=['masters/design_issue_master.csv','masters/architecture_abbreviations.csv','masters/decision_factor_master.csv','masters/master_relations.csv','masters/master_revision.csv','masters/codes.csv']
feedback_schema='schema/feedback_schema.json'
task_schema='schema/task_schema.json'
drawing_schema='schema/drawing_schema.json'
feedback_masters=['masters/writing_rule_master.csv','masters/review_rule_master.csv','masters/behavior_rule_master.csv']
feedback=[feedback_schema,office_schema,*feedback_masters]
SPECS=[
 ('myai-source-intake','案件識別、メール・チャット・議事録・トランスクリプト・図面等の情報収集、前回以降の変更、定期点検。','agent/source_intake_skill.md',[schema,*feedback],False),
 ('myai-meeting-minutes','建築設計・工事・設備・行政協議の客先提出用議事録。行政文書風の常体、文末、敬語、合意・承認・根拠の整理。','skills/meeting_minutes_skill.md',[schema,*masters,*feedback],False),
 ('myai-design-review','建築設計項目の全件照合、設計条件、進捗、重要な未確認項目、次回打合せ議題、矛盾・残対応・潜在論点の抽出。','skills/design_review_skill.md',[schema,*masters,*feedback],False),
 ('myai-knowledge-management','案件横断で採用・不採用理由や意思決定要因、検証結果、反例を整理し設計知識候補を蓄積、再利用する。','skills/knowledge_management_skill.md',[schema,*masters,*feedback],False),
 ('myai-memory-dispatch','最新Excelの版確認、差分検証、次版生成、指定フォルダ直接保存。','agent/memory_dispatch_skill.md',[schema,*masters,*feedback],True),
 ('myai-feedback-learning','チェックバックから修正意図を理解、汎用化し既存ルールと照合、次版Excel直接保存、次回適用。','skills/feedback_learning_skill.md',[schema,*masters,*feedback],True),
 ('myai-task-management','タスクの発見、登録、重複判定、議事録・次回レジメ作成、返信・アンケート・雑務の追跡、図面変更履歴・増減表作成、再確認と保存。','skills/task_management_skill.md',[schema,*feedback,task_schema],True),
 ('myai-drawing-change','図面改訂、変更履歴、数量・金額増減、論点・比較基準の照合、変更台帳の保存と成果物作成。','skills/drawing_change_skill.md',[schema,*masters,*feedback,task_schema,drawing_schema],True),
]
def info(path):
    zi=ZipInfo(path,date_time=(2026,12,22,0,0,0))
    zi.compress_type=ZIP_DEFLATED
    zi.external_attr=0o100644<<16
    return zi

def main():
    (A/'dist').mkdir(exist_ok=True)
    assert len(SPECS)<=8
    instructions=(A/'instructions.md').read_text()
    assert 0<len(instructions)<=8000
    metadata=[]
    for name,desc,source,resources,script in SPECS:
        assert re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',name) and len(name)<=64
        header='---\nname: '+name+'\ndescription: '+json.dumps(desc,ensure_ascii=False)+'\n---\n\n'
        # Keep authoritative existing skill text, avoiding two independently edited versions.
        wrapper='このスキルの資料は resources/ に同梱する。スキーマは正本、同梱マスターは初期・改訂確認用の静的参照コピー。学習用CSVはクラウドの最新版を参照し、同梱コピーを更新元としない。版・認可が不明なら更新を止める。実案件のCurrentや履歴を同梱しない。MYAI更新は記憶更新スキルへ引き継ぎ、差分から次版Excelを生成し指定フォルダへ直接保存する。\n\n'
        body=header+wrapper+(ROOT/source).read_text(encoding='utf-8')
        assert len(body)<20000,(name,len(body))
        assert len(body.encode('utf-16-le'))//2<20000 # conservative UI counting
        source_dir=A/'skills'/name
        source_dir.mkdir(parents=True,exist_ok=True)
        (source_dir/'SKILL.md').write_text(body,encoding='utf-8')
        file_map={'SKILL.md':body.encode('utf-8')}
        for rel in resources:
            file_map['resources/'+Path(rel).name]=(ROOT/rel).read_bytes()
        if script:
            file_map['resources/task_schema.json']=(ROOT/task_schema).read_bytes()
            file_map['resources/drawing_schema.json']=(ROOT/drawing_schema).read_bytes()
            file_map['scripts/drawing_memory.py']=(A/'scripts/drawing_memory.py').read_bytes()
            file_map['scripts/task_memory.py']=(A/'scripts/task_memory.py').read_bytes()
            file_map['scripts/project_memory.py']=(A/'scripts/project_memory.py').read_bytes()
            file_map['scripts/feedback_memory.py']=(A/'scripts/feedback_memory.py').read_bytes()
            file_map['scripts/office_memory.py']=(A/'scripts/office_memory.py').read_bytes()
        zip_path=A/'dist'/(name+'.zip')
        with ZipFile(zip_path,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
            for file,data in sorted(file_map.items()):
                z.writestr(info(file),data,compresslevel=9)
        with ZipFile(zip_path) as z:
            assert z.testzip() is None
            assert 'SKILL.md' in z.namelist() and z.read('SKILL.md')==body.encode()
            assert len(z.namelist())<=350 and all(len(Path(n).parts)<=3 for n in z.namelist())
            assert all(z.getinfo(n).file_size<=25*1024*1024 for n in z.namelist())
        size=zip_path.stat().st_size
        assert size<=50*1024*1024
        metadata.append({'name':name,'canonical_source':source,'description':desc,'instruction_characters':len(body),'zip':'dist/'+zip_path.name,'zip_bytes':size,'sha256':hashlib.sha256(zip_path.read_bytes()).hexdigest(),'files':sorted(file_map)})
    assert sum(len(m['files']) for m in metadata)<=350
    manifest={'version':'3.2.0','agent_instruction_characters':len(instructions),'master_revision':json.loads((ROOT/schema).read_text())['master_revision'],'skills':metadata}
    (A/'package_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print('Agent:',len(instructions),'characters; skills:',len(metadata))
    for m in metadata: print(m['name'],m['instruction_characters'],'chars,',m['zip_bytes'],'bytes')
if __name__=='__main__':main()
