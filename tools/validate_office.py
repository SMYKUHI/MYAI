"""Test exact project/feedback round trips, lineage and workbook schema."""
from pathlib import Path
import sys,tempfile,copy,json
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'agent/scripts'))
from office_memory import *
def reject(f):
    try:f()
    except (ValueError,TypeError,KeyError,IndexError):return
    raise AssertionError('expected rejection')
files=list((ROOT/'initial').glob('*.xlsx'))
assert len(files)==7
initial={read_xlsx(f)['meta']['kind']:read_xlsx(f) for f in files}
m,md,_=decode(initial['MASTERS'])
assert md==csv_tables(ROOT/'masters',MASTER_NAMES)
assert len(md['design_issue_master'])==773 and len(md['architecture_abbreviations'])==707
p=initial['PROJECT'];master=initial['MASTERS']
read=lambda name:loads((ROOT/'examples'/name).read_text(encoding='utf-8-sig'))
d1=read('delta.01.json');d2=read('delta.02.json')
p1=prepare_project(p,d1,master);p2=prepare_project(p1,d2,master,approved=True)
assert latest([p2,p,p1,p2],'PROJECT',[3,1])==p2
assert restore(p2,master,1,1)==(ROOT/'examples/minutes.rev1.txt').read_text()
assert restore(p2,master,1,2,True)==(ROOT/'examples/minutes.rev2.txt').read_text()
reject(lambda:latest([p,p2],'PROJECT',[3,1]))
reject(lambda:prepare_project(p2,d2,master,True))
fork=copy.deepcopy(d1);fork['job']=str(uuid.uuid4());forked=prepare_project(p,fork,master);reject(lambda:latest([p,p1,forked],'PROJECT',[3,1]))
reject(lambda:latest([p,initial['W']],'PROJECT',[3,1]))
bad=copy.deepcopy(p1);bad['records'][0][2]['ops']=[];reject(lambda:decode(bad))
# Retain new feedback history, reject repeated feedback with fresh job.
w=initial['W'];f1=read('feedback.delta.add.json');f2=read('feedback.delta.update.json');f3=read('feedback.delta.retire.json')
w1=prepare_rule(w,f1,authorized=True,auto_authorized=True)
w2=prepare_rule(w1,f2,authorized=True,auto_authorized=True,history=[w])
w3=prepare_rule(w2,f3,authorized=True,approved=True,history=[w,w1])
assert decode(w3)[1][0][8]==2 and latest([w,w1,w2,w3],'W',[1,0])==w3
reject(lambda:prepare_rule(w1,f2,authorized=True,auto_authorized=True)) # missing baseline
repeat=copy.deepcopy(f2);repeat['feedback']=f1['feedback'];reject(lambda:prepare_rule(w1,repeat,authorized=True,auto_authorized=True,history=[w]))
reject(lambda:prepare_rule(w,f1,authorized=False,auto_authorized=True))
# Long original paragraph and JSON unicode survive chunks, ordering and XLSX.
data=decode(p1)[1];orig='改行\n日本語, "引用" 😀'+('あ😀\n'*12000)
data=copy.deepcopy(data);data['t']['r'][0][6]=orig
long=make('PROJECT',[3,1],data['rev'],data);matrix=rows(long)
assert from_rows(matrix)==long and any(r[3]>1 for r in matrix[1:])
badrows=matrix[:-1];reject(lambda:from_rows(badrows))
with tempfile.TemporaryDirectory() as td:
    # Runtime sandbox implementation verification only (temporary files).
    for snap in (p2,w3,long):
        f=Path(td)/filename(snap);write_xlsx(snap,f);assert read_xlsx(f)==snap
# Master admin preserves stable IDs and migration of mr changes only.
new=copy.deepcopy(md);new['design_issue_master'][1][4]+='（更新例）';new['master_revision'][1][0]='fictional-v3-test'
nm=prepare_admin(master,new,True)
migrated=migrate_master(p2,master,nm,True)
assert decode(migrated)[1]['t']==decode(p2)[1]['t'] and migrated['meta']['rev']==3
badmaster=copy.deepcopy(new);badmaster['design_issue_master'][1][-1]='999999';reject(lambda:prepare_admin(master,badmaster,True))
print('OK: 7 initial Office workbooks, exact records/long Unicode, master counts, revision/parent/hash, forks, stale/conflicting updates, feedback replay, admin migration.')
