#!/usr/bin/env python3
"""M003 development-only chronological, group-balanced similarity learning."""
import argparse, math, statistics, json, os, tempfile
from collections import Counter
from pathlib import Path
import aimn_academy004_similarity_learning as learn
import aimn_academy005_autonomous_recognition as base
import aimn_academy005c_comparable_recognition as comp

CATEGORICAL={'cl_local_structure','cl_previous_local_structure','cl_local_erasure','cl_above_latest_peak','cl_below_latest_trough'} | {f'cl_{l}_direction' for l in 'abc'} | {f'cl_scale_{s}_{k}' for s in ('025','050','100') for k in ('direction','previous_direction')} | {f'cl_{s}_warning_state' for s in ('long','short')}

def value(r,k):
    v=r[k]
    if v is None or (k in CATEGORICAL and v=='UNKNOWN'): return None
    if k in CATEGORICAL:
        learn.require(type(v) in (str,bool),'Invalid category '+k); return v
    learn.require(type(v) in (int,float) and math.isfinite(v),'Invalid numeric '+k); return v

def fit(examples,keys):
    scales={}
    for k in keys:
        vals=[e['vector'][k] for e in examples if e['vector'][k] is not None]
        if len(vals)<2: continue
        if k in CATEGORICAL:
            if len(set(vals))>1: scales[k]=1.0
        else:
            s=statistics.pstdev(vals)
            if s>1e-9: scales[k]=s
    return scales

def compare(v,examples,scales):
    best=None
    for a in examples:
        if a['kind']!=learn.KINDS[0]: continue
        for b in examples:
            if b['kind']!=learn.KINDS[1]: continue
            shared=[k for k in scales if all(x[k] is not None for x in (v,a['vector'],b['vector']))]
            p=[k for k in shared if k in learn.KEYS]; q=[k for k in shared if k not in learn.KEYS]
            if len(p)<6 or len(q)<6: continue
            def distance(e):
                def group(ks): return sum(float(v[k]!=e['vector'][k]) if k in CATEGORICAL else ((v[k]-e['vector'][k])/scales[k])**2 for k in ks)/len(ks)
                return math.sqrt(.5*group(p)+.5*group(q))
            da,db=distance(a),distance(b); rank=(da+db,-len(shared),a['id'],b['id'])
            if best is None or rank<best[0]: best=(rank,da,db,p,q,a['id'],b['id'])
    if best is None: return 'UNKNOWN',None
    _,a,b,p,q,aid,bid=best; gap=abs(a-b)/max(a,b) if max(a,b) else 0
    return (learn.KINDS[int(b<a)] if a!=b and gap>=comp.MARGIN else 'UNKNOWN'),dict(entry_distance=a,exit_distance=b,price_keys=p,structural_keys=q,entry_label=aid,exit_label=bid,relative_gap=gap)

def scan(rows,examples,keys):
    out=[]; day=None
    for r in sorted(rows,key=lambda r:(r['candle_time'],r['symbol'],r['candle_index'])):
        d=r['candle_time'][:10]
        if d!=day:
            day=d; earlier=[e for e in examples if e['day']<day]; scales=fit(earlier,keys)
        choice,evidence=compare({k:value(r,k) for k in keys},earlier,scales)
        out.append(dict(symbol=r['symbol'],candle_index=r['candle_index'],candle_time=r['candle_time'],training_examples=len(earlier),M003=choice,evidence=evidence))
    return out

def self_test():
    keys=learn.KEYS+[f'cl_test_{i}' for i in range(6)]+['cl_local_structure']
    def row(i,x): return dict(symbol='TEST',candle_index=i,candle_time=f'2026-06-{i:02d}T10:00:00',**{k:('UP' if x==0 else 'DOWN') if k in CATEGORICAL else x for k in keys})
    rows=[row(1,0),row(2,2),row(3,0),row(4,2)]
    examples=[dict(id=str(i),day=r['candle_time'][:10],kind=learn.KINDS[i],vector={k:value(r,k) for k in keys}) for i,r in enumerate(rows[:2])]
    full=scan(rows,examples,keys)
    assert [r['M003'] for r in full]==['UNKNOWN','UNKNOWN',*learn.KINDS]
    for n in range(1,5): assert scan(rows[:n],examples,keys)==full[:n]
    v={k:value(rows[2],k) for k in keys}; scales=fit(examples,keys)
    for k in keys[18:]: v[k]=None
    assert compare(v,examples,scales)==('UNKNOWN',None)
    assert value({'cl_local_structure':'UNKNOWN'},'cl_local_structure') is None
    print('SELF TEST PASS: chronology, 4 prefixes, both classes, categorical evidence, missing structural evidence')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('dataset','original','comparison','out'): p.add_argument('--'+k,type=Path)
    p.add_argument('--self-test',action='store_true'); a=p.parse_args()
    if a.self_test: self_test(); return
    learn.require(all((a.dataset,a.original,a.comparison,a.out)) and not a.out.exists(),'Specify paths; output must not exist')
    old={}; hashes={}; new={}; nh={}
    for k in base.PINS:
        old[k],hashes[k]=learn.read(a.original/(k+'.json')); new[k],nh[k]=learn.read(a.dataset/(k+'.json'))
    learn.require(hashes==base.PINS and nh['targets']==hashes['targets'],'Original dataset or targets mismatch')
    f,t=new['features'],new['targets']; s=new['summary']; learn.require(s['experiment']=='ACADEMY-005D' and s['baseline_feature_parity'] is True and s['input_sha256']==hashes and len(f)==9360 and len(t)==26,'Dataset mismatch')
    idx={(r['symbol'],r['candle_index']):r for r in f}; learn.require(len(idx)==9360,'Duplicate observations')
    extra=sorted(set(f[0])-set(old['features'][0])); learn.require(len(extra)==46 and all(k.startswith('cl_') for k in extra),'Structural schema mismatch')
    for r in old['features']:
        n=idx[r['symbol'],r['candle_index']]; learn.require(set(n)==set(r)|set(extra) and all(n[k]==v for k,v in r.items()),'Baseline feature mismatch')
    keys=learn.KEYS+extra
    for r in f:
        for k in keys: value(r,k)
    m,_,_=learn.run(old['features'],t); examples=[dict(e,vector={k:value(idx[e['symbol'],e['candle_index']],k) for k in keys}) for e in m['examples']]
    learn.require(len(examples)==23,'Eligible count mismatch')
    prior,ph=learn.read(a.comparison/'recognition.json'); prior_audit,ah=learn.read(a.comparison/'teaching_audit.json')
    learn.require(prior==comp.scan(old['features'],m['examples']),'M002 replay mismatch')
    rows=scan(f,examples,keys); ri={(r['symbol'],r['candle_index']):r for r in rows}; audit=[]; counts={k:Counter() for k in ('M001','M002A','M002B','M003')}; by_kind={k:{j:Counter() for j in learn.KINDS} for k in counts}
    baseline=base.audit(base.scan(old['features'],m['examples']),t); learn.require([r['baseline'] for r in prior_audit]==baseline,'M001 audit mismatch')
    pi={(r['symbol'],r['candle_index']):r for r in prior}
    for b in baseline:
        key=b['symbol'],b['candle_index']; r=ri[key]; choices={'M001':b['relative_preference'],'M002A':pi[key]['M002A'],'M002B':pi[key]['M002B'],'M003':r['M003']}; statuses={k:'NOT_EVALUATED' if not b['eligible'] else 'UNKNOWN' if v=='UNKNOWN' else 'AGREES' if v==b['target'] else 'DISAGREES' for k,v in choices.items()}
        for k,v in statuses.items(): counts[k][v]+=1; by_kind[k][b['target']][v]+=1
        audit.append(dict(target=b['target'],label_id=b['label_id'],recognition=r,choices=choices,results=statuses))
    summary=dict(experiment='ACADEMY-005D4',research_only=True,observations=len(rows),training_examples=len(examples),feature_groups=[18,46],group_weights=[.5,.5],minimum_shared_per_group=6,margin=comp.MARGIN,target_results=counts,by_kind=by_kind,preferences=Counter(r['M003'] for r in rows),input_sha256=nh,original_sha256=hashes,comparison_sha256=ph,comparison_audit_sha256=ah,training_policy='EARLIER_MARKET_DATES_ONLY_RETROSPECTIVE_LABELS',unlabeled_policy='UNKNOWN_NOT_NEGATIVE',decision_policy='DEVELOPMENT_ONLY_NO_TRADING_SIGNALS')
    model=dict(examples=examples,scales=fit(examples,keys),keys=keys,categorical=sorted(CATEGORICAL),group_weights=[.5,.5],research_only=True)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'results'; stage.mkdir()
        for name,obj in [('model',model),('recognition',rows),('teaching_audit',audit),('summary',summary)]: (stage/(name+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        learn.require(not a.out.exists(),'Output appeared'); os.rename(stage,a.out)
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
