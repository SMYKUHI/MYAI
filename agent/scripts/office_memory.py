"""MYAI office snapshot codec and local transaction preparation (no network).
Excel is a carrier for exact logical JSON/CSV records. Upload and authoritative
version resolution must be performed through an authorized host capability."""
import argparse,csv,hashlib,json,re,sys,uuid
from pathlib import Path
from project_memory import require,loads,integer,pos,validate as project_validate,apply_delta as project_apply,S as PS
import feedback_memory as fb
import task_memory as tq
import drawing_memory as dr

ROOT=Path(__file__).resolve().parents[2]
SCHEMA=ROOT/'schema/office_schema.json'
if not SCHEMA.exists(): ROOT=Path(__file__).resolve().parents[1];SCHEMA=ROOT/'resources/office_schema.json'
OS=loads(SCHEMA.read_text(encoding='utf-8'))
HEADER=OS['columns']; MAX=OS['chunk_max_codepoints']
TABLES=set(PS['tables'])
MASTER_NAMES=('design_issue_master','architecture_abbreviations','decision_factor_master','master_relations','master_revision','codes')
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(meta,recs):return hashlib.sha256(canon({'meta':{k:v for k,v in meta.items() if k!='hash'},'records':recs}).encode()).hexdigest()
def valid_scope(kind,sc):
    return type(sc) is list and len(sc)==2 and all(integer(i) for i in sc) and (
        sc==[1,0] if kind in ('MASTERS','REGISTRY') else sc[0]==3 and pos(sc[1]) if kind in ('PROJECT','DRAWINGS') else sc[0]==4 and pos(sc[1]) if kind=='TASKS' else sc==[1,0] or sc[0] in (2,3) and pos(sc[1]))
def validate_master_records(data):
    require(type(data) is dict and set(data)==set(MASTER_NAMES),'master tables')
    for k,rows in data.items():
        require(type(rows) is list and rows and all(type(r) is list and len(r)==len(rows[0]) and all(type(x) is str for x in r) for r in rows),'CSV table:'+k)
        require(len(rows[0])==len(set(rows[0])),'duplicate header')
    ext,revision=master_external(data)
    return ext,revision
def master_external(data):
    ext={}
    for k,name,idcol,keycol in [('MASTER','design_issue_master','master_no','master_id'),('FACTOR','decision_factor_master','factor_no','factor_id')]:
        head,*rows=data[name];idx=head.index(idcol);key=head.index(keycol)
        require(all(re.fullmatch(r'[1-9][0-9]*',r[idx]) and pos(int(r[idx])) and r[key] for r in rows),name+' invalid IDs')
        ids=[int(r[idx]) for r in rows]; keys=[r[key] for r in rows]
        require(len(ids)==len(set(ids)) and len(keys)==len(set(keys)),name+' duplicates')
        ext[k]=set(ids)
    head,*rows=data['master_revision'];require(len(rows)==1,'master revision row')
    row=dict(zip(head,rows[0]));require(row['master_revision'] and int(row['master_count'])==len(ext['MASTER']) and int(row['factor_count'])==len(ext['FACTOR']),'master revision counts')
    return ext,row['master_revision']
def make(kind,scope,rev,data,*,parent='',base=-1,job=None,delta=None):
    require(kind in OS['kinds'] and valid_scope(kind,scope) and integer(rev),'snapshot identity')
    meta={'format':3,'kind':kind,'scope':scope,'rev':rev,'base':base,'parent':parent,'job':job or str(uuid.uuid4())}
    records=[['D',0,delta]]
    if kind=='PROJECT':
        require(data['p']==scope[1] and data['rev']==rev,'project identity')
        records.append(['P',0,{k:v for k,v in data.items() if k!='t'}])
        records.extend(['t/'+t,r[0],r] for t,rows in data['t'].items() for r in rows)
    elif kind=='DRAWINGS':
        dr.validate(data);require(data['p']==scope[1] and data['rev']==rev,'drawing ledger identity')
        records.append(['G',0,{k:v for k,v in data.items() if k!='t'}])
        records.extend(['g/'+t,r[0],r] for t,rows in data['t'].items() for r in rows)
    elif kind=='TASKS':
        tq.validate(data);require(data['owner']==scope[1] and data['rev']==rev,'task queue identity')
        records.append(['Q',0,{k:v for k,v in data.items() if k!='tasks'}])
        records.extend(['T',r[0],r] for r in data['tasks'])
    elif kind in ('W','R','B'):
        fb.validate(data,kind);require(fb.head(data)==rev,'rule revision')
        records.extend(['R',r[0],r] for r in data)
    else:
        if kind=='MASTERS':validate_master_records(data)
        else:require(set(data)=={'project_master'},'registry table')
        for table,rows in data.items():records.extend(['m/'+table,i,r] for i,r in enumerate(rows))
    records.sort(key=lambda r:(r[0],r[1]))
    meta['hash']=digest(meta,records)
    return {'meta':meta,'records':records}
def decode(s):
    require(type(s) is dict and set(s)=={'meta','records'},'snapshot object')
    meta=s['meta']; recs=s['records']
    require(type(meta) is dict and set(meta)==set(OS['meta_fields']) and meta['format']==3 and meta['kind'] in OS['kinds'] and integer(meta['rev']) and valid_scope(meta['kind'],meta['scope']) and fb.uid(meta['job']),'metadata')
    require(type(meta['base']) is int and ((meta['base']==-1 and meta['parent']=='') or (meta['base']>=0 and meta['rev']==meta['base']+1 and re.fullmatch(r'[0-9a-f]{64}',meta['parent']))),'lineage')
    require(type(recs) is list and all(type(r) is list and len(r)==3 and type(r[0]) is str and integer(r[1]) for r in recs),'record shape')
    keys=[(r[0],r[1]) for r in recs];require(keys==sorted(set(keys)),'duplicate/unsorted record')
    require(meta['hash']==digest(meta,recs),'digest mismatch')
    require(('D',0) in keys,'missing delta');d=next(r[2] for r in recs if r[:2]==['D',0])
    require((meta['base']==-1)==(d is None),'missing or unexpected delta')
    k=meta['kind'];p=None;tables={};rr=[]
    if k=='PROJECT':
        p=next((r[2] for r in recs if r[:2]==['P',0]),None);require(type(p) is dict and 't' not in p,'project root')
        data={**p,'t':{t:[] for t in PS['tables']}}
        for sec,id,row in recs:
            if sec=='D' or sec=='P':require(id==0,'header ID');continue
            require(sec.startswith('t/') and sec[2:] in TABLES and type(row) is list and row[0]==id,'project record key')
            data['t'][sec[2:]].append(row)
        require(data['p']==meta['scope'][1] and data['rev']==meta['rev'],'project mismatch')
    elif k=='DRAWINGS':
        root=next((r[2] for r in recs if r[:2]==['G',0]),None)
        require(type(root) is dict and 't' not in root,'drawing root')
        data={**root,'t':{t:[] for t in dr.TABLES}}
        for sec,id,row in recs:
            if sec in ('D','G'):require(id==0,'root ID');continue
            require(sec.startswith('g/') and sec[2:] in dr.TABLES and type(row) is list and row[0]==id,'drawing row key')
            data['t'][sec[2:]].append(row)
        dr.validate(data);require(data['p']==meta['scope'][1] and data['rev']==meta['rev'],'drawing ledger mismatch')
    elif k=='TASKS':
        root=next((r[2] for r in recs if r[:2]==['Q',0]),None)
        require(type(root) is dict and 'tasks' not in root,'task root')
        require(all(r[:2] in (['D',0],['Q',0]) or r[0]=='T' and type(r[2]) is list and r[1]==r[2][0] for r in recs),'task record key')
        data={**root,'tasks':[r[2] for r in recs if r[0]=='T']}
        tq.validate(data);require(data['owner']==meta['scope'][1] and data['rev']==meta['rev'],'task identity')
    elif k in ('W','R','B'):
        require(all(r[0]=='R' and type(r[2]) is list and r[1]==r[2][0] or r[:2]==['D',0] for r in recs),'rule record key')
        data=[r[2] for r in recs if r[0]=='R'];fb.validate(data,k);require(fb.head(data)==meta['rev'],'rules rev')
    else:
        data={}
        for sec,id,r in recs:
            if sec=='D':require(id==0,'delta ID');continue
            require(sec.startswith('m/') and type(r) is list and all(type(x) is str for x in r),'master record')
            rows=data.setdefault(sec[2:],[]);require(id==len(rows),'missing master row');rows.append(r)
        if k=='MASTERS':validate_master_records(data)
        else:require(set(data)=={'project_master'} and data['project_master'] and all(len(r)==len(data['project_master'][0]) for r in data['project_master']),'registry')
    if d is not None:
        require(type(d) is dict and d.get('job')==meta['job'] and d.get('base')==meta['base'],'delta lineage')
        if k=='PROJECT':require(d.get('p')==meta['scope'][1] and d.get('version')==2,'project delta')
        elif k=='DRAWINGS':dr.check_delta(d);require(d['p']==meta['scope'][1],'drawing delta project')
        elif k=='TASKS':tq.check_delta(d);require(d['owner']==meta['scope'][1],'task delta owner')
        elif k in ('W','R','B'):fb.check_delta(d);require(d['kind']==k and d['scope']==meta['scope'],'rule delta')
    return meta,data,d
def rows(s):
    decode(s)
    result=[HEADER]
    for sec,id,x in [['H',0,s['meta']],*s['records']]:
        raw=canon(x);chunks=[raw[i:i+MAX] for i in range(0,len(raw),MAX)]
        require(id<=999999999999999,'Excel ID precision')
        result.extend([sec,id,i+1,len(chunks),'J:'+c] for i,c in enumerate(chunks))
    require(len(result)<=1048576,'Excel row capacity')
    return result
def from_rows(matrix):
    require(matrix and list(matrix[0])==HEADER,'worksheet columns')
    parts={};counts={}
    for r in matrix[1:]:
        require(len(r)==5,'column count');sec,id,part,total,val=r
        require(type(sec) is str and integer(id) and pos(part) and pos(total) and part<=total and type(val) is str and val.startswith('J:') and 0<len(val[2:])<=MAX,'record chunk')
        key=(sec,id);require(key not in counts or counts[key]==total,'chunk count mismatch');counts[key]=total
        g=parts.setdefault(key,{})
        require(part not in g,'duplicate chunk');g[part]=val[2:]
    records=[];meta=None
    for (sec,id),g in parts.items():
        require(len(g)==counts[(sec,id)],'incomplete chunks')
        x=loads(''.join(g[i] for i in range(1,counts[(sec,id)]+1)))
        if sec=='H':
            require(id==0 and meta is None,'duplicate metadata');meta=x
        else:records.append([sec,id,x])
    records.sort(key=lambda r:(r[0],r[1]));s={'meta':meta,'records':records};decode(s);return s
def read_xlsx(path):
    from openpyxl import load_workbook
    w=load_workbook(path,read_only=True,data_only=False)
    try:
        require(w.sheetnames==['DATA'],'one DATA sheet required')
        matrix=[]
        for cells in w['DATA'].iter_rows():
            require(all(c.data_type!='f' for c in cells),'formula cell forbidden')
            vals=[c.value for c in cells]
            if all(v is None for v in vals):continue
            require(len(vals)>=5 and all(x is None for x in vals[5:]),'extra data columns')
            matrix.append(vals[:5])
        return from_rows(matrix)
    finally:w.close()
def write_xlsx(s,path):
    # Runtime agent code uses the available sandbox Excel writer; no host/cloud access.
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    w=Workbook();ws=w.active;ws.title='DATA';ws.freeze_panes='A2';ws.sheet_view.showGridLines=False
    for r in rows(s):ws.append(r)
    for c in ws[1]:c.font=Font(bold=True,color='FFFFFF',name='Arial',size=10);c.fill=PatternFill('solid',fgColor='233B50')
    for col,width in zip('ABCDE',[20,15,10,10,100]):ws.column_dimensions[col].width=width
    require(not Path(path).exists(),'output exists');w.save(path)
    require(read_xlsx(path)==s,'XLSX round trip mismatch')
def latest(snapshots,kind,scope):
    # Only valid with a complete authoritative inventory supplied by the caller.
    require(snapshots,'no snapshots');by_rev={}
    for s in snapshots:
        m,_,_=decode(s);require(m['kind']==kind and m['scope']==scope,'scope mismatch')
        require(m['rev'] not in by_rev or by_rev[m['rev']]['meta']['hash']==m['hash'],'fork/same revision conflict')
        by_rev[m['rev']]=s
    ordered=[by_rev[i] for i in sorted(by_rev)]
    jobs=set();feedback=set()
    for snap in ordered:
        m,_,d=decode(snap);require(m['job'] not in jobs,'repeated job');jobs.add(m['job'])
        if kind in ('W','R','B') and d is not None:
            require(d['feedback'] not in feedback,'duplicate feedback in history');feedback.add(d['feedback'])
    require(ordered[0]['meta']['base']==-1,'missing baseline')
    for a,b in zip(ordered,ordered[1:]):
        ma,mb=a['meta'],b['meta'];require(mb['base']==ma['rev'] and mb['parent']==ma['hash'],'missing or divergent parent')
        if kind=='DRAWINGS':
            _,prior,_=decode(a);_,after,d=decode(b)
            require(dr.apply(prior,d,authorized=True,reviewed=True)==after,'drawing delta does not reproduce snapshot')
        if kind=='TASKS':
            _,prior,_=decode(a);_,after,d=decode(b)
            require(tq.apply(prior,d,authorized=True)==after,'task delta does not reproduce snapshot')
    return ordered[-1]
def prepare_drawings(base,delta,project,masters,authorized=False,reviewed=False,history=()):
    m,data,_=decode(base);mp,p,_=decode(project);mm,md,_=decode(masters)
    require(m['kind']=='DRAWINGS' and mp['kind']=='PROJECT' and mm['kind']=='MASTERS' and data['p']==p['p'],'same project/masters required')
    ext,mr=master_external(md);project_validate(p,ext,mr)
    versions=[*history,base];require(latest(versions,'DRAWINGS',m['scope'])['meta']['hash']==m['hash'],'not latest drawing ledger')
    require(all(s['meta']['job']!=delta['job'] for s in versions),'duplicate job')
    result=dr.apply(data,delta,authorized,reviewed,{r[0] for r in p['t']['i']},ext['MASTER'])
    return make('DRAWINGS',m['scope'],result['rev'],result,parent=m['hash'],base=m['rev'],job=delta['job'],delta=delta)
def prepare_tasks(base,delta,authorized=False,history=()):
    m,data,_=decode(base);require(m['kind']=='TASKS','task kind')
    versions=[*history,base];require(latest(versions,'TASKS',m['scope'])['meta']['hash']==m['hash'],'not latest task queue')
    require(all(s['meta']['job']!=delta['job'] for s in versions),'duplicate job')
    result=tq.apply(data,delta,authorized)
    return make('TASKS',m['scope'],result['rev'],result,parent=m['hash'],base=m['rev'],job=delta['job'],delta=delta)
def prepare_project(base,delta,masters,approved=False):
    m,p,_=decode(base);mm,md,_=decode(masters);require(m['kind']=='PROJECT' and mm['kind']=='MASTERS','kind')
    ext,mr=master_external(md);project_validate(p,ext,mr)
    result=project_apply(p,delta,approved=approved,ext=ext,master_revision=mr)
    return make('PROJECT',m['scope'],result['rev'],result,parent=m['hash'],base=m['rev'],job=delta['job'],delta=delta)
def prepare_rule(base,delta,authorized=False,auto_authorized=False,approved=False,history=()):
    m,r,_=decode(base);kind=m['kind'];require(kind in ('W','R','B'),'rule kind')
    all_versions=[*history,base];require(latest(all_versions,kind,m['scope'])['meta']['hash']==m['hash'],'not latest rule')
    for h in all_versions:
        _,_,d=decode(h)
        require(d is None or d.get('feedback')!=delta['feedback'],'feedback already reflected')
    result=fb.apply(r,delta,expected_kind=kind,expected_scope=m['scope'],authorized=authorized,auto_authorized=auto_authorized,approved=approved)
    return make(kind,m['scope'],m['rev']+1,result,parent=m['hash'],base=m['rev'],job=delta['job'],delta=delta)
def prepare_admin(base,data,approved=False):
    require(approved,'administrator confirmation required')
    m,old,_=decode(base);k=m['kind'];require(k in ('MASTERS','REGISTRY'),'admin kind')
    require(set(data)==set(old) and data!=old,'admin table set/no change')
    for name,rows in old.items():
        require(data[name] and data[name][0]==rows[0],'CSV header changed')
    if k=='MASTERS':
        oldext,oldmr=validate_master_records(old);newext,newmr=validate_master_records(data)
        for name,keycol,numcol in [('design_issue_master','master_id','master_no'),('decision_factor_master','factor_id','factor_no')]:
            head,*prior=old[name];ki=head.index(keycol);ni=head.index(numcol)
            before={r[ki]:r[ni] for r in prior};after={r[ki]:r[ni] for r in data[name][1:]}
            require(all(after.get(key)==num for key,num in before.items()),'master ID removed/renumbered')
            require(all(int(num)>max((int(x) for x in before.values()),default=0) for key,num in after.items() if key not in before),'new master number must be monotonic')
        changed_design=any(old[n]!=data[n] for n in ('design_issue_master','decision_factor_master','master_relations'))
        require(not changed_design or newmr!=oldmr,'design master change requires new mr')
        terms=data['architecture_abbreviations'][1:];require(all(r[0] and r[1] for r in terms) and len({r[0] for r in terms})==len(terms),'term duplicates/blank')
    else:
        prior=old['project_master'];new=data['project_master'];require(all(len(r)==len(new[0]) for r in new),'registry rows')
        ids=[r[0] for r in new[1:]]
        require(all(re.fullmatch(r'[1-9][0-9]*',i) for i in ids) and len(ids)==len(set(ids)) and set(r[0] for r in prior[1:])<=set(ids),'project ID invalid or removed')
    changes=[]
    for name in sorted(old):
        # Preserve row positions, including order and duplicate rows, in the delta.
        prior,new=old[name],data[name]
        if prior!=new:
            from difflib import SequenceMatcher
            matcher=SequenceMatcher(a=list(map(tuple,prior)),b=list(map(tuple,new)),autojunk=False)
            for op,i,j,a,b in matcher.get_opcodes():
                if op!='equal':changes.append([name,i,j,a,b,prior[i:j],new[a:b]])
    job=str(uuid.uuid4());delta={'job':job,'base':m['rev'],'changes':changes}
    return make(k,m['scope'],m['rev']+1,data,parent=m['hash'],base=m['rev'],job=job,delta=delta)
def migrate_master(base,oldmasters,newmasters,approved=False):
    require(approved,'administrator confirmation required')
    m,p,_=decode(base);om,od,_=decode(oldmasters);nm,nd,_=decode(newmasters)
    require(m['kind']=='PROJECT' and om['kind']==nm['kind']=='MASTERS','migration types')
    oe,oldmr=master_external(od);ne,newmr=master_external(nd)
    project_validate(p,oe,oldmr);require(oldmr!=newmr and all(oe[x]<=ne[x] for x in oe),'no mr change or removed IDs')
    result={**p,'mr':newmr,'rev':p['rev']+1};project_validate(result,ne,newmr)
    job=str(uuid.uuid4());delta={'version':2,'p':p['p'],'base':p['rev'],'mr':oldmr,'new_mr':newmr,'job':job,'ops':[]}
    return make('PROJECT',m['scope'],result['rev'],result,parent=m['hash'],base=m['rev'],job=job,delta=delta)
def filename(s):
    m,_,_=decode(s);k=m['kind'];scope=m['scope']; return f"{k}_S{scope[0]}_{scope[1]}_r{m['rev']:06d}_{m['hash'][:12]}.xlsx"
def csv_tables(directory,names):
    result={}
    for n in names:
        with (Path(directory)/(n+'.csv')).open(encoding='utf-8-sig',newline='') as f:result[n]=list(csv.reader(f))
    return result
def restore(s,masters,meeting,revision,client=False):
    m,p,_=decode(s);mm,md,_=decode(masters);require(m['kind']=='PROJECT' and mm['kind']=='MASTERS','kind')
    ext,mr=master_external(md);project_validate(p,ext,mr)
    rec=next((r for r in p['t']['v'] if r[1:3]==[meeting,revision]),None);require(rec is not None,'minutes not found')
    require(not client or rec[5]==1 and rec[3] in (2,3),'not client eligible issued')
    by={r[0]:r for r in p['t']['r']};return ''.join(by[i][6] for i in rec[6])
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('init-drawings');a.add_argument('p',type=int);a.add_argument('output_dir')
    a=sub.add_parser('drawings');a.add_argument('base');a.add_argument('delta');a.add_argument('project');a.add_argument('masters');a.add_argument('output_dir');a.add_argument('--authorized',action='store_true');a.add_argument('--reviewed',action='store_true');a.add_argument('--history',nargs='*',default=[])
    a=sub.add_parser('drawing-report');a.add_argument('file');a.add_argument('batch',type=int);a.add_argument('--reviewed-only',action='store_true')
    a=sub.add_parser('init-tasks');a.add_argument('owner',type=int);a.add_argument('output_dir')
    a=sub.add_parser('tasks');a.add_argument('base');a.add_argument('delta');a.add_argument('output_dir');a.add_argument('--authorized',action='store_true');a.add_argument('--history',nargs='*',default=[])
    a=sub.add_parser('due-tasks');a.add_argument('file');a.add_argument('now',type=int)
    a=sub.add_parser('inspect');a.add_argument('file')
    a=sub.add_parser('project');a.add_argument('base');a.add_argument('delta');a.add_argument('masters');a.add_argument('output_dir');a.add_argument('--approved',action='store_true')
    a=sub.add_parser('rule');a.add_argument('base');a.add_argument('delta');a.add_argument('output_dir');a.add_argument('--authorized',action='store_true');a.add_argument('--history',nargs='*',default=[]);g=a.add_mutually_exclusive_group(required=True);g.add_argument('--auto-authorized',action='store_true');g.add_argument('--approved',action='store_true')
    a=sub.add_parser('restore');a.add_argument('file');a.add_argument('masters');a.add_argument('meeting',type=int);a.add_argument('revision',type=int);a.add_argument('output');a.add_argument('--client',action='store_true')
    a=sub.add_parser('admin');a.add_argument('base');a.add_argument('csv_dir');a.add_argument('output_dir');a.add_argument('--approved',action='store_true')
    a=sub.add_parser('migrate-master');a.add_argument('base');a.add_argument('oldmasters');a.add_argument('newmasters');a.add_argument('output_dir');a.add_argument('--approved',action='store_true')
    a=sub.add_parser('init-project');a.add_argument('json');a.add_argument('masters');a.add_argument('p',type=int);a.add_argument('output_dir')
    a=sub.add_parser('latest');a.add_argument('kind',choices=OS['kinds']);a.add_argument('scope',nargs=2,type=int);a.add_argument('files',nargs='+')
    a=p.parse_args()
    if a.cmd=='drawing-report':
        m,data,_=decode(read_xlsx(a.file));require(m['kind']=='DRAWINGS','drawing kind');print(canon(dr.report(data,a.batch,a.reviewed_only)));return
    if a.cmd=='due-tasks':
        m,data,_=decode(read_xlsx(a.file));require(m['kind']=='TASKS','task kind');print(canon(tq.due_tasks(data,a.now)));return
    if a.cmd=='inspect':
        s=read_xlsx(a.file);print(canon(s['meta']));return
    if a.cmd=='latest':
        s=latest([read_xlsx(f) for f in a.files],a.kind,a.scope);print(canon(s['meta']));return
    if a.cmd=='restore':
        text=restore(read_xlsx(a.file),read_xlsx(a.masters),a.meeting,a.revision,a.client);Path(a.output).write_bytes(text.encode());return
    if a.cmd=='init-drawings':s=make('DRAWINGS',[3,a.p],0,dr.init(a.p))
    elif a.cmd=='init-tasks':s=make('TASKS',[4,a.owner],0,tq.init(a.owner))
    elif a.cmd=='init-project':
        data=loads(Path(a.json).read_text(encoding='utf-8-sig'));mm,md,_=decode(read_xlsx(a.masters));require(mm['kind']=='MASTERS','master kind');ext,mr=master_external(md)
        require(data['p']==a.p or data['rev']==0 and not any(data['t'].values()),'project reassignment forbidden')
        data['p']=a.p
        if data['rev']==0 and not any(data['t'].values()):data['mr']=mr
        project_validate(data,ext,mr);s=make('PROJECT',[3,a.p],data['rev'],data)
    elif a.cmd=='admin':
        base=read_xlsx(a.base);kind=base['meta']['kind'];s=prepare_admin(base,csv_tables(a.csv_dir,MASTER_NAMES if kind=='MASTERS' else ['project_master']),a.approved)
    elif a.cmd=='migrate-master':
        s=migrate_master(read_xlsx(a.base),read_xlsx(a.oldmasters),read_xlsx(a.newmasters),a.approved)
    else:
        base=read_xlsx(a.base);d=loads(Path(a.delta).read_text(encoding='utf-8-sig'))
        if a.cmd=='drawings':s=prepare_drawings(base,d,read_xlsx(a.project),read_xlsx(a.masters),a.authorized,a.reviewed,[read_xlsx(f) for f in a.history])
        elif a.cmd=='tasks':s=prepare_tasks(base,d,a.authorized,[read_xlsx(f) for f in a.history])
        elif a.cmd=='project':s=prepare_project(base,d,read_xlsx(a.masters),a.approved)
        else:s=prepare_rule(base,d,a.authorized,a.auto_authorized,a.approved,history=[read_xlsx(f) for f in a.history])
    target=Path(a.output_dir)/filename(s);write_xlsx(s,target);print(target)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,TypeError,IndexError) as e:sys.exit('REJECT: '+str(e))
