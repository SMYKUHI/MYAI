"""Task queue local smoke and rejection tests with no real user data."""
from pathlib import Path
import sys,uuid,copy,tempfile
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'agent/scripts'))
import office_memory as o,task_memory as t
def reject(fn):
    try:fn()
    except (ValueError,TypeError,IndexError,KeyError):return
    raise AssertionError('expected rejection')
base=o.read_xlsx(next((ROOT/'initial').glob('TASKS*.xlsx')))
assert o.decode(base)[1]==t.init(1)
now=202612220800
def row(i,k,actor=1):
    return [i,k,1,0,actor,3,1,now,202612241200,1,now,0,0,0,f'fictional-key-{i}',f'fictional-source-{i}',f'架空タスク{i}','架空依頼',[],'']
def delta(b,ops,owner=1):
    return {'version':1,'owner':owner,'base':b['meta']['rev'],'job':str(uuid.uuid4()),'ops':ops}
def update(b,id,**kw):
    old=next(r for r in o.decode(b)[1]['tasks'] if r[0]==id);new=copy.deepcopy(old)
    for k,v in kw.items():new[t.C[k]]=v
    return [2,old,new]
def prepare(b,d,h=()):return o.prepare_tasks(b,d,True,h)
d=delta(base,[[1,row(i,i,2 if i==3 else 1)] for i in range(1,6)])
r1=prepare(base,d);assert len(t.due_tasks(o.decode(r1)[1],now))==5
reject(lambda:o.prepare_tasks(base,d,False))
reject(lambda:prepare(r1,d,[base]))
reject(lambda:prepare(base,delta(base,[[1,row(1,1)]],owner=2)))
bad=row(6,3);bad[t.C['key']]=row(3,3)[t.C['key']]
reject(lambda:prepare(r1,delta(r1,[[1,bad]]),[base]))
bad=row(6,4);bad[t.C['due']]=202613401200
reject(lambda:prepare(r1,delta(r1,[[1,bad]]),[base]))
d2=delta(r1,[update(r1,1,status=2,last_check=now,attempts=1,next=202612230800),update(r1,3,status=3,last_check=now,last_reminder=now,next=202612230800,result='回答待ち'),update(r1,4,status=4,last_check=now,next=202612230800,result='回答状況不明')])
r2=prepare(r1,d2,[base])
assert [r[0] for r in t.due_tasks(o.decode(r2)[1],now)]==[1,2,5] # recover 1; waiting and review cooldown
assert [r[0] for r in t.due_tasks(o.decode(r2)[1],202612230800)]==[1,2,5,3,4]
reject(lambda:prepare(r2,delta(r2,[update(r2,1,status=5,next=0,result='作成しただけ')]),[base,r1]))
r3=prepare(r2,delta(r2,[update(r2,1,status=5,next=0,result='WordとPROJECT保存確認',evidence=['fictional://word','fictional://project']),update(r2,3,status=5,next=0,result='回答確認',evidence=['fictional://reply'])]),[base,r1])
assert o.latest([r3,r2,r1,base],'TASKS',[4,1])==r3
assert 1 not in [r[0] for r in t.due_tasks(o.decode(r3)[1],202612250800)]
reject(lambda:prepare(r3,delta(r3,[update(r3,1,status=1,next=202612250800)]),[base,r1,r2]))
reject(lambda:prepare(r3,delta(r3,[[3,row(5,5)]]),[base,r1,r2]))
fork=prepare(base,delta(base,[[1,row(1,2)]]))
reject(lambda:o.latest([base,r1,fork],'TASKS',[4,1]))
reject(lambda:prepare(r2,delta(r2,[update(r2,2,status=2,attempts=1)]),[base]))# missing r1
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/o.filename(r3);o.write_xlsx(r3,f);assert o.read_xlsx(f)==r3
print('OK: 5 task kinds; authorization, duplicates, dates, cooldown, interrupted work, evidence closure, retention, fork and XLSX round trip')
