# aimn_academy006b_causal_dataset.py
#!/usr/bin/env python3
"""Research-only causal episode dataset; no model fitting or trading signals."""
import argparse, hashlib, json, os, tempfile
from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter

PINS = {'features.json':'3fad6dbd2fc5d6d9f7045899035e4909cc511ceeeeaa74906cdc8af444e838ec', 'episodes.json':'375ebc5210f53d5f1d55c3dd829a28e11f020dd3224455eb1a68f134225a49bd', 'summary.json':'e6411f93467e80bc857ee755c0679f01ed4af50d76ccf877b7c23fea10b61147'}
META = {'symbol','candle_index','candle_time','available_time_provisional'}
TERMINAL = {'LOCAL_RECOVERY','BROADER_ESCALATION'}
ACTIVE = {'WARNING_STARTED','DETERIORATING'}

def require(ok, message):
    if not ok: raise ValueError(message)

def read(path):
    raw=path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==PINS[path.name], 'Hash mismatch: '+str(path))
    return json.loads(raw)

def build(rows, episodes):
    idx={(r['symbol'],r['candle_index']):r for r in rows}
    require(len(idx)==len(rows),'Duplicate candle')
    keys=sorted(set(rows[0])-META)
    for r in rows:
        require(set(r)==set(keys)|META,'Schema mismatch')
        require(datetime.fromisoformat(r['available_time_provisional'])==datetime.fromisoformat(r['candle_time'])+timedelta(minutes=5),'Availability mismatch')
    samples=[]; targets=[]; availability=[]; seen=set(); covered=set()
    for e in episodes:
        eid=e['episode_id']; sym=e['symbol']; side=e['direction']; obs=e['observations']; outcome=e['outcome']
        require(side in ('LONG','SHORT') and obs and eid not in seen,'Invalid episode'); seen.add(eid)
        require(eid==f"{sym}:{side.lower()}:{obs[0]['candle_index']}",'Episode identity')
        require(e['start_time']==obs[0]['candle_time'] and e['last_observed_time']==obs[-1]['candle_time'],'Episode bounds')
        require(outcome in TERMINAL|{'UNRESOLVED_SESSION_END','UNRESOLVED_DATA_END'},'Unknown outcome')
        prefix='cl_'+side.lower()+'_warning_'; last=None
        for i,o in enumerate(obs):
            r=idx[sym,o['candle_index']]; state=o['state']; t=r['available_time_provisional']
            require(r['candle_time']==o['candle_time'] and o['age']==i+1,'Observation alignment')
            require(all(r[prefix+k]==o[k] for k in ('state','age','max_opposing_pct')),'Warning mismatch')
            require(o['candle_time'][:10]==e['start_time'][:10],'Cross-session episode')
            if last is not None: require(o['candle_index']==last+1,'Episode discontinuity')
            last=o['candle_index']; key=(sym,side,last)
            require(key not in covered,'Repeated episode observation'); covered.add(key)
            expected='WARNING_STARTED' if i==0 else outcome if i==len(obs)-1 and outcome in TERMINAL else 'DETERIORATING'
            require(state==expected,'Invalid state sequence')
            if state in ACTIVE:
                samples.append(dict(episode_id=eid,symbol=sym,direction=side,candle_index=last,candle_time=o['candle_time'],available_time_provisional=t,features={k:r[k] for k in keys}))
        resolved=outcome in TERMINAL
        require(not resolved or obs[-1]['state']==outcome,'Missing terminal')
        if outcome=='UNRESOLVED_SESSION_END': require(r['cl_session_bar']==77,'Unexpected session censoring')
        targets.append(dict(episode_id=eid,outcome=outcome,eligible_for_supervised_learning=resolved))
        availability.append(dict(episode_id=eid,outcome_available_time_provisional=t if resolved else None,last_observation_available_time_provisional=t))
    expected={(r['symbol'],s,r['candle_index']) for r in rows for s in ('LONG','SHORT') if r['cl_'+s.lower()+'_warning_state']!='INACTIVE'}
    require(covered==expected,'Episode coverage mismatch')
    samples.sort(key=lambda s:(s['available_time_provisional'],s['episode_id']))
    return samples,targets,availability,keys

def self_test():
    rows=[]
    for i,state in enumerate(['WARNING_STARTED','DETERIORATING','BROADER_ESCALATION','WARNING_STARTED']):
        t=datetime(2026,6,4,15,40)+timedelta(minutes=5*i)
        rows.append(dict(symbol='TEST',candle_index=i+1,candle_time=t.isoformat(),available_time_provisional=(t+timedelta(minutes=5)).isoformat(),cl_session_bar=74+i,cl_long_warning_state=state,cl_long_warning_age=i+1 if i<3 else 1,cl_long_warning_max_opposing_pct=.3,cl_short_warning_state='INACTIVE',cl_short_warning_age=None,cl_short_warning_max_opposing_pct=None))
    def ep(rs,outcome):
        return dict(episode_id=f"TEST:long:{rs[0]['candle_index']}",symbol='TEST',direction='LONG',start_time=rs[0]['candle_time'],last_observed_time=rs[-1]['candle_time'],outcome=outcome,observations=[dict(candle_index=r['candle_index'],candle_time=r['candle_time'],state=r['cl_long_warning_state'],age=r['cl_long_warning_age'],max_opposing_pct=.3) for r in rs])
    es=[ep(rows[:3],'BROADER_ESCALATION'),ep(rows[3:],'UNRESOLVED_SESSION_END')]
    s,t,a,k=build(rows,es)
    assert len(s)==3 and [x['candle_index'] for x in s]==[1,2,4]
    assert a[0]['outcome_available_time_provisional']=='2026-06-04T15:55:00' and a[1]['outcome_available_time_provisional'] is None
    assert not t[1]['eligible_for_supervised_learning'] and all('outcome' not in x and 'outcome' not in x['features'] for x in s)
    assert build(rows[:3],es[:1])[0]==s[:2]
    try: build(rows,es[:1])
    except ValueError: pass
    else: raise AssertionError('Missing episode accepted')
    print('SELF TEST PASS: terminal exclusion, availability, censoring, prefix parity, coverage rejection')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('dataset','episodes','out'): p.add_argument('--'+k,type=Path)
    p.add_argument('--self-test',action='store_true'); a=p.parse_args()
    if a.self_test: self_test(); return
    require(a.dataset and a.episodes and a.out and not a.out.exists(),'Specify inputs and new output directory')
    rows=read(a.dataset/'features.json'); es=read(a.episodes/'episodes.json'); prior=read(a.episodes/'summary.json')
    require(len(rows)==9360 and len(es)==368 and prior['input_sha256']==PINS['features.json'],'Input counts or provenance')
    s,t,av,k=build(rows,es)
    counts=Counter(x['outcome'] for x in t)
    require(counts=={'BROADER_ESCALATION':193,'LOCAL_RECOVERY':162,'UNRESOLVED_SESSION_END':13},'Outcome counts')
    eligible={x['episode_id'] for x in t if x['eligible_for_supervised_learning']}
    summary=dict(experiment='ACADEMY-006B',research_only=True,input_sha256=PINS,episodes=len(t),resolved_episodes=len(eligible),recognition_observations=len(s),resolved_recognition_observations=sum(x['episode_id'] in eligible for x in s),unresolved_recognition_observations=sum(x['episode_id'] not in eligible for x in s),feature_count=len(k),outcomes=counts,model_trained=False,timestamp_policy='PROVISIONAL_SOURCE_COORDINATES_PLUS_5_MINUTES',training_policy='STRICTLY_EARLIER_OUTCOME_AVAILABILITY; EPISODE_GROUPED; NOT_ENFORCED_UNTIL_TRAINER',decision_policy='NO_TRADING_SIGNALS')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'results'; stage.mkdir()
        for name,obj in [('observations',s),('targets',t),('availability',av),('summary',summary)]:
            (stage/(name+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        require(not a.out.exists(),'Output appeared'); os.rename(stage,a.out)
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
