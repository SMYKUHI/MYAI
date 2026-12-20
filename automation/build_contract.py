"""Generate the PA input contract from the versioned canonical schema."""
from pathlib import Path
import json
R=Path(__file__).resolve().parent
s=json.loads((R.parent/'schema/data_schema.json').read_text())
def string(**kwargs): return {'type':'string', **kwargs}
uuid='^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
tables={}
for name,t in s['tables'].items():
    if name=='PROJECTS': continue
    props={}
    for c in t['columns']:
        p=string()
        if c in {*t['required'],*t['primary_key']}: p['minLength']=1
        if c in t['enums']: p['enum']=t['enums'][c]+([] if 'minLength' in p else [''])
        if name=='KNOWLEDGE' and c=='review_status': p['enum']=['CANDIDATE']
        if name=='KNOWLEDGE' and c=='verification_status': p['enum']=['UNVERIFIED','PARTIAL']
        if name=='MASTER_CHANGE_PROPOSALS' and c=='review_status': p['enum']=['CANDIDATE']
        props[c]=p
    tables[name]={'type':'array','items':{'type':'object','properties':props,'required':t['columns'],'additionalProperties':False}}
props={'schema_version':string(enum=[s['schema_version']]),'master_revision':string(enum=[s['master_revision']]),
       'job_id':string(pattern=uuid),'project_id':string(minLength=1),'task_type':string(enum=['MINUTES','REVIEW','KNOWLEDGE']),
       'base_commit_id':string(pattern='^$|'+uuid),'created_at':string(minLength=1),'summary':string(),
       'tables':{'type':'object','properties':tables,'additionalProperties':False}}
contract={'type':'object','properties':props,'required':list(props),'additionalProperties':False}
(R/'result.schema.json').write_text(json.dumps(contract,ensure_ascii=False,indent=2)+'\n')
