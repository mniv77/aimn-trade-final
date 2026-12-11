#!/usr/bin/env python3
"""ACADEMY-004: positive-example similarity learning, research only."""
import argparse, hashlib, json, math, statistics, tempfile, os
from pathlib import Path
from datetime import datetime

KEYS = ['body_pct','range_pct'] + [f'w{m}_{k}' for m in (5,15,30,60) for k in ('return_pct','efficiency','drawdown_pct','recovery_pct')]
KINDS = ('ENTER_SHORT','EXIT_SHORT')
MIN_SHARED = 6

def require(ok,msg):
    if not ok: raise ValueError(msg)

def read(p):
    b=p.read_bytes(); return json.loads(b),hashlib.sha256(b).hexdigest()

def vector(row):
    v={k:row[k] for k in KEYS}
    require(all(x is None or (type(x) in (int,float) and math.isfinite(x)) for x in v.values()),'Invalid feature')
    return v

def fit(examples):
    scales={}
    for k in KEYS:
        a=[e['vector'][k] for e in examples if e['vector'][k] is not None]
        if len(a)>=2:
            s=statistics.pstdev(a)
            if s>1e-9: scales[k]=s
    return dict(scales=scales,examples=examples)

def predict(model,row):
    v=vector(row); result={}
    for kind in KINDS:
        distances=[]
        for e in model['examples']:
            if e['kind']!=kind: continue
            keys=[k for k in model['scales'] if v[k] is not None and e['vector'][k] is not None]
            if len(keys)<MIN_SHARED: continue
            d=math.sqrt(sum(((v[k]-e['vector'][k])/model['scales'][k])**2 for k in keys)/len(keys))
            distances.append((d,e['id'],len(keys)))
        distances.sort()
        result[kind]=dict(distance=distances[0][0],nearest_label=distances[0][1],shared_features=distances[0][2]) if distances else None
    return result

def run(features,targets):
    index={}
    for r in features:
        key=(r['symbol'],r['candle_index']); require(key not in index,'Duplicate feature'); index[key]=r
        vector(r)
    examples=[]; seen=set(); points=set(); excluded=0
    for t in targets:
        l=t['label']; key=(t['symbol'],t['candle_index']); r=index[key]
        require(l['id'] not in seen and key not in points,'Duplicate target'); seen.add(l['id']); points.add(key)
        require(l['symbol']==key[0] and l['kind'] in KINDS and l['source']=='HUMAN_HINDSIGHT' and l['direction']=='SHORT','Invalid target')
        require(datetime.fromisoformat(l['market_timestamp'])==datetime.fromisoformat(r['candle_time']),'Target time mismatch')
        if t['review_flag'] is not None or not t['eligible_for_future_review']: excluded+=1; continue
        examples.append(dict(id=l['id'],symbol=key[0],candle_index=key[1],day=r['candle_time'][:10],kind=l['kind'],vector=vector(r)))
    model=fit(examples)
    # Strict chronological diagnostic: no same-day or future teaching examples.
    audit=[]
    for e in sorted(examples,key=lambda x:(x['day'],x['symbol'],x['candle_index'])):
        earlier=[x for x in examples if x['day']<e['day']]
        scores=predict(fit(earlier),index[(e['symbol'],e['candle_index'])])
        audit.append(dict(label_id=e['id'],symbol=e['symbol'],candle_index=e['candle_index'],day=e['day'],target=e['kind'],training_examples=len(earlier),scores=scores))
    summary=dict(experiment='ACADEMY-004',research_only=True,model_trained=True,training_examples=len(examples),excluded=excluded,entry_examples=sum(e['kind']==KINDS[0] for e in examples),exit_examples=sum(e['kind']==KINDS[1] for e in examples),learned_scales=len(model['scales']),chronological_diagnostics=len(audit),both_scores_available=sum(all(a['scores'][k] is not None for k in KINDS) for a in audit),unlabeled_policy='UNKNOWN_NOT_NEGATIVE',decision_policy='NO_TRADING_SIGNALS_UNCALIBRATED_DISTANCE',confidence_calibrated=False)
    return model,audit,summary

def self_test():
    def row(i): return dict(symbol='TEST',candle_index=i,candle_time=f'2026-06-{i:02d}T10:00:00',**{k:float(i) for k in KEYS})
    f=[row(i) for i in range(1,7)]
    t=[dict(symbol='TEST',candle_index=i,review_flag='FLAG' if i==6 else None,eligible_for_future_review=i!=6,label=dict(id=str(i),symbol='TEST',kind=KINDS[i%2],source='HUMAN_HINDSIGHT',direction='SHORT',market_timestamp=row(i)['candle_time'])) for i in range(1,7)]
    m,a,s=run(f,t)
    assert s['training_examples']==5 and s['excluded']==1
    assert a[0]['training_examples']==0 and all(x is None for x in a[0]['scores'].values())
    assert a[-1]['training_examples']==4
    assert predict(m,f[0])[KINDS[1]]['distance']==0
    assert all(x is None for x in predict(m,{k:None for k in KEYS}).values())
    assert run(f[:4],t[:4])[1]==a[:4]
    assert all(e['id']!='6' for e in m['examples'])
    print('SELF TEST PASS: exclusion, exact match, missing evidence, chronology and prefix invariance')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); p.add_argument('--dataset',type=Path); p.add_argument('--out',type=Path); a=p.parse_args()
    if a.self_test: self_test(); return
    require(a.dataset is not None and a.out is not None,'Specify --dataset and --out'); require(not a.out.exists(),'Output exists')
    f,fh=read(a.dataset/'features.json'); t,th=read(a.dataset/'targets.json'); s,sh=read(a.dataset/'summary.json')
    require(s['experiment']=='ACADEMY-003' and s['research_only'] is True and s['features']==len(f) and s['targets']==len(t),'Dataset summary mismatch')
    m,audit,summary=run(f,t); summary['input_sha256']=dict(features=fh,targets=th,summary=sh)
    m.update(schema='aimn_academy_similarity_v1',feature_keys=KEYS,min_shared=MIN_SHARED,research_only=True,input_sha256=summary['input_sha256'])
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'model'; stage.mkdir()
        for name,obj in [('model',m),('chronological_diagnostics',audit),('summary',summary)]: (stage/f'{name}.json').write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        require(not a.out.exists(),'Output appeared'); os.rename(stage,a.out)
    print(json.dumps(summary,indent=2))

if __name__=='__main__': main()
