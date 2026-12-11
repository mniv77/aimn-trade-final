# aimn_academy007a_direction_relative_dataset.py
"""Research-only compact causal representation; no fitting or trading signals."""
import argparse, hashlib, json, math, tempfile, os
from pathlib import Path
from collections import Counter
from datetime import datetime, timedelta

PINS = {
 'observations.json':'069dceecb8855b9155925bbd82775b4591cd39ac41936bd3385bf828ef9e5bf2',
 'targets.json':'bdf6d2b36de87e706a8fe6b830b85221c1580a2ffa1f13bffbefd431473371d3',
 'availability.json':'61078f73439478cc698233f09289bcfd831e230ac75003718fbf897ab1ae4cd6',
 'summary.json':'bde0cefdf502da25205628cfe81acfa0f1d21737eb82436e0547740dce0bd892',
 'lessons.json':'443d2cdac046f2cccec623f8487f315ebcfea410ccaa54917daa9ebadf7b733c',
 'folds.json':'780b19441acf63f526e520e4de7611bb2a0884acbcbe423bd180b8d4aee272e4',
}
META={'episode_id','symbol','direction','candle_index','candle_time','available_time_provisional'}
RESOLVED={'LOCAL_RECOVERY','BROADER_ESCALATION'}
def require(ok,msg):
    if not ok: raise ValueError(msg)
def read(p):
    raw=p.read_bytes(); require(hashlib.sha256(raw).hexdigest()==PINS[p.name],f'Hash mismatch: {p}')
    return json.loads(raw)
def dt(t): return datetime.fromisoformat(t)
def transform(rows):
    previous={}; result=[]; seen=set()
    for r in sorted(rows,key=lambda r:(r['available_time_provisional'],r['episode_id'])):
        require(set(r)==META|{'features'},'Unexpected observation schema')
        f=r['features']; eid=r['episode_id']; d=r['direction']; require(d in ('LONG','SHORT'),'Direction')
        side=d.lower(); other='short' if side=='long' else 'long'; sign=1 if side=='long' else -1
        require(dt(r['available_time_provisional'])==dt(r['candle_time'])+timedelta(minutes=5),'Availability')
        require((r['symbol'],r['candle_index']) not in seen,'Duplicate candle'); seen.add((r['symbol'],r['candle_index']))
        require(f['cl_'+other+'_warning_state']=='INACTIVE' and f['cl_'+other+'_warning_age'] is None,'Opposite warning')
        require([f['cl_scale_'+s+'_direction']==d for s in ('025','050','100')]==[False,True,True] and f['cl_scale_025_direction']==other.upper(),'Hierarchy')
        p=previous.get(eid); age=f['cl_'+side+'_warning_age']; maximum=f['cl_'+side+'_warning_max_opposing_pct']; current=f['cl_scale_050_opposing_pct']
        require(type(age)==int and age>=1 and maximum>=current-1e-9 and current>=0,'Warning magnitude/age')
        require(f['cl_'+side+'_warning_state']==('WARNING_STARTED' if p is None else 'DETERIORATING'),'Active state')
        if p is None:
            require(age==1 and eid==f"{r['symbol']}:{side}:{r['candle_index']}",'Episode onset')
        else:
            old,oldcurrent,oldmax,oldage=p
            require(age==oldage+1 and r['candle_index']==old['candle_index']+1 and r['symbol']==old['symbol'] and d==old['direction'] and r['candle_time'][:10]==old['candle_time'][:10] and dt(r['candle_time'])==dt(old['candle_time'])+timedelta(minutes=5),'Episode continuity')
            require(maximum>=oldmax-1e-9,'Maximum decreased')
        def signed(k): return None if f[k] is None else sign*f[k]
        breach=f['cl_below_latest_trough' if side=='long' else 'cl_above_latest_peak']
        x={
          'warning_age':age,'middle_opposing_pct':current,'warning_max_opposing_pct':maximum,
          'opposing_change_pct':None if p is None else current-p[1],
          'retreat_from_max_pct':max(0.,maximum-current),
          'middle_age_bars':f['cl_scale_050_age_bars'],'broad_age_bars':f['cl_scale_100_age_bars'],
          'broad_opposing_pct':f['cl_scale_100_opposing_pct'],
          'middle_relative_excursion_pct':signed('cl_scale_050_signed_excursion_pct'),
          'broad_relative_excursion_pct':signed('cl_scale_100_signed_excursion_pct'),
          'relative_return_5m':signed('w5_return_pct'),'relative_return_15m':signed('w15_return_pct'),
          'relative_return_30m':signed('w30_return_pct'),
          'relative_velocity_change_15m':signed('w15_velocity_change'),
          'relative_efficiency_15m':signed('w15_efficiency'),
          'relative_session_efficiency':signed('cl_session_directional_efficiency'),
          'aligned_streak':f['cl_up_streak' if side=='long' else 'cl_down_streak'],
          'opposing_streak':f['cl_down_streak' if side=='long' else 'cl_up_streak'],
          'leg_c_to_a_magnitude_ratio':f['cl_c_to_a_magnitude_ratio'],
          'leg_c_to_b_velocity_ratio':f['cl_c_to_b_velocity_ratio'],
          'leg_b_recovery_pct':f['cl_recovery_of_b_pct'],
          'opposing_reference_breach':None if breach is None else int(breach),
          'session_bar':f['cl_session_bar'],
        }
        require(all(v is None or (type(v) in (int,float) and math.isfinite(v)) for v in x.values()),'Nonfinite feature')
        result.append({**{k:r[k] for k in sorted(META)},'features':x}); previous[eid]=(r,current,maximum,age)
    return result

def validate(rows,targets,av,lessons,folds):
    def index(xs):
        m={x['episode_id']:x for x in xs}; require(len(m)==len(xs),'Duplicate metadata'); return m
    t,a,l=map(index,(targets,av,lessons)); groups={}
    for r in rows: groups.setdefault(r['episode_id'],[]).append(r)
    require(set(groups)==set(t)==set(a)==set(l),'Episode coverage')
    for eid,g in groups.items():
        q=l[eid]; first=g[0]; last=g[-1]; resolved=t[eid]['outcome'] in RESOLVED
        require(q['outcome']==t[eid]['outcome'] and q['eligible'] is resolved and t[eid]['eligible_for_supervised_learning'] is resolved,'Outcome parity')
        require(q['symbol']==first['symbol'] and q['direction']==first['direction'] and q['session']==first['candle_time'][:10] and q['recognition_count']==len(g) and q['first_available_time']==first['available_time_provisional'],'Lesson parity')
        end=a[eid]['outcome_available_time_provisional']; expected=(dt(last['available_time_provisional'])+timedelta(minutes=5)).isoformat() if resolved else last['available_time_provisional']
        require(q['outcome_available_time']==end and a[eid]['last_observation_available_time_provisional']==expected and end==(expected if resolved else None),'Outcome availability')
    dates=sorted({q['session'] for q in lessons}); require([f['session'] for f in folds]==dates,'Fold dates')
    for f in folds:
        day=f['session']; test=[q for q in lessons if q['session']==day]; cutoff=min(q['first_available_time'] for q in test)
        train=[q['episode_id'] for q in lessons if q['eligible'] and q['session']<day and q['outcome_available_time']<cutoff]
        require(f['cutoff']==cutoff and f['training_episode_ids']==train and f['evaluation_episode_ids']==[q['episode_id'] for q in test],'Fold parity')

def self_test():
    def row(side,i,age,current,maximum):
        sign=1 if side=='LONG' else -1; other='SHORT' if sign==1 else 'LONG'; s=side.lower(); o=other.lower(); t=datetime(2026,6,4,10)+timedelta(minutes=5*(age-1))
        f={'cl_'+s+'_warning_age':age,'cl_'+s+'_warning_max_opposing_pct':maximum,'cl_'+s+'_warning_state':'WARNING_STARTED' if age==1 else 'DETERIORATING','cl_'+o+'_warning_age':None,'cl_'+o+'_warning_state':'INACTIVE','cl_scale_025_direction':other,'cl_scale_050_direction':side,'cl_scale_100_direction':side,'cl_scale_050_opposing_pct':current,'cl_scale_100_opposing_pct':current,'cl_scale_050_age_bars':10,'cl_scale_100_age_bars':20,'cl_scale_050_signed_excursion_pct':sign*2,'cl_scale_100_signed_excursion_pct':sign*3,'cl_up_streak':2 if sign==1 else 0,'cl_down_streak':0 if sign==1 else 2,'cl_below_latest_trough':True if sign==1 else False,'cl_above_latest_peak':False if sign==1 else True,'cl_c_to_a_magnitude_ratio':None,'cl_c_to_b_velocity_ratio':1.,'cl_recovery_of_b_pct':50.,'cl_session_bar':6+age}
        for k in ('w5_return_pct','w15_return_pct','w30_return_pct','w15_velocity_change','w15_efficiency','cl_session_directional_efficiency'): f[k]=sign*.2
        return dict(episode_id=f'TEST:{s}:{i-age+1}',symbol='TEST',direction=side,candle_index=i,candle_time=t.isoformat(),available_time_provisional=(t+timedelta(minutes=5)).isoformat(),features=f)
    a=[row('LONG',1,1,.3,.3),row('LONG',2,2,.2,.3)]; b=[row('SHORT',1,1,.3,.3),row('SHORT',2,2,.2,.3)]
    x=transform(a); y=transform(b); assert [r['features'] for r in x]==[r['features'] for r in y]
    assert transform(a[:1])==x[:1] and transform(a[::-1])==x
    assert x[0]['features']['opposing_change_pct'] is None and math.isclose(x[1]['features']['retreat_from_max_pct'],.1)
    for bad in ([a[1]], [a[0],a[0]]):
        try: transform(bad)
        except ValueError: pass
        else: raise AssertionError('Invalid sequence accepted')
    print('SELF TEST PASS: mirrored direction, prefix parity, input ordering, missing onset delta, recovery, invalid sequence rejection')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('dataset','curriculum','out'): p.add_argument('--'+k,type=Path)
    p.add_argument('--self-test',action='store_true'); args=p.parse_args()
    if args.self_test: self_test(); return
    require(args.dataset and args.curriculum and args.out and not args.out.exists(),'Inputs and new output required')
    data={k:read(args.dataset/k) for k in ('observations.json','targets.json','availability.json','summary.json')}
    lessons=read(args.curriculum/'lessons.json'); folds=read(args.curriculum/'folds.json')
    rows=transform(data['observations.json']); targets=data['targets.json']; av=data['availability.json']; validate(rows,targets,av,lessons,folds)
    require(len(rows)==1401 and len(targets)==368 and len(folds)==59,'Expected counts')
    outcomes=Counter(t['outcome'] for t in targets); require(outcomes=={'LOCAL_RECOVERY':162,'BROADER_ESCALATION':193,'UNRESOLVED_SESSION_END':13},'Outcome counts')
    for n in range(1,len(rows)+1,100): require(transform(data['observations.json'][:n])==rows[:n],'Historical prefix mismatch')
    keys=list(rows[0]['features']); summary=dict(experiment='ACADEMY-007A',research_only=True,model_trained=False,episodes=len(targets),recognition_observations=len(rows),feature_count=len(keys),feature_names=keys,missing_counts={k:sum(r['features'][k] is None for r in rows) for k in keys},outcomes=outcomes,session_folds=len(folds),input_sha256=PINS,timestamp_policy='PROVISIONAL_SOURCE_COORDINATES_PLUS_5_MINUTES',decision_policy='NO_TRADING_SIGNALS',design_policy='HISTORICAL_DEVELOPMENT_DIRECTION_RELATIVE_NO_FIT')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.out.parent) as tmp:
        stage=Path(tmp)/'results'; stage.mkdir()
        for name,obj in [('observations',rows),('summary',summary)]: (stage/(name+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        for name,root in [('targets.json',args.dataset),('availability.json',args.dataset),('lessons.json',args.curriculum),('folds.json',args.curriculum)]: (stage/name).write_bytes((root/name).read_bytes()); require(hashlib.sha256((stage/name).read_bytes()).hexdigest()==PINS[name],'Copy hash')
        require(not args.out.exists(),'Output appeared'); os.rename(stage,args.out)
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
