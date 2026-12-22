"""Local task queue validation and deterministic delta application. No network."""
import copy,datetime,json,re
from pathlib import Path
from project_memory import require,integer,pos
from feedback_memory import uid
ROOT=Path(__file__).resolve().parents[2]
SCHEMA=ROOT/'schema/task_schema.json'
if not SCHEMA.exists():SCHEMA=ROOT.parent/'resources/task_schema.json'
if not SCHEMA.exists():SCHEMA=Path(__file__).resolve().parents[1]/'resources/task_schema.json'
S=json.loads(SCHEMA.read_text(encoding='utf-8'))
C={name:i for i,name in enumerate(S['fields'])}
CLOSED={5,6}
TRANS={1:{1,2,3,4,6,7},2:{2,3,4,5,6,7},3:{1,3,4,5,6,7},4:{1,3,4,5,6,7},5:{5},6:{6},7:{1,2,3,4,6,7}}
def ts(value):
    if value==0 and type(value) is int:return True
    if not integer(value) or len(str(value))!=12:return False
    try:datetime.datetime.strptime(str(value),'%Y%m%d%H%M');return True
    except ValueError:return False
def text(s):return type(s) is str and bool(s.strip())
def validate_row(r):
    require(type(r) is list and len(r)==len(C),'task row width')
    id,k,p,i,a,pr,st,cr,due,dk,nxt,lc,lr,attempt,key,source,title,detail,ev,out=r
    require(pos(id) and type(k) is int and k in range(1,8) and (k<6 or p>0) and integer(p) and integer(i) and (p or not i),'task identity')
    require(type(a) is int and a in (0,1,2) and type(pr) is int and pr in range(1,5) and type(st) is int and st in range(1,8),'task codes')
    require(all(ts(x) for x in (cr,due,nxt,lc,lr)) and cr>0 and (not lc or lc>=cr) and (not lr or lc>=lr>=cr),'task time')
    require(type(dk) is int and dk in (0,1,2) and (due==0)==(dk==0),'deadline basis')
    require((nxt==0)==(st in CLOSED) and (not nxt or nxt>=cr),'next check')
    require(integer(attempt) and text(key) and text(source) and text(title) and type(detail) is str and type(out) is str,'task fields')
    require(type(ev) is list and all(text(x) for x in ev) and len(set(ev))==len(ev),'evidence refs')
    if st in CLOSED:require(bool(ev) and text(out),'closing proof missing')
    if st in (3,4,7):require(text(out),'waiting/review/retry reason missing')
    return r
def init(owner):
    require(pos(owner),'owner number');return {'version':1,'owner':owner,'rev':0,'high':0,'tasks':[]}
def validate(data):
    require(type(data) is dict and set(data)=={'version','owner','rev','high','tasks'} and type(data['version']) is int and data['version']==1 and pos(data['owner']) and integer(data['rev']) and integer(data['high']) and type(data['tasks']) is list,'task queue root')
    for r in data['tasks']:validate_row(r)
    ids=[r[0] for r in data['tasks']];keys=[r[C['key']] for r in data['tasks']]
    require(ids==sorted(set(ids)) and max(ids,default=0)==data['high'] and len(set(keys))==len(keys),'duplicate ID/key or bad high')
    return data
def check_delta(d):
    require(type(d) is dict and set(d)=={'version','owner','base','job','ops'} and type(d['version']) is int and d['version']==1 and pos(d['owner']) and integer(d['base']) and uid(d['job']) and type(d['ops']) is list and d['ops'],'task delta')
def apply(data,d,authorized=False):
    require(authorized,'host authorization required')
    validate(data);check_delta(d)
    require(d['owner']==data['owner'] and d['base']==data['rev'],'task owner/base mismatch')
    result=copy.deepcopy(data);by={r[0]:r for r in result['tasks']};seen=set()
    for op in d['ops']:
        require(type(op) is list and len(op) in (2,3) and type(op[0]) is int,'bad op')
        if op[0]==1:
            require(len(op)==2,'ADD shape');r=validate_row(op[1]);id=r[0]
            require(id>result['high'] and r[C['status']] in (1,4) and r[C['attempts']]==0 and r[C['last_reminder']]==0,'new task ID/state')
            require(r[C['key']] not in {x[C['key']] for x in by.values()},'duplicate task key')
            result['high']=id
        elif op[0]==2:
            require(len(op)==3,'UPDATE shape');old=validate_row(op[1]);r=validate_row(op[2]);id=old[0]
            require(id in by and by[id]==old and r!=old,'stale identical or missing row')
            require(all(r[C[x]]==old[C[x]] for x in ('id','kind','key','created','source')),'immutable identity')
            require(old[C['status']] not in CLOSED and r[C['status']] in TRANS[old[C['status']]],'invalid state transition')
            require(all(r[C[x]]>=old[C[x]] for x in ('last_check','last_reminder','attempts')) and r[C['attempts']]<=old[C['attempts']]+1,'nonmonotonic update')
            require(r[C['evidence']][:len(old[C['evidence']])]==old[C['evidence']],'evidence changed')
            if r[C['status']] in CLOSED:require(len(r[C['evidence']])>len(old[C['evidence']]),'new closing proof required')
        else:raise ValueError('only ADD/UPDATE; never delete')
        require(id not in seen,'multiple ops same ID');seen.add(id);by[id]=copy.deepcopy(r)
    result['tasks']=[by[i] for i in sorted(by)];result['rev']+=1;return validate(result)
def due_tasks(data,now):
    validate(data);require(ts(now) and now>0,'current time')
    ready=[r for r in data['tasks'] if r[C['status']] not in CLOSED and (r[C['status']]==2 or r[C['next']]<=now)]
    # An interrupted in-progress task is recovered; other rows obey next-check cooldown.
    return sorted(ready,key=lambda r:(r[C['status']]!=2,r[C['priority']],r[C['due']] or 999999999999,r[C['next']],r[0]))
