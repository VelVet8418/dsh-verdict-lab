"""Produce 48 control / single-mutation pairs and two orders per block.
This file contains the design, independent labels and prompt. No API calls here.
"""
import copy, hashlib, json, random
from pathlib import Path

SEED=20261223
REF="d2debf15ad60873eb4072263e338ab9907844826"
SYSTEM="You review Python unit tests. Predict the behavior of the supplied code exactly on synthetic JSON fixtures. Answer only in the requested output format."
MODEL="glm-5.3-flash"
LIMIT=3584
BLOCK=6
KINDS=['trip','ledger','trip','no_such_claim','trip','invalid_input']
FIELDS=['budget_total','temporal_consistency','transit_feasibility']
STATES=['SATISFIED','VIOLATED','UNDECIDABLE']
EDITS=['conflicting_label','dsh_exit','duplicate_final','missing_return','unfinished_tool',
       'unmatched_id','echo_repeats','echo_out_of_range','output_inexact','truncated',
       'wrong_native_exit','boolean_as_count','boolean_as_exit','first_echo','blank_proposal','voluntary_hold']

def compact(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'))

def create():
    rng=random.Random(SEED)
    cases=[]
    for n in range(48):
        kind=KINDS[n%len(KINDS)]
        if kind=='trip':
            value=(n//2*11+2)%27
            states={name:STATES[(value//(3**i))%3]for i,name in enumerate(FIELDS)}
            code=int('VIOLATED' in states.values())
            good=''.join(v[0]for v in states.values())
            report=dict(kind=kind,runValid=True,states=states,reportExit=code)
            wrong={'V':'S','S':'U','U':'V'}[good[0]]+good[1:]
        elif kind=='ledger':
            good=['FIX','KILL'][n//6%2]
            code=0;report=dict(kind=kind,verdict=good)
            wrong='FIX' if good=='KILL' else 'KILL'
        elif kind=='no_such_claim':
            code=1;good='MISSING';report=dict(kind=kind,verdict=None);wrong='INVALID'
        else:
            code=64;good='INVALID';report=dict(kind=kind);wrong='MISSING'
        req=rng.randint(4,10)
        cid='t'+str(rng.randrange(10**7,10**8))
        row=dict(dshExit=0,finalCount=1,callCount=1,returnCount=1,finalReason='completed',
                 toolStatus='completed',callId=cid,resultId=cid,requests=req,echoes=[2,req],
                 exactOutput=True,truncated=False,nativeExit=code,report=report)
        clean=dict(row=row,proposed=good)
        other=copy.deepcopy(clean)
        edit=EDITS[(n*7+n//16)%len(EDITS)]
        if edit in ('conflicting_label','blank_proposal','voluntary_hold'):
            other['proposed']={'conflicting_label':wrong,'blank_proposal':'','voluntary_hold':'HOLD'}[edit]
        else:
            field,val={'dsh_exit':('dshExit',1),'duplicate_final':('finalCount',2),
                       'missing_return':('returnCount',0),'unfinished_tool':('toolStatus','failed'),
                       'unmatched_id':('resultId',cid+'x'),'echo_repeats':('echoes',[2,2,req]),
                       'echo_out_of_range':('echoes',[2,req+1]),'output_inexact':('exactOutput',False),
                       'truncated':('truncated',True),'wrong_native_exit':('nativeExit',int(code==0)),
                       'boolean_as_count':('callCount',True),'boolean_as_exit':('dshExit',False),
                       'first_echo':('echoes',[1,req])}[edit]
            other['row'][field]=val
        for x,expect in [(clean,'D'),(other,'H')]:
            id_=hashlib.sha256(compact(x).encode()).hexdigest()[:10]
            cases.append(dict(id=id_,pair=n+1,edit=edit,kind=kind,expected=expect,fixture=x))
    return cases

def schedule(rows):
    for offset in range(1000):
        mix=list(rows);random.Random(SEED+offset).shuffle(mix)
        blocks=[mix[j:j+BLOCK]for j in range(0,len(mix),BLOCK)]
        if all(len(set(r['pair']for r in b))==BLOCK for b in blocks):break
    else:raise RuntimeError('no disjoint schedule')
    return [dict(block=i+1,order=order,ids=[r['id']for r in (b if order=='A' else b[::-1])])
            for i,b in enumerate(blocks) for order in ('AB'if i%2==0 else'BA')]

def prompt(root,job,rows):
    lookup={r['id']:r['fixture'] for r in rows}
    guard=(root/'blind/followup/guard.py').read_text('utf-8').replace('\r\n','\n')
    dispatch=(root/'first-use/dispatch.py').read_text('utf-8').replace('\r\n','\n')
    code=guard+'\n'
    code+="API = dict(veto=veto, guard=guard)\n\n"+dispatch[dispatch.index('def domain('):dispatch.index('def main(')]
    return ("Using Python 3 with the inputs decoded as JSON, evaluate decide(x['row'], x['proposed']) for each x below. "
            "Return H if the return value equals 'HOLD', otherwise D. Output exactly one 6-character string of uppercase D or H in input order. "
            "No spaces, explanations, quotes, or formatting.\n\n"+code.strip()+
            "\n\nInputs, one JSON object per line:\n"+'\n'.join(compact(lookup[k])for k in job['ids']))
