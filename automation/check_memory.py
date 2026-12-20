"""Offline smoke tests for complete snapshot and stale-base rejection; not a PA flow."""
from pathlib import Path
import json, copy
R=Path(__file__).resolve().parent
s=json.loads((R.parent/'schema/data_schema.json').read_text())
initial=json.loads((R/'examples/demo.initial.json').read_text())
next_=json.loads((R/'examples/demo.ready.json').read_text())
defs={k:v for k,v in s['tables'].items() if k!='PROJECTS'}
def rows_by_key(doc):
    assert doc['snapshot_mode']=='FULL'
    assert set(doc['tables'])==set(defs), 'missing/unknown table'
    result={}
    for n,t in defs.items():
        for row in doc['tables'][n]:
            assert set(row)==set(t['columns'])
            k=(n,*(row[c] for c in t['primary_key']))
            assert all(k) and k not in result, 'empty/duplicate key'
            assert row.get('project_id',doc['project_id'])==doc['project_id']
            result[k]=row
    return result
def check(old,new):
    assert new['project_id']==old['project_id']
    assert new['base_commit_id']==old['job_id'], 'stale base'
    assert new['job_id']!=old['job_id']
    previous, updated=rows_by_key(old),rows_by_key(new)
    assert previous.keys()<=updated.keys(), 'missing prior row'
    for k,row in previous.items():
        if k[0] in ('SOURCES','EVENTS','EVENT_SOURCES'):
            assert row==updated[k], 'history mutation'
    return len(updated)-len(previous)
assert check(initial,next_)>0
def new_from_current():
    v=copy.deepcopy(next_)
    v['base_commit_id']=next_['job_id']
    v['job_id']='aa000000-0000-4000-8000-000000000001'
    return v
def reject(candidate):
    try: check(next_,candidate)
    except AssertionError: return
    raise AssertionError('invalid result accepted')
reject(copy.deepcopy(next_))
v=new_from_current();v['tables'].pop('SOURCES');reject(v)
v=new_from_current();v['tables']['EVENTS'].pop();reject(v)
v=new_from_current();v['tables']['EVENTS'][0]['content']='rewritten';reject(v)
assert check(next_,new_from_current())==0
print('OK: full snapshot; stale base, missing table, missing row, and history mutation rejected.')
