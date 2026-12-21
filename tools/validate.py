"""Executable reference acceptance fixtures. No network or company information."""
from pathlib import Path
import sys,copy,csv,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agent/scripts'))
from project_memory import *
from project_memory import S
initial=read(ROOT/'templates/project.initial.json')
validate(initial)
mr=initial['mr']
def job(base,n,ops,p=1):return {'version':2,'p':p,'base':base,'mr':mr,'job':f'00000000-0000-4000-8000-{n:012d}','ops':ops}
def add(t,row):return [1,t,row[0],row]
def change(t,id,col,old,new,r):return [2,t,id,col,old,new,r]
def error(fn):
    try:fn()
    except (ValueError,KeyError,TypeError):return
    raise AssertionError('expected rejection')
d1=job(0,1,[
 add('u',[1,'発注者担当','発注者','架空組織']),
 add('b',[1,0,'建物全体']),
 add('s',[1,1,'2026-12-22','example:meeting-1','第1回架空会議','原文']),
 add('i',[1,1,1,1,1,0,0,'事業目的',2,2,0,0,0]),
 add('r',[1,0,0,0,0,1,'第1回 設計打合せ議事録\n\n']),
 add('r',[2,1,1,1,1,1,'事業目的について説明があり、継続して検討する。\n']),
 add('m',[1,'2026-12-22','第1回 設計打合せ','','','',[1],1,[1,2]]),
 add('v',[1,1,1,1,'2026-12-22',1,[1,2]]),
 add('r',[3,1,25,0,1,2,'次回、用途と事業要件の詳細を確認することを提案する。']),
 add('n',[1,1,1,1,1,3,1]),
])
p1=apply_delta(initial,d1)
d2=job(1,2,[
 add('r',[4,1,22,1,1,1,'事業目的について説明があり、次回までに要求条件を整理する。\n']),
 add('cr',[1,4,2]),
 add('v',[2,1,2,2,'2026-12-22',1,[1,4]]),
 change('m',1,8,[1,2],[1,2,4],4),
 add('a',[1,1,1,'',0,2,4,4]),
 [3,'n',1,[1,1,1,1,1,3,1],4],
])
p2=apply_delta(p1,d2,True)
assert not p2['t']['n'] and p2['high']['n']==1
old='第1回 設計打合せ議事録\n\n事業目的について説明があり、継続して検討する。\n'
new='第1回 設計打合せ議事録\n\n事業目的について説明があり、次回までに要求条件を整理する。\n'
assert restore(p2,1,1)==old and restore(p2,1,2,True)==new
error(lambda:restore(p2,1,1,True))
posts=pack(d2,chunk=64)
assert unpack(posts[::-1]+posts[:1])==d2
error(lambda:unpack(posts[:-1]))
f=loads(posts[0]);f['data']='A'+f['data'][1:] if f['data'][0]!='A' else 'B'+f['data'][1:]
error(lambda:unpack(posts+[dump(f)]))
error(lambda:apply_delta(p2,d2,True))
error(lambda:apply_delta(p1,d2,False))
error(lambda:apply_delta(p1,job(1,3,[change('i',1,4,99,3,2)]),True))
error(lambda:apply_delta(p1,job(1,4,[change('r',2,6,p1['t']['r'][1][6],'改変',2)]),True))
error(lambda:apply_delta(p1,job(1,5,[[3,'r',2,p1['t']['r'][1],3]]),True))
error(lambda:apply_delta(p1,job(1,6,[add('i',[2,999999,1,0,0,0,0,'未知',0,0,0,0,0])])))
error(lambda:apply_delta(p1,job(1,7,[add('r',[3,1,25,0,1,2,'重複'])])))
error(lambda:apply_delta(p1,job(1,8,[change('m',1,8,[1,2],[1,2,3],3),add('v',[2,1,2,1,'2026-12-22',1,[1,3]])]),True))
error(lambda:apply_delta(p1,job(1,9,[change('m',1,8,[1,2],[1],2)]),True))
error(lambda:apply_delta(p2,job(2,10,[add('n',[1,1,1,1,1,3,1])])))
error(lambda:apply_delta(p1,job(1,11,[add('b',[2,0,'別物件'])],p=2)))
error(lambda:loads('{"a":1,"a":2}'))
error(lambda:apply_delta(p1,job(1,12,[add('x',[1,1,'分類','中分類','小分類','汎用項目','確認する',3,2,1])])))
# master counts, codebook, legacy IDs, glossary and relations.
ex=external()
with (ROOT/'masters/master_revision.csv').open(encoding='utf-8-sig',newline='') as f: reg=list(csv.DictReader(f))
assert len(reg)==1 and reg[0]['master_revision']==mr and int(reg[0]['master_count'])==len(ex['MASTER'])==772 and int(reg[0]['factor_count'])==len(ex['FACTOR'])==20
with (ROOT/'masters/architecture_abbreviations.csv').open(encoding='utf-8-sig',newline='') as f: assert len(list(csv.DictReader(f)))==706
with (ROOT/'masters/codes.csv').open(encoding='utf-8-sig',newline='') as f: codes={(r['domain'],r['code']):r['meaning'] for r in csv.DictReader(f)}
assert codes=={(d,k):v for d,items in S['codes'].items() for k,v in items.items()}
# Deterministic fictional examples, never use real project data.
if '--write-examples' in sys.argv:
    exdir=ROOT/'examples';exdir.mkdir(exist_ok=True)
    for name,data in [('project.rev1.json',p1),('project.rev2.json',p2),('delta.01.json',d1),('delta.02.json',d2)]:
        (exdir/name).write_text(dump(data)+'\n',encoding='utf-8')
    (exdir/'teams.posts.jsonl').write_text('\n'.join(pack(d2))+'\n',encoding='utf-8')
    (exdir/'minutes.rev1.txt').write_text(old,encoding='utf-8')
    (exdir/'minutes.rev2.txt').write_text(new,encoding='utf-8')
print('OK: 772 master items, 706 abbreviations, 20 decision factors; v2 validation, exact revisions, approval, conflicts, transport and rejection tests.')
