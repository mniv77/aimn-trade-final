#!/usr/bin/env python3
"""ACADEMY-005: chronological similarity scan, not a trading policy."""
import argparse, json, os, tempfile
from pathlib import Path
from collections import Counter
from datetime import datetime
import aimn_academy004_similarity_learning as learn

PINS = dict(features='99fc9360fb702a719981d3192f3e83f8ce8d9b1ddb40ab9f81f44e6b67001d2b', targets='bf10fef53139973e47fd281b0ea94c2f28fcbb3283a06a8b26c3f1cbbf941328', summary='bef8da3d01eed25c1bf685fb5cdfab83e7b7ab2e8fbe0a831e603ba5419bab9e')
require=learn.require

def scan(features, examples):
    result=[]; day=None; model=None; seen=set()
    for r in sorted(features,key=lambda r:(r['candle_time'],r['symbol'],r['candle_index'])):
        key=(r['symbol'],r['candle_index']); require(key not in seen,'Duplicate observation'); seen.add(key)
        d=datetime.fromisoformat(r['candle_time']).date().isoformat()
        if d!=day:
            day=d; model=learn.fit([e for e in examples if e['day']<day])
        scores=learn.predict(model,r)
        a,b=(scores[k] for k in learn.KINDS)
        preference='UNKNOWN' if a is None or b is None or a['distance']==b['distance'] else learn.KINDS[int(b['distance']<a['distance'])]
        result.append(dict(symbol=key[0],candle_index=key[1],candle_time=r['candle_time'],training_examples=len(model['examples']),scores=scores,relative_preference=preference))
    return result

def audit(rows, targets):
    index={(r['symbol'],r['candle_index']):r for r in rows}; result=[]
    for t in targets:
        r=index[t['symbol'],t['candle_index']]; kind=t['label']['kind']; eligible=t['review_flag'] is None and t['eligible_for_future_review']
        result.append(dict(**r,label_id=t['label']['id'],target=kind,eligible=eligible,review_flag=t['review_flag'],comparison=('NOT_EVALUATED' if not eligible else 'UNKNOWN' if r['relative_preference']=='UNKNOWN' else 'AGREES' if r['relative_preference']==kind else 'DISAGREES')))
    return result

def self_test():
    f=[dict(symbol='TEST',candle_index=i,candle_time=f'2026-06-{i:02d}T10:00:00',**{k:float(i) for k in learn.KEYS}) for i in range(1,8)]
    e=[dict(id=str(i),symbol='TEST',candle_index=i,day=r['candle_time'][:10],kind=learn.KINDS[i%2],vector=learn.vector(r)) for i,r in enumerate(f,1)]
    rows=scan(f,e)
    for n in range(1,8):
        assert scan(f[:n],e[:n])==rows[:n]
    assert rows[0]['relative_preference']=='UNKNOWN'
    assert all(r['training_examples']==i for i,r in enumerate(rows))
    assert rows[2]['scores'][learn.KINDS[0]]['nearest_label']=='2'
    assert rows[2]['scores'][learn.KINDS[1]]['nearest_label']=='1'
    assert scan(f,e+[dict(e[-1],id='same',day='2026-06-07')])==rows
    assert scan(f,[dict(e[0],vector={k:None for k in learn.KEYS})])[-1]['relative_preference']=='UNKNOWN'
    t=dict(symbol='TEST',candle_index=3,label=dict(id='3',kind=learn.KINDS[1]),review_flag='FLAG',eligible_for_future_review=False)
    assert audit(rows,[t])[0]['comparison']=='NOT_EVALUATED'
    print('SELF TEST PASS: 7 prefixes, same-day exclusion, nearest references, missing evidence and flagged audit')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); p.add_argument('--dataset',type=Path); p.add_argument('--model-dir',type=Path); p.add_argument('--out',type=Path); a=p.parse_args()
    if a.self_test: self_test(); return
    require(all(x is not None for x in (a.dataset,a.model_dir,a.out)),'Specify dataset, model-dir and out'); require(not a.out.exists(),'Output exists')
    inputs={}; hashes={}
    for k in PINS: inputs[k],hashes[k]=learn.read(a.dataset/f'{k}.json')
    require(hashes==PINS,'Dataset differs from verified ACADEMY-003')
    f,t=inputs['features'],inputs['targets']; m,diag,s=learn.run(f,t)
    saved,mh=learn.read(a.model_dir/'model.json'); old,dh=learn.read(a.model_dir/'chronological_diagnostics.json')
    require(saved['input_sha256']==hashes and saved['examples']==m['examples'] and saved['scales']==m['scales'] and saved['feature_keys']==learn.KEYS and saved['min_shared']==learn.MIN_SHARED,'Model mismatch')
    require(old==diag,'Diagnostic mismatch')
    rows=scan(f,m['examples']); report=audit(rows,t); idx={(r['symbol'],r['candle_index']):r for r in rows}
    for d in diag:
        r=idx[d['symbol'],d['candle_index']]; require(r['scores']==d['scores'] and r['training_examples']==d['training_examples'],'Replay parity failure')
    summary=dict(experiment='ACADEMY-005',research_only=True,observations=len(rows),training_examples=len(m['examples']),eligible_target_parity=len(diag),target_audit=dict(Counter(r['comparison'] for r in report)),relative_preferences=dict(Counter(r['relative_preference'] for r in rows)),both_scores_available=sum(all(v is not None for v in r['scores'].values()) for r in rows),unlabeled_policy='UNKNOWN_NOT_NEGATIVE',training_policy='EARLIER_MARKET_DATES_ONLY_RETROSPECTIVE_LABELS',decision_policy='RELATIVE_SIMILARITY_NOT_TRADING_SIGNAL',input_sha256=hashes,model_sha256=mh,diagnostics_sha256=dh)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'recognition'; stage.mkdir()
        for name,obj in [('recognition',rows),('teaching_audit',report),('summary',summary)]: (stage/f'{name}.json').write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        require(not a.out.exists(),'Output appeared'); os.rename(stage,a.out)
    print(json.dumps(summary,indent=2))

if __name__=='__main__': main()
