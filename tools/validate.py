"""Validate common masters, template headers and example rows (stdlib only)."""
from pathlib import Path
import csv
import json

root = Path(__file__).resolve().parents[1]
schema = json.loads((root / 'schema/data_schema.json').read_text(encoding='utf-8'))
defs = schema['tables']

def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        result = list(reader)
        assert all(None not in r and None not in r.values() for r in result), path
        return reader.fieldnames, result

def key(row, columns):
    return tuple(row.get(c, '') for c in columns)

def indexed(rows, columns, name):
    keys = [key(r, columns) for r in rows]
    assert all(all(k) for k in keys), (name, 'empty primary key')
    assert len(keys) == len(set(keys)), (name, 'duplicate primary key')
    return set(keys)

external = {n:read_csv(root / t['file'])[1] for n,t in schema['external_tables'].items()}
for name, rows in external.items():
    indexed(rows, schema['external_tables'][name]['primary_key'], name)
master_ids = {r['master_id'] for r in external['MASTER']}
assert len(master_ids) == 772
for r in external['MASTER_RELATIONS']:
    assert r['input_master_id'] in master_ids and r['dependent_master_id'] in master_ids, r
    assert r['input_master_id'] != r['dependent_master_id'], r
_, terms = read_csv(root / 'masters/architecture_abbreviations.csv')
assert len(indexed(terms, ['略称'], 'abbreviation')) == 706
for name,t in defs.items():
    cols, rows = read_csv(root / 'templates' / (name + '.csv'))
    assert cols == t['columns'] and not rows, (name, 'template mismatch')
for f in (root / 'skills').glob('*.md'):
    assert len(f.read_text(encoding='utf-8')) <= 20000, f

example = json.loads((root / 'examples/sample.json').read_text(encoding='utf-8'))
assert set(example) == set(defs)
dataset = {**external, **example}
for name,t in defs.items():
    rows = dataset[name]
    indexed(rows,t['primary_key'],name)
    for r in rows:
        assert set(r)==set(t['columns']), (name, 'columns')
        assert all(r.get(k) for k in t['required']), (name, 'required',r)
        for c,values in t['enums'].items():
            assert not r[c] or r[c] in values, (name,c,r[c])
        for fk in t['foreign_keys']:
            k = key(r, fk['columns'])
            if fk['nullable'] and not k[-1]:
                continue
            assert all(k), (name,'empty foreign key',fk)
            assert k in {key(v,fk['target_columns']) for v in dataset[fk['table']]}, (name,'broken reference',fk,k)
items = {(r['project_id'],r['item_id']):r for r in dataset['PROJECT_ITEMS']}
assert len({(r['project_id'],r['master_id'],r['scope_id']) for r in items.values()}) == len(items)
for issue in dataset['ISSUES']:
    primary = [r for r in dataset['ISSUE_ITEM_LINKS'] if r['project_id']==issue['project_id'] and r['issue_id']==issue['issue_id'] and r['relation_type']=='PRIMARY']
    assert [r['item_id'] for r in primary] == ([issue['primary_item_id']] if issue['primary_item_id'] else [])
for row in items.values():
    for status, values, evidence in [('applicability', ['APPLICABLE','NOT_APPLICABLE'], 'applicability_event_id'),('decision_state',['DECIDED','CONDITIONAL','PROVISIONAL'],'decision_event_id'),('approval_state',['APPROVED','REJECTED','CONDITIONAL','NOT_REQUIRED'],'approval_event_id'),('verification_state',['VERIFIED','FAILED','NOT_REQUIRED'],'verification_event_id')]:
        if row[status] in values: assert row[evidence], (status,row)
for r in dataset['REVIEW_RUNS']:
    done = {v['master_id'] for v in dataset['COVERAGE'] if (v['project_id'],v['review_id'])==(r['project_id'],r['review_id'])}
    assert int(r['master_count']) == len(master_ids) and int(r['reviewed_master_count']) == len(done)
print(f'OK: {len(master_ids)} design items, {len(terms)} terms, {len(external["FACTOR_MASTER"])} decision factors, {len(external["MASTER_RELATIONS"])} relations, {len(defs)} tables, {sum(map(len, example.values()))} fictional records.')
