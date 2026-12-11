#!/usr/bin/env python3
"""ACADEMY-005D: causal trajectory enrichment, research only."""
import argparse, hashlib, json, math, tempfile, shutil
from pathlib import Path
from collections import Counter
from datetime import datetime, timedelta
import aimn_academy003_learning_dataset as base

PINS = {
'aimn_exp40cl1_continuous_market_memory':'893b6dc85eda8a7d498cc2b6dc3af5d567d0329c8c26158833a54ca2a2108f81',
'aimn_exp40cl2_structural_memory':'5264d0e8b216b2cfb278e6aa47018f5c646c521c0d17aa81d6dcc3aecc84530e',
'aimn_exp40cl3_trajectory_memory':'ed14e6a5bf55b335740158ef7676ca1631f10e76293466a9331d4fec5512a952',
'aimn_exp40cl3_trajectory_hierarchy':'7dcef87bc054181b119b9f6b26200a36718100f3d0d08cd0cdebce84e4561988',
'aimn_exp40cl3_deterioration_memory':'8cfe0aa289e6d2de7bcd1328a65c1cce72f4982b255b14a929130daf48ff9708'}
INPUTS={'features':'99fc9360fb702a719981d3192f3e83f8ce8d9b1ddb40ab9f81f44e6b67001d2b','targets':'bf10fef53139973e47fd281b0ea94c2f28fcbb3283a06a8b26c3f1cbbf941328','summary':'bef8da3d01eed25c1bf685fb5cdfab83e7b7ab2e8fbe0a831e603ba5419bab9e'}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def engines():
    import importlib
    root=Path(__file__).resolve().parent
    modules=[]
    for name,pin in PINS.items():
        path=root/(name+'.py')
        require(hashlib.sha256(path.read_bytes()).hexdigest()==pin,'Engine hash mismatch: '+name)
        m=importlib.import_module(name)
        require(Path(m.__file__).resolve()==path,'Unexpected import path')
        modules.append(m)
    return modules

def warning(rows, side):
    opposite={'LONG':'SHORT','SHORT':'LONG'}[side]
    active=None; prev=None; output=[]
    for r in rows:
        if r['new_session']: active=None; prev=None
        local,mid,broad=(r[f'scale_{s}_direction'] for s in ('025','050','100'))
        state='INACTIVE'; age=None; maximum=None
        if active is not None:
            active['age']+=1
            if mid==side: active['maximum']=max(active['maximum'],r['scale_050_opposing_pct'])
            recovered=local==side; escalated=mid==opposite
            state='SIMULTANEOUS' if recovered and escalated else 'LOCAL_RECOVERY' if recovered else 'BROADER_ESCALATION' if escalated else 'DETERIORATING'
            age=active['age']; maximum=active['maximum']
            if state!='DETERIORATING': active=None
        elif prev==side and local==opposite and mid==broad==side:
            age=1; maximum=r['scale_050_opposing_pct']; active=dict(age=age,maximum=maximum); state='WARNING_STARTED'
        output.append(dict(state=state,age=age,max_opposing_pct=maximum)); prev=local
    return output

def enrich(rows,symbol,mods):
    stamps=base.validate(rows)
    a,b,c,h,d=mods
    local,_=c.observe(b.observe(a.observe(rows)))
    hierarchy,_=h.observe(local)
    original,_,_=d.observe(hierarchy)
    longs=warning(hierarchy,'LONG'); shorts=warning(hierarchy,'SHORT')
    result=[]; prev=None
    for i,r in enumerate(hierarchy):
        require(r['candle_index']==i and r['candle_time']==stamps[i].isoformat(),'CL alignment')
        require(longs[i]['state']==original[i]['deterioration_state'],'LONG warning parity')
        memory=original[i]['deterioration_memory']
        if memory is not None:
            require(longs[i]['age']==memory['observations'] and longs[i]['max_opposing_pct']==memory['max_middle_drawdown'],'LONG memory parity')
        f=base.features(rows,stamps,i,symbol)
        for k in ('session_bar','drawdown_from_high_pct','recovery_from_low_pct','session_close_return_pct','up_streak','down_streak','flat_streak','session_directional_efficiency','recovery_of_b_pct','c_to_a_magnitude_ratio','c_to_b_velocity_ratio','local_erasure','local_structure','previous_local_structure','above_latest_peak','below_latest_trough'):
            f['cl_'+k]=r[k]
        for leg in 'abc':
            for k in ('direction','bars','magnitude_pct'): f['cl_'+leg+'_'+k]=r[leg+'_'+k]
        for s in ('025','050','100'):
            p='scale_'+s+'_'; direction=r[p+'direction']; origin=r[p+'origin']; extreme=r[p+'extreme']
            f['cl_'+p+'direction']=direction
            f['cl_'+p+'previous_direction']=None if r['new_session'] else prev[p+'direction']
            f['cl_'+p+'opposing_pct']=r[p+'opposing_pct']
            f['cl_'+p+'signed_excursion_pct']=None if origin is None else 100*(extreme/origin-1)
            f['cl_'+p+'age_bars']=None if r[p+'recognized_at'] is None else (datetime.fromisoformat(r['available_time'])-datetime.fromisoformat(r[p+'recognized_at'])).total_seconds()/300
        for side,w in [('long',longs[i]),('short',shorts[i])]:
            for k,v in w.items(): f['cl_'+side+'_warning_'+k]=v
        result.append(f); prev=r
    return result

def self_test(mods):
    prices=[100,100.4,100.8,101.2,100.9,101.2,100.8,100.4,99.9,100.2,99.8,100.3,100.8,101.2]
    rows=[dict(timestamp=(datetime(2026,6,4,9,30)+timedelta(minutes=5*i)).isoformat(),open=p,high=p+.01,low=p-.01,close=p,volume=10) for i,p in enumerate(prices)]
    rows+= [dict(rows[0],timestamp='2026-06-05T09:30:00')]
    full=enrich(rows,'TEST',mods)
    for n in range(1,len(rows)+1): require(enrich(rows[:n],'TEST',mods)==full[:n],'Prefix failure')
    require(full[-1]['cl_short_warning_state']=='INACTIVE' and full[-1]['cl_scale_025_direction']=='UNKNOWN','Reset failure')
    require(any(f['cl_long_warning_state']=='WARNING_STARTED' for f in full),'Missing LONG test warning')
    require(any(f['cl_short_warning_state']=='WARNING_STARTED' for f in full),'Missing SHORT test warning')
    print('SELF TEST PASS: 15 prefixes, both warning directions, LONG parity, session reset and alignment')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); p.add_argument('--dataset',type=Path); p.add_argument('--out',type=Path); args=p.parse_args(); mods=engines()
    if args.self_test: self_test(mods); return
    require(args.dataset and args.out,'Specify dataset and out'); require(not args.out.exists(),'Output exists')
    objects={}
    for name,pin in INPUTS.items():
        objects[name],digest=base.load(args.dataset/(name+'.json')); require(digest==pin,'Dataset hash mismatch: '+name)
    old=objects['features']; targets=objects['targets']; summary=objects['summary']; all_rows=[]; counts={}; root=Path(__file__).resolve().parent
    for sym in ('NVDA','AAPL'):
        rows,digest=base.load(root/'kiss'/'visual_research'/f'aimn_{sym.lower()}_candles.json'); require(digest==summary['source_sha256'][sym],'Candle source hash mismatch')
        enriched=enrich(rows,sym,mods); require(len(enriched)==4680,'Unexpected count')
        original=[f for f in old if f['symbol']==sym]; require(len(original)==len(enriched),'Baseline count mismatch')
        for a,b in zip(original,enriched): require(a=={k:b[k] for k in a},'Baseline feature mismatch')
        for n in (1,2,5,12,30,77,78,79,156,500,1000,2340,4679): require(enrich(rows[:n],sym,mods)==enriched[:n],'Historical prefix failure')
        counts[sym]={side:dict(Counter(f['cl_'+side+'_warning_state'] for f in enriched)) for side in ('long','short')}; all_rows.extend(enriched)
    require(len(all_rows)==9360 and len(targets)==26,'Accounting mismatch')
    report=dict(experiment='ACADEMY-005D',research_only=True,observations=len(all_rows),targets=len(targets),eligible=sum(t['eligible_for_future_review'] for t in targets),new_features=len(all_rows[0])-len(old[0]),warning_states=counts,historical_prefix_checks=26,baseline_feature_parity=True,engine_sha256=PINS,input_sha256=INPUTS,source_sha256=summary['source_sha256'],timestamp_policy=summary['timestamp_policy'],unlabeled_policy='UNKNOWN_NOT_NEGATIVE',model_trained=False)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        stage=Path(tmp)/'dataset'; stage.mkdir()
        for name,obj in [('features',all_rows),('summary',report)]: (stage/(name+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        shutil.copyfile(args.dataset/'targets.json',stage/'targets.json')
        require(not args.out.exists(),'Output exists'); stage.rename(args.out)
    print(json.dumps(report,indent=2))
if __name__=='__main__': main()
