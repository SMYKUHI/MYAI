"""MYAI v2 reference validator/transaction/Teams transport. Standard library only."""
import argparse, base64, copy, csv, json, re, sys, uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
SCHEMA_PATH=ROOT/'schema/data_schema.json'
if not SCHEMA_PATH.exists():
    ROOT=Path(__file__).resolve().parents[1]
    SCHEMA_PATH=ROOT/'resources/data_schema.json'
S=json.loads(SCHEMA_PATH.read_text(encoding='utf-8'))
T=S['tables']
def require(ok,msg):
    if not ok: raise ValueError(msg)
def pairs(items):
    d={}
    for k,v in items:
        require(k not in d,'duplicate JSON key: '+k)
        d[k]=v
    return d
def loads(s):
    return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
def read(p): return loads(Path(p).read_text(encoding='utf-8-sig'))
def dump(d): return json.dumps(d,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def integer(i): return type(i) is int and 0<=i<=9007199254740991
def pos(i): return integer(i) and i>0
def external():
    out={}
    for k,spec in S['master_files'].items():
        p=ROOT/spec['path']
        if not p.exists(): p=ROOT/'resources'/p.name
        with p.open(encoding='utf-8-sig',newline='') as f:
            rows=list(csv.DictReader(f))
        ids=[int(r[spec['key']]) for r in rows]
        require(all(pos(i) for i in ids) and len(ids)==len(set(ids)),k+' duplicate or invalid IDs')
        require(len({r[spec['stable_key']] for r in rows})==len(rows),k+' duplicate stable keys')
        out[k]=set(ids)
    return out
def maps(p): return {t:{r[0]:r for r in rows} for t,rows in p['t'].items()}
def validate(p,ext=None,master_revision=None):
    if ext is None: ext=external()
    if master_revision is None: master_revision=S['master_revision']
    require(type(p) is dict and set(p)==set(S['root']),'root keys')
    require(p['version']==2 and pos(p['p']) and integer(p['rev']) and p['mr']==master_revision,'version/project/revision/master')
    require(type(p['t']) is dict and set(p['t'])==set(T),'tables')
    require(type(p['high']) is dict and set(p['high'])==set(T),'high')
    refs=dict(ext)
    for t,spec in T.items():
        require(type(p['t'][t]) is list and integer(p['high'][t]),t+' invalid table/high')
        ids=set()
        for r in p['t'][t]:
            require(type(r) is list and len(r)==len(spec['columns']) and pos(r[0]),t+' row shape/id')
            require(r[0] not in ids and r[0]<=p['high'][t],t+' duplicate/high id')
            ids.add(r[0])
        refs[t]=ids
    for t,spec in T.items():
        for r in p['t'][t]:
            for x,col in zip(r,spec['columns']):
                label=f'{t}/{r[0]}/{col["name"]}'
                typ=col['type']
                require((typ=='int' and integer(x)) or (typ=='str' and type(x) is str) or (typ=='ids' and type(x) is list and all(pos(i) for i in x) and len(x)==len(set(x))),label+' type')
                if col.get('positive'): require(pos(x),label+' positive')
                if col.get('nonempty'): require(bool(x) if t=='r' and col['name']=='text' else bool(x.strip()),label+' blank')
                if 'enum' in col: require(str(x) in S['codes'][col['enum']],label+' enum')
                if 'ref' in col:
                    values=x if typ=='ids' else [x]
                    require(all(y in refs[col['ref']] or (y==0 and col.get('optional')) for y in values),label+' missing reference')
    a=maps(p)
    owners={}
    for m in a['m'].values():
        for rid in m[8]:
            require(rid not in owners,'record belongs to multiple meetings')
            owners[rid]=m[0]
    for b in a['b'].values():
        visited={b[0]}; parent=b[1]
        while parent:
            require(parent not in visited,'scope cycle')
            visited.add(parent); parent=a['b'][parent][1]
    for r in a['r'].values():
        require(r[2] in (0,25) or r[4]!=0,'factual record requires source')
        require(r[2]!=25 or r[5]==2,'AI suggestion must be internal')
    def linked(i,rid):
        return a['r'][rid][1]==i or any(l[1:]==[rid,i] for l in a['l'].values())
    for i in a['i'].values():
        for index,(state,rid) in enumerate(zip(i[3:7],i[8:12])):
            require(not state or rid,'issue state lacks evidence')
            require(not rid or linked(i[0],rid),'issue evidence belongs to different issue')
            require(not rid or a['r'][rid][2]!=25 or (state==0 or index==0 and state==2), 'AI suggestion cannot determine factual state')
        require(not i[12] or linked(i[0],i[12]),'value record issue')
    revisions={}
    for v in a['v'].values():
        require(bool(v[6]),'empty minutes revision')
        require(all(owners.get(r)==v[1] for r in v[6]),'minutes record not in meeting')
        require(v[5]!=1 or all(a['r'][r][5]==1 for r in v[6]),'internal record in client minutes')
        revisions.setdefault(v[1],[]).append(v[2])
    for seq in revisions.values(): require(sorted(seq)==list(range(1,len(seq)+1)),'meeting revision sequence')
    for r in a['a'].values():
        require(linked(r[1],r[6]) and linked(r[1],r[7]),'action evidence issue')
        require(not r[4] or bool(r[3]),'due date required')
    for t in ('q','o'):
        for r in a[t].values(): require(linked(r[1],r[3 if t=='q' else 2]) and linked(r[1],r[4]),t+' evidence issue')
    for d in a['d'].values():
        require(all(not rid or linked(d[1],rid) for rid in (d[3],d[6],d[7],d[9])),'decision evidence issue')
        require(all(a['o'][oid][1]==d[1] for oid in ([d[4]] if d[4] else [])+d[5]),'decision option issue')
        require(d[4] not in d[5],'chosen also rejected')
    for k in a['k'].values(): require(a['r'][k[3]][5]==2,'knowledge candidate internal')
    for x in a['x'].values():
        require(a['r'][x[7]][5]==2,'master candidate internal')
        require((x[8]==2)==bool(x[9]),'master candidate registration review')
    for n in a['n'].values(): require(a['r'][n[5]][5]==2,'suggestion internal')
    for w in a['w'].values(): require(not set(w[3])&set(w[4]),'review checked/unchecked overlap')
    for c in a['c'].values(): require(c[2] in a['w'][c[1]][3],'coverage not checked')
    for cr in a['cr'].values(): require(cr[1]!=cr[2],'self correction')
    return p
def delta_shape(d):
    require(type(d) is dict and set(d)==set(S['delta']['keys']), 'delta keys')
    require(d['version']==2 and pos(d['p']) and integer(d['base']) and type(d['mr']) is str,'delta header')
    require(type(d['job']) is str and re.fullmatch(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',d['job']), 'job UUID')
    require(type(d['ops']) is list and d['ops'],'empty operations')
    for op in d['ops']:
        require(type(op) is list and len(op)>=3 and type(op[0]) is int and op[0] in (1,2,3) and type(op[1]) is str and op[1] in T and pos(op[2]),'op header')
        require(len(op)=={1:4,2:7,3:5}[op[0]],'op length')
    return d
def apply_delta(p,d,approved=False,ext=None,master_revision=None):
    validate(p,ext,master_revision);delta_shape(d)
    require((d['p'],d['base'],d['mr'])==(p['p'],p['rev'],p['mr']),'project/base/master conflict')
    out=copy.deepcopy(p); a=maps(out); original=maps(p); seen=set(); reasons=[]
    for op in d['ops']:
        code,t,id=op[:3]; spec=T[t]; existing=a[t].get(id)
        if code==1:
            row=op[3]
            require(existing is None and id>p['high'][t] and type(row) is list and len(row)==len(spec['columns']) and row[0]==id,'ADD id/shape')
            require((t,id) not in seen,'duplicate row operation')
            if t=='v': require(row[3]==1 or approved,'issued revision requires review')
            if t=='x': require(row[8]==1 and row[9]==0,'master candidate only')
            if t=='k': require(row[5]==1,'knowledge candidate only')
            a[t][id]=row; out['high'][t]=max(out['high'][t],id)
            seen.add((t,id))
        elif code==2:
            idx,before,after,rid=op[3:]
            require(approved,'UPDATE needs review')
            require(existing is not None and id in original[t] and not spec['immutable'] and pos(idx) and idx<len(spec['columns']),'UPDATE row/column')
            require(spec['columns'][idx]['name'] not in spec['admin_columns'],'admin column not writable by agent')
            require((t,id) not in seen and (t,id,idx) not in seen,'duplicate operation')
            require(dump(existing[idx])==dump(before) and dump(before)!=dump(after),'UPDATE old value mismatch/no change')
            if t=='m' and idx==8: require(type(after) is list and after[:len(before)]==before,'meeting records append only')
            require(pos(rid),'UPDATE reason')
            existing[idx]=after; reasons.append(rid); seen.add((t,id,idx))
        else:
            require(approved,'DELETE needs review')
            require(spec['deletable'] and existing is not None and dump(existing)==dump(op[3]),'DELETE forbidden/old value mismatch')
            require(not any(key[:2]==(t,id) for key in seen),'duplicate delete')
            require(pos(op[4]),'DELETE reason')
            del a[t][id]; reasons.append(op[4]); seen.add((t,id))
    require(all(rid in a['r'] for rid in reasons),'missing update/delete reason record')
    out['t']={t:[rows[i] for i in sorted(rows)] for t,rows in a.items()}
    out['rev']+=1
    return validate(out,ext,master_revision)
def restore(p,meeting,revision,client=False):
    validate(p); a=maps(p)
    v=next((v for v in a['v'].values() if v[1:3]==[meeting,revision]),None)
    require(v is not None,'revision not found')
    require(not client or v[5]==1 and v[3] in (2,3),'not issued client revision')
    return ''.join(a['r'][i][6] for i in v[6])
def pack(d,chunk=8000):
    delta_shape(d);require(pos(chunk) and chunk<=8000,'chunk size')
    raw=dump(d).encode('utf-8'); data=base64.b64encode(raw).decode('ascii')
    parts=[data[i:i+chunk] for i in range(0,len(data),chunk)]
    require(len(parts)<=1000,'too many parts')
    posts=[dump({'tag':'MYAI2','job':d['job'],'part':i+1,'total':len(parts),'bytes':len(raw),'data':part}) for i,part in enumerate(parts)]
    require(all(len(x.encode('ascii'))<=10000 for x in posts),'post too long')
    return posts
def unpack(posts):
    meta=None; parts={}
    for post in posts:
        compact=re.sub(r'\s+','',post)
        require(compact.isascii() and len(compact)<=10000,'envelope length/ASCII')
        e=loads(compact)
        require(type(e) is dict and set(e)=={'tag','job','part','total','bytes','data'} and e['tag']=='MYAI2','envelope')
        require(type(e['job']) is str and pos(e['part']) and pos(e['total']) and e['part']<=e['total']<=1000 and pos(e['bytes']),'envelope metadata')
        require(type(e['data']) is str and 0<len(e['data'])<=8000 and re.fullmatch(r'[A-Za-z0-9+/=]+',e['data']),'base64 alphabet')
        m=(e['job'],e['total'],e['bytes']); require(meta is None or meta==m,'conflicting metadata'); meta=m
        require(e['part'] not in parts or parts[e['part']]==e['data'],'conflicting duplicate part')
        parts[e['part']]=e['data']
    require(meta is not None and len(parts)==meta[1],'missing parts')
    encoded=''.join(parts[i] for i in range(1,meta[1]+1))
    raw=base64.b64decode(encoded,validate=True)
    require(base64.b64encode(raw).decode('ascii')==encoded and len(raw)==meta[2],'payload byte length or encoding')
    d=delta_shape(loads(raw.decode('utf-8')))
    require(d['job']==meta[0],'job mismatch')
    return d
def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='command',required=True)
    for cmd,args in [('validate',['project']),('apply',['project','delta','output']),('restore',['project','meeting','revision','output']),('pack',['delta','output']),('unpack',['posts','output'])]:
        sp=sub.add_parser(cmd)
        for arg in args: sp.add_argument(arg,type=int if arg in ('meeting','revision') else str)
        if cmd=='apply':sp.add_argument('--approved',action='store_true',help='local simulation only; not authentication')
        if cmd=='restore':sp.add_argument('--client',action='store_true')
    a=p.parse_args()
    if a.command=='validate':validate(read(a.project));print('OK');return
    if a.command=='apply': result=dump(apply_delta(read(a.project),read(a.delta),a.approved))+'\n'
    elif a.command=='restore':result=restore(read(a.project),a.meeting,a.revision,a.client)
    elif a.command=='pack':result='\n'.join(pack(read(a.delta)))+'\n'
    else:result=dump(unpack(Path(a.posts).read_text().splitlines()))+'\n'
    with Path(a.output).open('xb') as f:f.write(result.encode('utf-8'))
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,TypeError) as e:sys.exit('REJECT: '+str(e))
