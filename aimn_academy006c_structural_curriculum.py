# aimn_academy006c_structural_curriculum.py
"""Research-only curriculum: episode-grouped chronological eligibility."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timedelta

PINS = {
    'availability.json': '61078f73439478cc698233f09289bcfd831e230ac75003718fbf897ab1ae4cd6',
    'observations.json': '069dceecb8855b9155925bbd82775b4591cd39ac41936bd3385bf828ef9e5bf2',
    'summary.json': 'bde0cefdf502da25205628cfe81acfa0f1d21737eb82436e0547740dce0bd892',
    'targets.json': 'bdf6d2b36de87e706a8fe6b830b85221c1580a2ffa1f13bffbefd431473371d3',
}
RESOLVED = {'BROADER_ESCALATION', 'LOCAL_RECOVERY'}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def index(rows):
    result = {r['episode_id']: r for r in rows}
    require(len(result) == len(rows), 'Duplicate episode metadata')
    return result

def build(observations, targets, availability):
    ts, av = index(targets), index(availability)
    groups = defaultdict(list)
    schema = set(observations[0]['features'])
    for r in observations:
        eid = r['episode_id']
        require(eid in ts and eid in av, 'Orphan observation')
        require(set(r['features']) == schema, 'Feature schema mismatch')
        require(not schema.intersection({'outcome','episode_id','candle_index','outcome_available_time_provisional'}), 'Forbidden feature')
        require(datetime.fromisoformat(r['available_time_provisional']) == datetime.fromisoformat(r['candle_time']) + timedelta(minutes=5), 'Invalid availability')
        groups[eid].append(r)
    require(set(groups) == set(ts) == set(av), 'Episode coverage mismatch')
    lessons = []
    for eid, rows in sorted(groups.items()):
        rows.sort(key=lambda r: r['candle_index'])
        t, a = ts[eid], av[eid]
        resolved = t['outcome'] in RESOLVED
        require(t['outcome'] in RESOLVED | {'UNRESOLVED_SESSION_END','UNRESOLVED_DATA_END'}, 'Invalid outcome')
        require(t['eligible_for_supervised_learning'] is resolved, 'Eligibility mismatch')
        end = a['outcome_available_time_provisional']
        require((end is not None) == resolved, 'Outcome availability mismatch')
        first = rows[0]
        side, sym = first['direction'], first['symbol']
        require(side in ('LONG','SHORT') and eid == f"{sym}:{side.lower()}:{first['candle_index']}", 'Identity mismatch')
        prefix = 'cl_' + side.lower() + '_warning_'
        for i, r in enumerate(rows):
            require(r['symbol'] == sym and r['direction'] == side and r['candle_index'] == first['candle_index'] + i, 'Episode alignment')
            require(datetime.fromisoformat(r['candle_time']) == datetime.fromisoformat(first['candle_time']) + timedelta(minutes=5*i), 'Episode time discontinuity')
            require(r['candle_time'][:10] == first['candle_time'][:10], 'Cross-session episode')
            require(r['features'][prefix+'age'] == i+1 and r['features'][prefix+'state'] == ('WARNING_STARTED' if i == 0 else 'DETERIORATING'), 'Invalid active state')
            require(not resolved or r['available_time_provisional'] < end, 'Terminal leakage')
        last = rows[-1]['available_time_provisional']
        expected = (datetime.fromisoformat(last)+timedelta(minutes=5)).isoformat() if resolved else last
        require(a['last_observation_available_time_provisional'] == expected and (not resolved or end == expected), 'Terminal alignment')
        lessons.append(dict(episode_id=eid, symbol=sym, direction=side, session=first['candle_time'][:10], first_available_time=first['available_time_provisional'], outcome_available_time=end, recognition_count=len(rows), outcome=t['outcome'], eligible=resolved))
    # Freeze training by market date across both symbols. No same-day outcomes.
    dates = sorted({x['session'] for x in lessons})
    folds = []
    for day in dates:
        cutoff = min(x['first_available_time'] for x in lessons if x['session']==day)
        train = [x['episode_id'] for x in lessons if x['eligible'] and x['session'] < day and x['outcome_available_time'] < cutoff]
        test = [x['episode_id'] for x in lessons if x['session']==day]
        require(not set(train).intersection(test), 'Episode leakage')
        folds.append(dict(session=day, cutoff=cutoff, training_episode_ids=train, evaluation_episode_ids=test))
    return lessons, folds

def self_test():
    obs=[]; targets=[]; av=[]
    for i, day in enumerate(('04','05','05','08')):
        eid=f'TEST:short:{i+1}'
        start=f'2026-06-{day}T10:00:00'; time=f'2026-06-{day}T10:05:00'
        resolved=i!=2; end=f'2026-06-{day}T10:10:00' if resolved else None
        obs.append(dict(episode_id=eid,symbol='TEST',direction='SHORT',candle_index=i+1,candle_time=start,available_time_provisional=time,features={'cl_short_warning_age':1,'cl_short_warning_state':'WARNING_STARTED'}))
        targets.append(dict(episode_id=eid,outcome='LOCAL_RECOVERY' if resolved else 'UNRESOLVED_SESSION_END',eligible_for_supervised_learning=resolved))
        av.append(dict(episode_id=eid,outcome_available_time_provisional=end,last_observation_available_time_provisional=end or time))
    lessons, folds=build(obs,targets,av)
    assert not folds[0]['training_episode_ids']
    assert folds[1]['training_episode_ids']==['TEST:short:1']
    assert folds[2]['training_episode_ids']==['TEST:short:1','TEST:short:2']
    assert build(obs[:3],targets[:3],av[:3])[1]==folds[:2]
    av[0]['outcome_available_time_provisional']=obs[0]['available_time_provisional']
    try: build(obs,targets,av)
    except ValueError: pass
    else: raise AssertionError('Terminal leakage accepted')
    print('SELF TEST PASS: chronological folds, same-day exclusion, censoring, prefix parity, terminal leakage rejection')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dataset',type=Path); p.add_argument('--out',type=Path); p.add_argument('--self-test',action='store_true')
    args=p.parse_args()
    if args.self_test: self_test(); return
    require(args.dataset is not None and args.out is not None,'Dataset and out required')
    require(not args.out.exists(),'Output exists')
    data={}
    for name, pin in PINS.items():
        raw=(args.dataset/name).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==pin,'Hash mismatch: '+name)
        data[name]=json.loads(raw)
    obs=data['observations.json']; lessons,folds=build(obs,data['targets.json'],data['availability.json'])
    counts=Counter(x['outcome'] for x in lessons)
    require(len(obs)==1401 and len(lessons)==368 and counts=={'BROADER_ESCALATION':193,'LOCAL_RECOVERY':162,'UNRESOLVED_SESSION_END':13},'Unexpected cohort')
    summary=dict(experiment='ACADEMY-006C',research_only=True,input_sha256=PINS,episodes=len(lessons),observations=len(obs),outcomes=dict(counts),session_folds=len(folds),training_policy='EARLIER_SESSIONS_ONLY_STRICT_OUTCOME_AVAILABILITY',weighting_policy='INVERSE_ELIGIBLE_OBSERVATION_COUNT_PER_EPISODE_WITHIN_TRAINING_SUBSET',model_trained=False,decision_policy='NO_TRADING_SIGNALS')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        stage=Path(tmp)/'result'; stage.mkdir()
        for name,obj in [('lessons.json',lessons),('folds.json',folds),('summary.json',summary)]:
            (stage/name).write_text(json.dumps(obj,indent=2)+'\n')
        require(not args.out.exists(),'Output exists'); stage.rename(args.out)
    print(json.dumps(summary,indent=2))

if __name__=='__main__': main()
