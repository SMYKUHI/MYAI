"""MYAI feedback master validation, delta simulation and transport. No network.
The caller supplies independently verified authorization; this cannot authenticate
a Teams sender or prove that a generalized rule is semantically safe."""
import argparse,base64,csv,io,json,re,sys,unicodedata,copy
from pathlib import Path
from project_memory import require,loads,dump,integer,pos
ROOT=Path(__file__).resolve().parents[2]
SPEC_PATH=ROOT/'schema/feedback_schema.json'
if not SPEC_PATH.exists(): SPEC_PATH=Path(__file__).resolve().parents[1]/'resources/feedback_schema.json'
S=json.loads(SPEC_PATH.read_text(encoding='utf-8'))
HEADER=S['row']
TAG=S['transport_tag']
def uid(v):
    return type(v) is str and re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',v) is not None
def text(v,empty=False):
    # Single physical CSV line: numeric prefix and quoted text with escaped quotes.
    require(type(v) is str and (empty or bool(v.strip())) and len(v)<=2000 and not any(ord(c)<32 or c in '\x7f\u2028\u2029' for c in v),'invalid text')
    # Prevent spreadsheet formula paths on inspection; never treat text as expressions.
    require(not v.lstrip().startswith(('=','+','-','@')),'formula-like text')
    return v
def row(r,kind):
    require(type(r) is list and len(r)==9 and pos(r[0]) and pos(r[1]) and integer(r[2]) and str(r[2]) in S['masters'][kind]['categories'],'row id/rev/category')
    require(integer(r[7]) and r[7] in (1,2,3) and integer(r[8]) and r[8] in (1,2),'priority/state')
    for i in [3,4,5,6]:text(r[i],i in (5,6))
    return r
def norm(t):return re.sub(r'\s+','',unicodedata.normalize('NFKC',t)).casefold()
def validate(rows,kind):
    require(kind in S['masters'] and type(rows) is list,'master kind/rows')
    ids=set(); active=set(); last=0
    for r in rows:
        row(r,kind); require(r[0] not in ids and r[0]>last,'duplicate or unsorted ID')
        ids.add(r[0]);last=r[0]
        if r[8]==1:
            key=(r[2],norm(r[3]),norm(r[4]))
            require(key not in active,'duplicate active rule');active.add(key)
    return rows
def serialize(rows,kind):
    validate(rows,kind)
    def q(v):return '"'+v.replace('"','""')+'"'
    return ','.join(HEADER)+'\n'+''.join(','.join(str(v) if i in S['int_columns'] else q(v) for i,v in enumerate(r))+'\n' for r in rows)
def parse(raw,kind):
    # Canonical files are UTF-8, LF, no BOM, exact serialization.
    require(type(raw) is str and raw.endswith('\n') and '\r' not in raw and not raw.startswith('\ufeff'),'noncanonical CSV')
    f=csv.reader(io.StringIO(raw,newline=''),strict=True)
    require(next(f,None)==HEADER,'CSV header')
    rows=[]
    for r in f:
        require(len(r)==9,'CSV columns')
        for i in S['int_columns']:
            require(re.fullmatch(r'0|[1-9][0-9]*',r[i]) is not None,'CSV integer')
            r[i]=int(r[i])
        rows.append(r)
    require(serialize(rows,kind)==raw,'CSV noncanonical serialization')
    return rows
def head(rows):return max((r[1] for r in rows),default=0)
def check_delta(d):
    require(type(d) is dict and type(d.get('version')) is int and d['version']==1 and uid(d.get('job')) and uid(d.get('feedback')),'delta header')
    k=d.get('kind');require(k in S['masters'] or k in S['candidate_kinds'],'invalid kind')
    sc=d.get('scope');require(type(sc) is list and len(sc)==2 and integer(sc[0]) and sc[0] in (1,2,3) and integer(sc[1]) and (sc[1]==0 if sc[0]==1 else pos(sc[1])),'invalid scope')
    require(integer(d.get('basis')) and d['basis'] in (1,2),'basis')
    if k in S['candidate_kinds']:
        require(set(d)==set(S['candidate_keys']) and sc==[1,0],'candidate keys/scope')
        c=d['candidate'];require(type(c) is list and len(c)==4,'candidate shape')
        for i,v in enumerate(c):text(v,i==0)
        return d
    require(set(d)==set(S['delta_keys']) and integer(d['base']) and integer(d['mode']) and d['mode'] in (1,2),'delta keys/base/mode')
    require(type(d['ops']) is list and 0<len(d['ops'])<=100,'operations count')
    seen=set()
    for op in d['ops']:
        require(type(op) is list and len(op)>=2 and integer(op[0]) and op[0] in (1,2,3) and pos(op[1]),'op')
        code,id=op[:2];require(len(op)=={1:4,2:5,3:4}[code] and id not in seen,'op shape/duplicate')
        seen.add(id);text(op[-1])
        for r in op[2:-1]:row(r,k);require(r[0]==id,'op id mismatch')
        if code in (1,2):require(op[-2][1]==d['base']+1 and op[-2][8]==1,'new revision/state')
    return d
def auto_eligible(d):
    check_delta(d)
    return d['kind']=='W' and d['basis']==1 and d['mode']==1 and all(
        op[0] in (1,2) and op[-2][7] in (2,3) and
        (op[0]==1 or op[2][2]==op[3][2] and op[2][7]==op[3][7] and op[2][8]==1)
        for op in d['ops'])
def apply(rows,d,*,expected_kind,expected_scope,authorized=False,auto_authorized=False,approved=False):
    check_delta(d)
    require(authorized and d['kind']==expected_kind and d['scope']==expected_scope,'authorization/scope mismatch')
    require(expected_kind in S['masters'],'candidate cannot modify CSV')
    validate(rows,expected_kind)
    require(d['base']==head(rows),'stale revision')
    require(approved or auto_authorized and auto_eligible(d),'review required')
    out={r[0]:copy.deepcopy(r) for r in rows}; high=max(out,default=0)
    for op in d['ops']:
        code,id=op[:2]
        if code==1:
            require(id>high and id not in out,'reused ID')
            out[id]=copy.deepcopy(op[2])
        else:
            old=op[2];require(id in out and out[id]==old and old[8]==1,'old row mismatch or retired')
            if code==2:
                new=op[3];require(old[2:]!=new[2:],'no-op update')
                out[id]=copy.deepcopy(new)
            else:
                new=copy.deepcopy(old);new[1]=d['base']+1;new[8]=2;out[id]=new
    result=[out[i] for i in sorted(out)]
    return validate(result,expected_kind)
def pack(d,chunk=8000):
    check_delta(d);require(pos(chunk) and chunk<=8000,'chunk')
    raw=dump(d).encode('utf-8'); enc=base64.b64encode(raw).decode('ascii'); parts=[enc[i:i+chunk] for i in range(0,len(enc),chunk)]
    require(len(parts)<=1000,'part count')
    posts=[dump({'tag':TAG,'job':d['job'],'part':i+1,'total':len(parts),'bytes':len(raw),'data':s}) for i,s in enumerate(parts)]
    require(all(len(p.encode('ascii'))<=10000 for p in posts),'post length')
    return posts
def unpack(posts):
    meta=None;pieces={}
    for post in posts:
        clean=re.sub(r'\s+','',post);require(clean.isascii() and len(clean)<=10000,'post size')
        e=loads(clean)
        require(type(e) is dict and set(e)=={'tag','job','part','total','bytes','data'} and e['tag']==TAG and uid(e['job']),'envelope')
        require(pos(e['part']) and pos(e['total']) and e['part']<=e['total']<=1000 and pos(e['bytes']),'part metadata')
        data=e['data'];require(type(data) is str and 0<len(data)<=8000 and re.fullmatch(r'[A-Za-z0-9+/=]+',data),'fragment')
        m=(e['job'],e['total'],e['bytes']);require(meta is None or meta==m,'metadata conflict');meta=m
        require(e['part'] not in pieces or pieces[e['part']]==data,'conflicting fragment')
        pieces[e['part']]=data
    require(meta is not None and len(pieces)==meta[1],'missing fragments')
    enc=''.join(pieces[i] for i in range(1,meta[1]+1));raw=base64.b64decode(enc,validate=True)
    require(len(raw)==meta[2] and base64.b64encode(raw).decode('ascii')==enc,'encoding/byte length')
    d=check_delta(loads(raw.decode('utf-8')));require(d['job']==meta[0],'job mismatch')
    return d
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    for name,fields in [('pack',['delta','output']),('unpack',['posts','output']),('apply',['master','delta','output'])]:
        a=sub.add_parser(name)
        for f in fields:a.add_argument(f)
        if name=='apply':
            a.add_argument('--kind',choices=list(S['masters']),required=True);a.add_argument('--scope',type=int,nargs=2,required=True)
            g=a.add_mutually_exclusive_group(required=True);g.add_argument('--simulate-auto',action='store_true');g.add_argument('--simulate-approved',action='store_true')
    a=p.parse_args()
    if a.cmd=='pack':out='\n'.join(pack(loads(Path(a.delta).read_text(encoding='utf-8'))))+'\n'
    elif a.cmd=='unpack':out=dump(unpack(Path(a.posts).read_text(encoding='utf-8').splitlines()))+'\n'
    else:
        rows=parse(Path(a.master).read_bytes().decode('utf-8'),a.kind)
        d=loads(Path(a.delta).read_text(encoding='utf-8'))
        out=serialize(apply(rows,d,expected_kind=a.kind,expected_scope=a.scope,authorized=True,auto_authorized=a.simulate_auto,approved=a.simulate_approved),a.kind)
    with Path(a.output).open('xb') as f:f.write(out.encode('utf-8'))
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,TypeError) as e:sys.exit('REJECT: '+str(e))
