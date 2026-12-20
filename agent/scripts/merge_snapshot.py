"""Merge candidate rows into the exact current snapshot. Local-only, no network.
Usage: python merge_snapshot.py CURRENT.json CHANGES.json --out-dir OUTPUT
CHANGES is never a flow trigger: use name changes.json outside monitored folder.
Only this script's full, validated output receives MYAI_*.ready.json.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse, base64, csv, json, uuid, re, sys

RES = Path(__file__).resolve().parents[1] / 'resources'
REPO = Path(__file__).resolve().parents[2]
SCHEMA = 'data_schema.json'
MAX_BYTES = 5 * 1024 * 1024
UUID = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')
HISTORY = {'SOURCES','EVENTS','EVENT_SOURCES','DECISIONS','DECISION_OPTION_RESULTS','DECISION_FACTORS','REVIEW_RUNS','COVERAGE'}
TASKS = {'MINUTES','REVIEW','KNOWLEDGE'}
ENVELOPE = {'snapshot_mode','schema_version','master_revision','job_id','project_id','task_type','base_commit_id','created_at','summary','tables'}

class Invalid(ValueError):
    pass

def ensure(test, msg):
    if not test:
        raise Invalid(msg)

def read_json(path):
    def unique(pairs):
        out={}
        for k,v in pairs:
            ensure(k not in out,'duplicate JSON member: '+k)
            out[k]=v
        return out
    return json.loads(Path(path).read_text(encoding='utf-8-sig'),object_pairs_hook=unique)

def resource(name, repo_path):
    p=RES/name
    return p if p.is_file() else REPO/repo_path

def context():
    schema=read_json(resource(SCHEMA,'schema/data_schema.json'))
    ext={}
    for name,definition in schema['external_tables'].items():
        file=resource(Path(definition['file']).name,definition['file'])
        with file.open(encoding='utf-8-sig',newline='') as f:
            ext[name]=list(csv.DictReader(f))
    return schema,ext

def key(row, cols): return tuple(row[c] for c in cols)

def primary(n, row, t):
    k=key(row,t['primary_key'])
    ensure(all(isinstance(v,str) and v for v in k),n+': blank primary key')
    encoded=base64.b64encode(json.dumps([n,*k],ensure_ascii=False,separators=(',',':')).encode()).decode()
    ensure(len(encoded)<=255,n+': RecordKey over 255')
    return k

def validate_rows(n, rows, spec, project):
    ensure(isinstance(rows,list),n+': not array')
    result={}
    for r in rows:
        ensure(isinstance(r,dict) and set(r)==set(spec['columns']),n+': incorrect columns')
        ensure(all(isinstance(x,str) for x in r.values()),n+': values must be strings')
        ensure(all(r[c].strip() for c in spec['required']),n+': required blank')
        for c,v in spec['enums'].items(): ensure(r[c]=='' or r[c] in v,n+': bad enum '+c)
        ensure(r.get('project_id',project)==project,n+': project mismatch')
        k=primary(n,r,spec)
        ensure(k not in result,n+': duplicate key')
        result[k]=dict(r)
    return result

def validate_full(doc,schema,ext):
    ensure(isinstance(doc,dict) and set(doc)==ENVELOPE,'invalid snapshot envelope')
    ensure(doc['snapshot_mode']=='FULL','snapshot not FULL')
    ensure(doc['schema_version']==schema['schema_version'] and doc['master_revision']==schema['master_revision'],'schema/master revision mismatch')
    ensure(all(isinstance(doc[k],str) for k in ENVELOPE-{'tables'}),'invalid envelope types')
    ensure(UUID.fullmatch(doc['job_id']) is not None,'invalid job id')
    ensure(not doc['base_commit_id'] or UUID.fullmatch(doc['base_commit_id']) is not None,'invalid base id')
    ensure(doc['project_id'].strip() and doc['task_type'] in TASKS and doc['created_at'],'invalid metadata')
    defs={n:t for n,t in schema['tables'].items() if n!='PROJECTS'}
    ensure(isinstance(doc['tables'],dict) and set(doc['tables'])==set(defs),'all 22 tables are required')
    project=doc['project_id']
    index={n:validate_rows(n,doc['tables'][n],spec,project) for n,spec in defs.items()}
    data={**ext,**doc['tables'],'PROJECTS':[{'project_id':project}]}
    ref_cache={}
    for n,spec in defs.items():
        for fk in spec['foreign_keys']:
            target=(fk['table'],tuple(fk['target_columns']))
            if target not in ref_cache:
                ref_cache[target]={key(r,target[1]) for r in data[target[0]]}
            for row in index[n].values():
                k=key(row,fk['columns'])
                if fk['nullable'] and not k[-1]: continue
                ensure(all(k) and k in ref_cache[target],n+': broken foreign key '+fk['table'])
    # One project item per master/scope; primary-link and evidence consistency.
    items=list(index['PROJECT_ITEMS'].values())
    ensure(len({(x['master_id'],x['scope_id']) for x in items})==len(items),'duplicate item master/scope')
    pri={}
    for link in index['ISSUE_ITEM_LINKS'].values():
        if link['relation_type']=='PRIMARY': pri.setdefault(link['issue_id'],[]).append(link['item_id'])
    for issue in index['ISSUES'].values():
        ensure(pri.get(issue['issue_id'],[])==([issue['primary_item_id']] if issue['primary_item_id'] else []),'primary link mismatch')
    for row in items:
        for st,vals,e in [('applicability',{'APPLICABLE','NOT_APPLICABLE'},'applicability_event_id'),('decision_state',{'DECIDED','CONDITIONAL','PROVISIONAL'},'decision_event_id'),('approval_state',{'APPROVED','REJECTED','CONDITIONAL','NOT_REQUIRED'},'approval_event_id'),('verification_state',{'VERIFIED','FAILED','NOT_REQUIRED'},'verification_event_id')]:
            ensure(row[st] not in vals or row[e],'status without evidence: '+st)
    for run in index['REVIEW_RUNS'].values():
        covered={r['master_id'] for r in index['COVERAGE'].values() if r['review_id']==run['review_id']}
        ensure(run['master_count']==str(len(ext['MASTER'])) and run['reviewed_master_count']==str(len(covered)),'review count mismatch')
    return index

def merge(old,change,schema,ext):
    prev=validate_full(old,schema,ext)
    ensure(isinstance(change,dict) and set(change)=={'project_id','base_commit_id','task_type','summary','tables'},'invalid change envelope')
    ensure(change['project_id']==old['project_id'] and change['base_commit_id']==old['job_id'],'stale base or project mismatch')
    ensure(change['task_type'] in TASKS and isinstance(change['summary'],str),'invalid change metadata')
    defs={n:t for n,t in schema['tables'].items() if n!='PROJECTS'}
    ensure(isinstance(change['tables'],dict) and set(change['tables'])<=set(defs),'unknown change table')
    next_rows={n:dict(rows) for n,rows in prev.items()}
    changed=0
    for n,rows in change['tables'].items():
        updates=validate_rows(n,rows,defs[n],old['project_id'])
        for k,r in updates.items():
            before=prev[n].get(k)
            if before==r: continue
            ensure(before is None or n not in HISTORY,n+': historical row cannot be overwritten')
            if n=='KNOWLEDGE':
                ensure(before is None or before['review_status']=='CANDIDATE','approved/retired knowledge cannot be altered')
                ensure(r['review_status']=='CANDIDATE' and r['verification_status'] in {'UNVERIFIED','PARTIAL'},'knowledge must be candidate')
                ensure(r['knowledge_id'].startswith(old['project_id']+'-'),'knowledge id not namespaced')
            if n=='MASTER_CHANGE_PROPOSALS':
                ensure(before is None or before['review_status']=='CANDIDATE','reviewed master proposal cannot be altered')
                ensure(r['review_status']=='CANDIDATE' and r['change_id'].startswith(old['project_id']+'-'),'master proposal must be candidate and namespaced')
            next_rows[n][k]=r
            changed+=1
    if not changed: return None
    new={**old,'job_id':str(uuid.uuid4()),'base_commit_id':old['job_id'],'task_type':change['task_type'],'summary':change['summary'],'created_at':datetime.now(timezone.utc).isoformat(),'tables':{n:list(v.values()) for n,v in next_rows.items()}}
    result=validate_full(new,schema,ext)
    for n,rows in prev.items():
        ensure(set(rows)<=set(result[n]),n+': old row lost')
    # Every new knowledge candidate must have evidence in this project.
    evidence={r['knowledge_id'] for r in next_rows['KNOWLEDGE_EVIDENCE'].values()}
    for k,r in result['KNOWLEDGE'].items():
        if k not in prev['KNOWLEDGE']:
            ensure(r['knowledge_id'] in evidence,'new knowledge without evidence')
    return new

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('current',type=Path); p.add_argument('changes',type=Path)
    p.add_argument('--out-dir',type=Path,required=True)
    a=p.parse_args()
    try:
        schema,ext=context()
        new=merge(read_json(a.current),read_json(a.changes),schema,ext)
        if new is None:
            print('NO_CHANGE: no update file created');return 0
        payload=(json.dumps(new,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
        ensure(len(payload)<=MAX_BYTES,'snapshot too large; stop and report')
        a.out_dir.mkdir(parents=True,exist_ok=True)
        target=a.out_dir/f'MYAI_{new["job_id"]}.ready.json'
        with target.open('xb') as f: f.write(payload)
        print('GENERATED_LOCAL:',target.name,'base:',new['base_commit_id'])
        return 0
    except (Invalid,KeyError,ValueError,TypeError,OSError) as e:
        print('INVALID: '+str(e),file=sys.stderr);return 2

if __name__=='__main__': sys.exit(main())
