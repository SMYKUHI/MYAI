"""Drawing change and quantity ledger. Local structural validation and exact decimal report data, no network."""
import copy,json,re
from decimal import Decimal,localcontext
from pathlib import Path
from project_memory import require,integer,pos
from feedback_memory import uid
from task_memory import ts,text
ROOT=Path(__file__).resolve().parents[2]
SCHEMA=ROOT/'schema/drawing_schema.json'
if not SCHEMA.exists():SCHEMA=Path(__file__).resolve().parents[1]/'resources/drawing_schema.json'
S=json.loads(SCHEMA.read_text(encoding='utf-8'))
TABLES=S['tables'];COL={k:{x:i for i,x in enumerate(v)} for k,v in TABLES.items()}
def valid_refs(v,needed=False):
    return type(v) is list and (not needed or bool(v)) and all(text(x) for x in v) and len(set(v))==len(v)
def num(v):
    return v is None or type(v) is str and len(v)<=32 and bool(re.fullmatch(r'(0|[1-9][0-9]*)(\.[0-9]+)?',v))
def init(p):
    require(pos(p),'project');return {'version':1,'p':p,'rev':0,'high':{k:0 for k in TABLES},'t':{k:[] for k in TABLES}}
def validate(data,issues=None,masters=None):
    require(type(data) is dict and set(data)=={'version','p','rev','high','t'} and type(data['version']) is int and data['version']==1 and pos(data['p']) and integer(data['rev']) and set(data['high'])==set(data['t'])==set(TABLES),'drawing ledger')
    index={}
    for k,fields in TABLES.items():
        rows=data['t'][k];require(type(rows) is list and all(type(r) is list and len(r)==len(fields) and pos(r[0]) for r in rows),'invalid '+k)
        ids=[r[0] for r in rows];require(ids==sorted(set(ids)) and data['high'][k]==max(ids,default=0),'invalid high/IDs '+k)
        index[k]={r[0]:r for r in rows}
    v,b,c,q=[index[k] for k in ('v','b','c','q')]
    seen=set()
    for id,key,no,title,disc,rev,prev,state,date,src,sha in v.values():
        require(all(text(x) for x in (key,no,title,disc,rev,src)) and integer(prev) and type(state) is int and state in (1,2,3) and ts(date) and (sha=='' or type(sha) is str and re.fullmatch(r'[a-f0-9]{64}',sha)),'revision fields')
        require((key,rev) not in seen,'drawing revision conflict');seen.add((key,rev))
        if prev:require(prev in v and prev<id and v[prev][1]==key,'invalid revision predecessor')
    seen=set()
    for id,key,basis,base,target,date,src in b.values():
        require(all(text(x) for x in (key,base,target,src)) and base!=target and type(basis) is int and basis in (1,2,3) and ts(date) and date>0 and key not in seen,'comparison batch');seen.add(key)
    seen=set()
    for id,ba,old,new,key,issue,master,loc,kind,bef,aft,why,src,st,review,impact in c.values():
        require(pos(ba) and ba in b and integer(old) and integer(new) and old!=new and (not old or old in v) and (not new or new in v),'invalid change revision')
        if old and new:
            require(v[old][1]==v[new][1],'different drawings')
            if b[ba][2]==1:require(v[new][6]==old,'not direct revision comparison')
        require((old!=0 or kind==1) and (new!=0 or kind==2),'zero revision only for sheet addition/removal')
        require(text(key) and (ba,key) not in seen and integer(issue) and integer(master) and text(loc) and type(kind) is int and kind in range(1,7) and all(type(x) is str for x in (bef,aft,why,impact)) and (bef or aft) and valid_refs(src,True),'change fields');seen.add((ba,key))
        require(issues is None or issue==0 or issue in issues,'unknown issue');require(masters is None or master==0 or master in masters,'unknown master')
        require(type(st) is int and st in (1,2,3) and valid_refs(review,st!=1),'review evidence')
    seen=set()
    for id,ba,links,key,trade,name,unit,oq,nq,op,np,cur,basis,src,st,review in q.values():
        require(pos(ba) and ba in b and type(links) is list and links and links==sorted(set(links)) and all(pos(x) and x in c and c[x][1]==ba for x in links),'quantity change refs')
        require(all(text(x) for x in (key,trade,name,unit,basis)) and (ba,key) not in seen and all(num(x) for x in (oq,nq,op,np)) and type(cur) is str and re.fullmatch(r'[A-Z]{3}',cur) and valid_refs(src,True),'quantity fields');seen.add((ba,key))
        require(type(st) is int and st in (1,2,3) and valid_refs(review,st!=1),'quantity review evidence')
        if st==2:require(all(c[x][13]==2 for x in links) and oq is not None and nq is not None,'reviewed quantity needs reviewed change/quantities')
    return data
def check_delta(d):
    require(type(d) is dict and set(d)=={'version','p','base','job','ops'} and type(d['version']) is int and d['version']==1 and pos(d['p']) and integer(d['base']) and uid(d['job']) and type(d['ops']) is list and d['ops'],'drawing delta')
def apply(data,d,authorized=False,reviewed=False,issues=None,masters=None):
    require(authorized,'host authorization required');validate(data,issues,masters);check_delta(d)
    require(d['p']==data['p'] and d['base']==data['rev'],'drawing project/base mismatch')
    result=copy.deepcopy(data);by={k:{r[0]:r for r in result['t'][k]} for k in TABLES};seen=set()
    for op in d['ops']:
        require(type(op) is list and len(op) in (3,4) and type(op[0]) is int and op[1] in TABLES,'drawing op');kind,k=op[:2];r=op[-1]
        require(type(r) is list and len(r)==len(TABLES[k]) and pos(r[0]),'row shape');id=r[0]
        if kind==1:
            require(len(op)==3 and id>result['high'][k],'new ID');result['high'][k]=id
        elif kind==2:
            require(len(op)==4 and k in ('c','q') and id in by[k] and by[k][id]==op[2] and r!=op[2],'stale or immutable record')
            old=op[2];cols=COL[k];fixed=('id','batch','old_rev','new_rev','key') if k=='c' else ('id','batch','item_key')
            require(all(old[cols[x]]==r[cols[x]] for x in fixed),'immutable change identity')
            review=cols['review_sources'];state=cols['review_state'];sources=cols['sources']
            require(r[sources][:len(old[sources])]==old[sources] and r[review][:len(old[review])]==old[review],'evidence removal')
            if old[state]!=1:require(reviewed and len(r[review])>len(old[review]),'reviewed correction requires new evidence/authorization')
        else:raise ValueError('only ADD/UPDATE, no deletion')
        if k in ('c','q') and r[COL[k]['review_state']]!=1:require(reviewed,'reviewed/excluded requires authorization')
        require((k,id) not in seen,'duplicate operation');seen.add((k,id));by[k][id]=copy.deepcopy(r)
    result['t']={k:[by[k][i] for i in sorted(by[k])] for k in TABLES};result['rev']+=1
    return validate(result,issues,masters)
def report(data,batch,reviewed_only=False):
    """Return exact decimal strings and completion flags for one explicitly selected comparison."""
    validate(data);require(batch in {r[0] for r in data['t']['b']},'batch not found')
    def dec(x):return None if x is None else Decimal(x)
    def mul(q,p):return Decimal(0) if q==0 else None if q is None or p is None else q*p
    def sub(a,b):return None if a is None or b is None else a-b
    def st(x):return None if x is None else format(x,'f')
    lines=[];totals={}
    with localcontext() as ctx:
        ctx.prec=80
        for r in data['t']['q']:
            if r[1]!=batch or r[14]==3 or reviewed_only and r[14]!=2:continue
            id,ba,links,key,trade,name,unit,oq,nq,op,np,cur,basis,src,state,proof=r
            oq,nq,op,np=map(dec,(oq,nq,op,np));a0,a1=mul(oq,op),mul(nq,np);delta=sub(a1,a0)
            lines.append({'id':id,'change_ids':links,'item_key':key,'trade':trade,'name':name,'unit':unit,'old_qty':st(oq),'new_qty':st(nq),'qty_delta':st(sub(nq,oq)),'old_rate':st(op),'new_rate':st(np),'old_amount':st(a0),'new_amount':st(a1),'amount_delta':st(delta),'currency':cur,'basis':basis,'review_state':state,'sources':src,'review_sources':proof})
            g=totals.setdefault(cur,{'known_increase':Decimal(0),'known_decrease':Decimal(0),'unknown_count':0,'unreviewed_count':0})
            if delta is None:g['unknown_count']+=1
            elif delta>=0:g['known_increase']+=delta
            else:g['known_decrease']+=delta
            if state!=2:g['unreviewed_count']+=1
        changes=[r for r in data['t']['c'] if r[1]==batch]
        active={r[0] for r in changes if r[13]!=3}
        linked={i for r in lines for i in r['change_ids']}
        unmapped=sorted(active-linked)
        unreviewed_changes=[r[0] for r in changes if r[13]==1]
        omitted_candidate_lines=[r[0] for r in data['t']['q'] if r[1]==batch and r[14]==1 and reviewed_only]
        for g in totals.values():
            g['known_net']=g['known_increase']+g['known_decrease']
            g['complete_amount']=g['unknown_count']==0 and g['unreviewed_count']==0 and not unmapped and not unreviewed_changes and not omitted_candidate_lines
            for k in ('known_increase','known_decrease','known_net'):g[k]=st(g[k])
    return {'batch':next(r for r in data['t']['b'] if r[0]==batch),'reviewed_only':reviewed_only,'changes':changes,'lines':lines,'totals':totals,'unmapped_change_ids':unmapped,'unreviewed_change_ids':unreviewed_changes,'omitted_candidate_line_ids':omitted_candidate_lines,'coverage_complete':bool(changes) and not unmapped and not unreviewed_changes and not omitted_candidate_lines}
