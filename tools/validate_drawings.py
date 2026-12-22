"""Fictional tests for revision and comparison identity, amount arithmetic, missing values and task compatibility."""
import sys,uuid,copy,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'agent/scripts'))
import office_memory as o,drawing_memory as d,task_memory as tq
def rejects(fn):
    try:fn()
    except (ValueError,KeyError,IndexError,TypeError):return
    raise AssertionError('expected rejection')
def initial(kind):return o.read_xlsx(next((ROOT/'initial').glob(kind+'_*.xlsx')))
p,m=initial('PROJECT'),initial('MASTERS')
base=o.make('DRAWINGS',[3,1],0,d.init(1))
now=202612220900
def tx(snapshot,ops):return {'version':1,'p':1,'base':snapshot['meta']['rev'],'job':str(uuid.uuid4()),'ops':ops}
v1=[1,'dwg-a','A-101','平面図','意匠','A',0,2,now,'fictional://v1','']
v2=[2,'dwg-a','A-101','平面図','意匠','B',1,2,now,'fictional://v2','']
b1=[1,'a-b',1,'fictional://v1','fictional://v2',now,'fictional://transmittal']
c1=[1,1,1,2,'floor-change',0,0,'1階事務室',3,'100㎡','120㎡','架空の要求',['fictional://minutes'],1,[],'電気設備']
c2=[2,1,1,2,'lighting',0,0,'1階照明',1,'30台','36台','架空の要求',['fictional://notes'],1,[],'電気設備']
q1=[1,1,[1],'floor-m2','内装','床','㎡','100','120','5000','5000','JPY','同じ仕様・単価、税別',['fictional://takeoff'],1,[]]
q2=[2,1,[2],'lighting-ea','電気','照明','台','30','36','10000',None,'JPY','新版の単価未確認',['fictional://takeoff'],1,[]]
ops=[[1,k,r] for k,r in [('v',v1),('v',v2),('b',b1),('c',c1),('c',c2),('q',q1),('q',q2)]]
r1=o.prepare_drawings(base,tx(base,ops),p,m,True)
rep=d.report(o.decode(r1)[1],1)
assert rep['lines'][0]['qty_delta']=='20' and rep['lines'][0]['amount_delta']=='100000'
assert rep['lines'][1]['amount_delta'] is None and rep['totals']['JPY']['unknown_count']==1 and not rep['totals']['JPY']['complete_amount']
bad=copy.deepcopy(q1);bad[0]=3
rejects(lambda:o.prepare_drawings(r1,tx(r1,[[1,'q',bad]]),p,m,True,False,[base]))
bad=copy.deepcopy(c1);bad[0]=3;bad[4]='new';bad[5]=999
rejects(lambda:o.prepare_drawings(r1,tx(r1,[[1,'c',bad]]),p,m,True,False,[base]))
# Reviewed state requires explicit authorization and actual provenance; rate may remain unknown.
cc1=copy.deepcopy(c1);cc1[13]=2;cc1[14]=['fictional://review1']
cc2=copy.deepcopy(c2);cc2[13]=2;cc2[14]=['fictional://review2']
qq1=copy.deepcopy(q1);qq1[14]=2;qq1[15]=['fictional://review1']
qq2=copy.deepcopy(q2);qq2[14]=2;qq2[15]=['fictional://review2']
d2=tx(r1,[[2,'c',c1,cc1],[2,'c',c2,cc2],[2,'q',q1,qq1],[2,'q',q2,qq2]])
rejects(lambda:o.prepare_drawings(r1,d2,p,m,True,False,[base]))
r2=o.prepare_drawings(r1,d2,p,m,True,True,[base])
assert d.report(o.decode(r2)[1],1)['totals']['JPY']['unknown_count']==1
qq3=copy.deepcopy(qq2);qq3[10]='9000';qq3[15].append('fictional://price-check')
r3=o.prepare_drawings(r2,tx(r2,[[2,'q',qq2,qq3]]),p,m,True,True,[base,r1])
rep=d.report(o.decode(r3)[1],1)
assert rep['lines'][1]['amount_delta']=='24000' and rep['totals']['JPY']['known_net']=='124000' and rep['totals']['JPY']['complete_amount']
# Missing quantity coverage must not create complete amount.
c3=copy.deepcopy(c1);c3[0]=3;c3[4]='another-change'
r4=o.prepare_drawings(r3,tx(r3,[[1,'c',c3]]),p,m,True,False,[base,r1,r2])
rep=d.report(o.decode(r4)[1],1);assert rep['unmapped_change_ids']==[3] and not rep['totals']['JPY']['complete_amount']
assert o.latest([r3,r1,base,r2],'DRAWINGS',[3,1])==r3
rejects(lambda:o.latest([base,r3],'DRAWINGS',[3,1]))
rejects(lambda:o.prepare_drawings(r3,tx(r3,[[2,'v',v1,v2]]),p,m,True,True,[base,r1,r2]))
with tempfile.TemporaryDirectory() as td:
    target=Path(td)/o.filename(r3);o.write_xlsx(r3,target);assert o.read_xlsx(target)==r3
    task=initial('TASKS');rows=[]
    for i,kind in ((1,6),(2,7)):
        rows.append([1,[i,kind,1,0,1,3,1,now,0,0,now,0,0,0,'drawing-task-'+str(i),'fictional://drawing','架空の図面タスク','',[],'']])
    delta={'version':1,'owner':1,'base':0,'job':str(uuid.uuid4()),'ops':rows}
    r=o.prepare_tasks(task,delta,True);assert [x[1] for x in o.decode(r)[1]['tasks']]==[6,7]
print('OK: DRAWINGS revision/batch/reference identity, quantity/price difference, unknown/no coverage, review gate, duplicate and lineage rejection; task kinds 6 and 7.')
