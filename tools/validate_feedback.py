"""Reference test suite for feedback adaptation, not a tenant/semantic test."""
from pathlib import Path
import copy,sys,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agent/scripts'))
from feedback_memory import *
def reject(fn):
    try:fn()
    except (ValueError,KeyError,TypeError):return
    raise AssertionError('unexpected acceptance')
def jid(n):return f'00000000-0000-4000-8000-{n:012d}'
def make(n,ops,base=0,kind='W',scope=[1,0],basis=1,mode=1):
    return {'version':1,'job':jid(n),'feedback':jid(100+n),'kind':kind,'scope':scope,'base':base,'basis':basis,'mode':mode,'ops':ops}
def go(rows,d,**kw):
    default={'expected_kind':'W','expected_scope':[1,0],'authorized':True,'auto_authorized':True};default.update(kw);return apply(rows,d,**default)
for kind,spec in S['masters'].items():
    assert parse((ROOT/'masters'/spec['file']).read_bytes().decode('utf-8'),kind)==[]
r1=[1,1,1,'会議時点で行為が完了している','完了済みの行為には完了形を使用し、予定・依頼と区別する。','ご承認いただく。','ご承認いただいた。',2,1]
d1=make(1,[[1,1,r1,'時制の明確化']])
assert auto_eligible(d1)
p1=go([],d1);assert p1==[r1]
r2=[1,2,1,'会議時点で行為が完了している','完了した行為は、発言主体と確定度を保持しつつ完了形を使用する。','説明する。','説明した。',2,1]
d2=make(2,[[2,1,r1,r2,'表現の適用条件を明確化']],1)
p2=go(p1,d2);assert p2==[r2] and p1==[r1]
d3=make(3,[[3,1,r2,'別の規則へ統合']],2,mode=2)
reject(lambda:go(p2,d3));p3=go(p2,d3,approved=True);assert p3[0][8]==2 and head(p3)==3
reject(lambda:go(p2,d2)) # stale
reject(lambda:go([],d1,authorized=False))
reject(lambda:go([],d1,expected_scope=[3,1]))
reject(lambda:go([],d1,auto_authorized=False))
not_explicit=copy.deepcopy(d1);not_explicit['basis']=2;reject(lambda:go([],not_explicit))
review=make(4,[[1,1,r1,'レビュー方法候補']],kind='R')
reject(lambda:go([],review,expected_kind='R'));assert go([],review,expected_kind='R',approved=True)
conflict=copy.deepcopy(d2);conflict['ops'][0][2][4]='異なる旧値';reject(lambda:go(p1,conflict))
r_duplicate=[2,2,*r1[2:]];reject(lambda:go(p1,make(5,[[1,2,r_duplicate,'重複']],1)))
r_reuse=copy.deepcopy(r1);r_reuse[1]=4;reject(lambda:go(p3,make(6,[[1,1,r_reuse,'再利用']],3)))
r_bad=copy.deepcopy(r1);r_bad[4]='=1+2';reject(lambda:go([],make(7,[[1,1,r_bad,'不正文字']])));r_bad[4]='改行\n禁止';reject(lambda:go([],make(7,[[1,1,r_bad,'改行']])))
r_quote=copy.deepcopy(r1);r_quote[3]='例, "引用符"';assert parse(serialize([r_quote],'W'),'W')==[r_quote]
reject(lambda:parse('id,rev,category,condition,rule,before_example,after_example,priority,state\r\n','W'))
reject(lambda:go([],make(8,[[1,1,r1,'同じ行'],[1,1,r1,'重複']])))
msgs=pack(d2,64);assert unpack(msgs[::-1]+msgs[:1])==d2
reject(lambda:unpack(msgs[:-1]));bad=loads(msgs[0]);bad['data']='A'+bad['data'][1:] if not bad['data'].startswith('A') else 'B'+bad['data'][1:];reject(lambda:unpack(msgs+[dump(bad)]))
candidate={'version':1,'job':jid(9),'feedback':jid(109),'kind':'T','scope':[1,0],'basis':1,'candidate':['','商品名と一般名称が一致','一般名称で記載の候補','匿名化された理由']}
assert unpack(pack(candidate))==candidate;reject(lambda:go([],candidate,expected_kind='T',approved=True))
sc=copy.deepcopy(candidate);sc['scope']=[3,1];reject(lambda:check_delta(sc))
# Source artifacts are fictional. Never seed a deployed master with these examples.
if '--write-examples' in sys.argv:
    e=ROOT/'examples'
    for name,p in [('feedback.delta.add.json',d1),('feedback.delta.update.json',d2),('feedback.delta.retire.json',d3),('feedback.candidate.json',candidate)]:
        (e/name).write_text(dump(p)+'\n',encoding='utf-8')
    (e/'feedback.writing.rev1.csv').write_bytes(serialize(p1,'W').encode('utf-8'))
    (e/'feedback.writing.rev2.csv').write_bytes(serialize(p2,'W').encode('utf-8'))
    (e/'feedback.writing.rev3.csv').write_bytes(serialize(p3,'W').encode('utf-8'))
    (e/'feedback.teams.posts.jsonl').write_text('\n'.join(pack(d1))+'\n',encoding='utf-8')
print('OK: feedback masters, add/update/retire, canonical CSV, old rev/row, scope, auth gate, duplicates, candidate isolation, fragment round-trip.')
