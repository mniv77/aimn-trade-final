#!/usr/bin/env python3
"""ACADEMY-005C: paired common-feature comparisons; development only."""
import argparse, json, math, os, tempfile
from pathlib import Path
from collections import Counter
import aimn_academy004_similarity_learning as learn
import aimn_academy005_autonomous_recognition as base

MARGIN = 0.05

def compare(model,row):
    v=learn.vector(row); scales=model['scales']; best=None
    # Select a pair by minimum combined distance on the identical feature set.
    for a in model['examples']:
        if a['kind']!=learn.KINDS[0]: continue
        for b in model['examples']:
            if b['kind']!=learn.KINDS[1]: continue
            keys=[k for k in scales if all(x[k] is not None for x in (v,a['vector'],b['vector']))]
            if len(keys)<learn.MIN_SHARED: continue
            def dist(e): return math.sqrt(sum(((v[k]-e['vector'][k])/scales[k])**2 for k in keys)/len(keys))
            da,db=dist(a),dist(b)
            rank=(da+db,-len(keys),a['id'],b['id'])
            if best is None or rank<best[0]: best=(rank,da,db,keys,a['id'],b['id'])
    if best is None: return dict(M002A='UNKNOWN',M002B='UNKNOWN',evidence=None)
    _,a,b,keys,aid,bid=best
    gap=abs(a-b)/max(a,b) if max(a,b)>0 else 0
    choice='UNKNOWN' if a==b else learn.KINDS[int(b<a)]
    return dict(M002A=choice,M002B=choice if gap>=MARGIN else 'UNKNOWN',evidence=dict(entry_distance=a,exit_distance=b,shared_keys=keys,entry_label=aid,exit_label=bid,relative_gap=gap))

def scan(features,examples):
    out=[]; day=None; model=None
    for r in sorted(features,key=lambda r:(r['candle_time'],r['symbol'],r['candle_index'])):
        d=r['candle_time'][:10]
        if d!=day:
            day=d; model=learn.fit([e for e in examples if e['day']<day])
        out.append(dict(symbol=r['symbol'],candle_index=r['candle_index'],candle_time=r['candle_time'],training_examples=len(model['examples']),**compare(model,r)))
    return out

def self_test():
    keys=learn.KEYS
    def ex(i,kind,val): return dict(id=str(i),kind=kind,day=f'2026-06-{i:02d}',vector={k:val for k in keys})
    a,b=ex(1,learn.KINDS[0],0),ex(2,learn.KINDS[1],2)
    m=learn.fit([a,b]); r={k:0 for k in keys}
    assert compare(m,r)['M002B']==learn.KINDS[0]
    assert compare(m,{k:1 for k in keys})['M002A']=='UNKNOWN'
    assert compare(m,{k:1.01 for k in keys})['M002B']=='UNKNOWN'
    assert compare(m,{k:None for k in keys})['evidence'] is None
    b['vector'][keys[0]]=None
    assert keys[0] not in compare(learn.fit([a,b]),r)['evidence']['shared_keys']
    f=[dict(r,symbol='TEST',candle_index=i,candle_time=f'2026-06-{i:02d}T10:00:00') for i in range(1,5)]
    full=scan(f,[a,b]); assert full[1]['M002A']=='UNKNOWN' and full[2]['M002A']==learn.KINDS[0]
    for n in range(1,5): assert scan(f[:n],[a,b])==full[:n]
    print('SELF TEST PASS: common features, ties, uncertainty, missing evidence, chronology, 4 prefixes')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); p.add_argument('--dataset',type=Path); p.add_argument('--baseline',type=Path); p.add_argument('--out',type=Path); a=p.parse_args()
    if a.self_test: self_test(); return
    learn.require(all(x is not None for x in (a.dataset,a.baseline,a.out)),'Specify dataset, baseline and out'); learn.require(not a.out.exists(),'Output exists')
    inputs={}; hashes={}
    for k in base.PINS: inputs[k],hashes[k]=learn.read(a.dataset/f'{k}.json')
    learn.require(hashes==base.PINS,'Dataset mismatch')
    f,t=inputs['features'],inputs['targets']; m,_,_=learn.run(f,t)
    old=base.scan(f,m['examples']); saved,bh=learn.read(a.baseline/'recognition.json'); learn.require(old==saved,'Baseline parity failure')
    oldaudit=base.audit(old,t); sa,ah=learn.read(a.baseline/'teaching_audit.json'); learn.require(oldaudit==sa,'Baseline audit mismatch')
    rows=scan(f,m['examples']); idx={(r['symbol'],r['candle_index']):r for r in rows}; audit=[]
    counts={k:Counter() for k in ('M001','M002A','M002B')}; by_kind={k:{j:Counter() for j in learn.KINDS} for k in counts}
    for r in oldaudit:
        new=idx[r['symbol'],r['candle_index']]; choices=dict(M001=r['relative_preference'],M002A=new['M002A'],M002B=new['M002B']); results={}
        for k,v in choices.items():
            status='NOT_EVALUATED' if not r['eligible'] else 'UNKNOWN' if v=='UNKNOWN' else 'AGREES' if v==r['target'] else 'DISAGREES'
            counts[k][status]+=1; by_kind[k][r['target']][status]+=1; results[k]=status
        audit.append(dict(baseline=r,comparison=new,results=results))
    learn.require(dict(counts['M001'])==dict(UNKNOWN=6,NOT_EVALUATED=3,AGREES=8,DISAGREES=9),'Unexpected baseline counts')
    summary=dict(experiment='ACADEMY-005C',research_only=True,observations=len(rows),margin=MARGIN,min_shared=learn.MIN_SHARED,target_results=counts,by_kind=by_kind,preferences={k:Counter(r[k] for r in rows) for k in ('M002A','M002B')},input_sha256=hashes,baseline_sha256=bh,baseline_audit_sha256=ah,decision_policy='DEVELOPMENT_ONLY_NO_TRADING_SIGNALS')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'results'; stage.mkdir()
        for name,obj in [('recognition',rows),('teaching_audit',audit),('summary',summary)]: (stage/f'{name}.json').write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        learn.require(not a.out.exists(),'Output appeared'); os.rename(stage,a.out)
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
