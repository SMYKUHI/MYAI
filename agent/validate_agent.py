"""Offline package and deterministic integration smoke tests."""
from pathlib import Path
from zipfile import ZipFile
import copy, hashlib, json, subprocess, sys, tempfile
A=Path(__file__).resolve().parent
R=A.parent
manifest=json.loads((A/'package_manifest.json').read_text())
assert len((A/'instructions.md').read_text())<=8000
assert len(manifest['skills'])==5
for s in manifest['skills']:
    z=A/s['zip']
    assert hashlib.sha256(z.read_bytes()).hexdigest()==s['sha256']
    with ZipFile(z) as f:
        text=f.read('SKILL.md').decode('utf-8')
        assert text.startswith('---\nname: '+s['name']+'\ndescription: ')
        assert len(text)<20000 and len(text)==s['instruction_characters']
        assert text==(A/'skills'/s['name']/'SKILL.md').read_text()
        assert f.testzip() is None
sys.path.insert(0,str(A/'scripts'))
from merge_snapshot import context, merge, Invalid, read_json
schema,ext=context()
example=R/'automation/examples'
old=read_json(example/'demo.initial.json')
demo=read_json(example/'demo.ready.json')
change={k:demo[k] for k in ['project_id','base_commit_id','task_type','summary','tables']}
new=merge(old,change,schema,ext)
assert new['tables']==demo['tables'] and new['base_commit_id']==old['job_id']
assert merge(new,{**change,'base_commit_id':new['job_id'],'tables':{}},schema,ext) is None
def rejects(o,c):
    try:merge(o,c,schema,ext)
    except Invalid:return
    raise AssertionError('expected rejection')
rejects(new,change)
bad=copy.deepcopy(change);bad['tables']['ISSUES'][0]['scope_id']='missing';rejects(old,bad)
bad=copy.deepcopy(change);bad['tables']['SOURCES'][0]['project_id']='OTHER';rejects(old,bad)
bad=copy.deepcopy(change);bad['tables']['KNOWLEDGE'][0]['review_status']='APPROVED';rejects(old,bad)
bad=copy.deepcopy(new);bad['tables'].pop('SOURCES');rejects(bad,{**change,'base_commit_id':new['job_id']})
bad=copy.deepcopy(change);bad['base_commit_id']=new['job_id'];bad['tables']={'EVENTS':[copy.deepcopy(new['tables']['EVENTS'][0])]};bad['tables']['EVENTS'][0]['content']='overwritten';rejects(new,bad)
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    with ZipFile(A/'dist/myai-memory-dispatch.zip') as f:f.extractall(d)
    c=d/'changes.json';c.write_text(json.dumps(change,ensure_ascii=False))
    r=subprocess.run([sys.executable,str(d/'scripts/merge_snapshot.py'),str(example/'demo.initial.json'),str(c),'--out-dir',str(d/'out')],capture_output=True,text=True,check=True)
    files=list((d/'out').glob('MYAI_*.ready.json'))
    assert len(files)==1 and read_json(files[0])['tables']==demo['tables']
print('OK: 5 Agent Builder ZIPs; full snapshot, no-change, stale-base, FK, scope, knowledge approval, missing table, history overwrite, extracted ZIP script.')
