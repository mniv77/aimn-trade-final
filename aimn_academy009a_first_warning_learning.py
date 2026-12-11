# aimn_academy009a_first_warning_learning.py
"""M007-A research-only first-warning expanding-session learning."""
import argparse, hashlib, json, tempfile
from pathlib import Path
from collections import defaultdict, Counter
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

PINS = {
 'observations.json':'229392cef60f93e7702dca1ce124bac01c80fe01bd2b6149ea42a2d254a0625f',
 'summary.json':'445f637534aa82f3dc8375c4ce17fb16ff998149d5aed20f3736e1913ecc9934',
 'availability.json':'61078f73439478cc698233f09289bcfd831e230ac75003718fbf897ab1ae4cd6',
 'targets.json':'bdf6d2b36de87e706a8fe6b830b85221c1580a2ffa1f13bffbefd431473371d3',
 'lessons.json':'443d2cdac046f2cccec623f8487f315ebcfea410ccaa54917daa9ebadf7b733c',
 'folds.json':'780b19441acf63f526e520e4de7611bb2a0884acbcbe423bd180b8d4aee272e4'}
FEATURES = tuple("warning_age middle_opposing_pct warning_max_opposing_pct opposing_change_pct retreat_from_max_pct middle_age_bars broad_age_bars broad_opposing_pct middle_relative_excursion_pct broad_relative_excursion_pct relative_return_5m relative_return_15m relative_return_30m relative_velocity_change_15m relative_efficiency_15m relative_session_efficiency aligned_streak opposing_streak leg_c_to_a_magnitude_ratio leg_c_to_b_velocity_ratio leg_b_recovery_pct opposing_reference_breach session_bar original_reference_distance reference_displacement max_structural_damage recovery_fraction persistent_breach_memory damage_recovery_interaction".split())
LABELS={'LOCAL_RECOVERY':0,'BROADER_ESCALATION':1}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def load(root,name):
    b=(root/name).read_bytes()
    require(hashlib.sha256(b).hexdigest()==PINS[name],f'Hash mismatch: {name}')
    return json.loads(b)

def weighted_median(values, weights):
    order=np.argsort(values,kind='stable')
    v=np.asarray(values)[order]; w=np.asarray(weights)[order]
    return float(v[np.searchsorted(np.cumsum(w),w.sum()/2)])

def matrix(rows, medians, names):
    return np.asarray([[float(r['features'][k[:-9]] is None) if k.endswith('__missing') else (medians[k] if r['features'][k] is None else float(r['features'][k])) for k in names] for r in rows],dtype=float)

def fit(rows, labels, weights):
    medians={}; names=[]
    for k in FEATURES:
        known=[(r['features'][k],w) for r,w in zip(rows,weights) if r['features'][k] is not None]
        if not known: continue
        medians[k]=weighted_median(*zip(*known)); names.append(k)
        if len(known)<len(rows): names.append(k+'__missing')
    x=matrix(rows,medians,names)
    scale=StandardScaler().fit(x,sample_weight=weights)
    model=LogisticRegression(C=1.0,solver='lbfgs',max_iter=2000).fit(scale.transform(x),labels,sample_weight=weights)
    require(model.n_iter_[0]<2000 and list(model.classes_)==[0,1],'Convergence or class orientation')
    return medians,names,scale,model

def score(bundle,rows):
    m,n,s,model=bundle
    return model.predict_proba(s.transform(matrix(rows,m,n)))[:,1]

def decision(p):
    return 'UNKNOWN' if p is None or .4<p<.6 else ('BROADER_ESCALATION' if p>=.6 else 'LOCAL_RECOVERY')

def run(obs,lessons,folds):
    meta={r['episode_id']:r for r in lessons}; groups=defaultdict(list)
    require(len(meta)==len(lessons),'Duplicate lesson')
    schema=set(FEATURES)
    for r in obs:
        require(set(r['features'])==schema,'Schema mismatch')
        require(not any('outcome' in k or 'target' in k for k in schema),'Forbidden feature')
        e=meta[r['episode_id']]; t=r['available_time_provisional']
        require(r['direction']==e['direction'] and r['symbol']==e['symbol'] and r['candle_time'][:10]==e['session'],'Alignment')
        require(not e['eligible'] or t<e['outcome_available_time'],'Terminal leakage')
        require(all(v is None or (type(v) in (int,float) and np.isfinite(v)) for v in r['features'].values()),'Invalid numeric feature')
        groups[r['episode_id']].append(r)
    require(set(groups)==set(meta),'Coverage')
    for eid,rows in groups.items():
        rows.sort(key=lambda r:r['candle_index'])
        require(len(rows)==meta[eid]['recognition_count'],'Count mismatch')
        require(rows[0]['available_time_provisional']==meta[eid]['first_available_time'],'First availability')
        require(all(r['features']['warning_age']==i+1 for i,r in enumerate(rows)),'Warning age')
        require(all((r['features']['opposing_change_pct'] is None)==(i==0) for i,r in enumerate(rows)),'Onset missingness')
        require(all(a['available_time_provisional']<b['available_time_provisional'] for a,b in zip(rows,rows[1:])),'Chronology')
        require(meta[eid]['eligible']==(meta[eid]['outcome'] in LABELS),'Eligibility')
        require(len({r['candle_index'] for r in rows})==len(rows),'Duplicate candle')
    require([f['session'] for f in folds]==sorted({e['session'] for e in lessons}),'Fold coverage')
    predictions=[]; models=[]
    for f in folds:
        day=f['session']; cutoff=f['cutoff']; train=f['training_episode_ids']; test=f['evaluation_episode_ids']
        expected_test={e['episode_id'] for e in lessons if e['session']==day}
        require(set(test)==expected_test and len(test)==len(expected_test),'Test coverage')
        require(cutoff==min(meta[e]['first_available_time'] for e in test),'Cutoff mismatch')
        expected_train={e['episode_id'] for e in lessons if e['eligible'] and e['session']<day and e['outcome_available_time']<cutoff}
        require(set(train)==expected_train and len(train)==len(expected_train),'Training leakage or coverage')
        counts=Counter(meta[e]['outcome'] for e in train)
        baseline=counts['BROADER_ESCALATION']/len(train) if train else None
        bundle=None
        if len(train)>=20 and min(counts[k] for k in LABELS)>=5:
            rows=[]; y=[]; w=[]
            for e in sorted(train):
                rows.append(groups[e][0]); y.append(LABELS[meta[e]['outcome']]); w.append(1.0)
            require(len(rows)==len(train) and all(r['features']['warning_age']==1 for r in rows),'First-warning training only')
            bundle=fit(rows,y,w)
            m,v,s,model=bundle
            models.append(dict(session=day,training_episodes=len(train),class_counts=dict(counts),medians=m,feature_names=v,mean=s.mean_.tolist(),scale=s.scale_.tolist(),coefficients=model.coef_[0].tolist(),intercept=float(model.intercept_[0])))
        for e in sorted(test):
            rows=groups[e][:1]; scores=score(bundle,rows).tolist() if bundle else [None]*len(rows)
            for age,(r,p) in enumerate(zip(rows,scores),1):
                predictions.append(dict(episode_id=e,symbol=r['symbol'],direction=r['direction'],session=day,candle_index=r['candle_index'],available_time_provisional=r['available_time_provisional'],age=age,score=p,decision=decision(p),baseline_score=baseline,baseline_decision=decision(baseline),training_episodes=len(train)))
    return predictions,models

def self_test():
    obs=[]; lessons=[]; folds=[]
    for day in range(1,5):
        date=f'2026-06-{day:02d}'; ids=[]
        for i in range(12):
            e=f'{day}:{i}'; ids.append(e); t=date+'T10:05:00'; end=date+'T10:10:00'; eligible=not(day==4 and i==0)
            lessons.append(dict(episode_id=e,symbol='TEST',direction='SHORT',session=date,first_available_time=t,outcome_available_time=end if eligible else None,recognition_count=1,outcome=('BROADER_ESCALATION' if i%2 else 'LOCAL_RECOVERY') if eligible else 'UNRESOLVED_SESSION_END',eligible=eligible))
            obs.append(dict(episode_id=e,symbol='TEST',direction='SHORT',candle_index=i,candle_time=date+'T10:00:00',available_time_provisional=t,features={**dict.fromkeys(FEATURES,float(i%2)), 'warning_age':1,'opposing_change_pct':None,'relative_return_30m':None if i%3 else 2.0}))
        folds.append(dict(session=date,cutoff=date+'T10:05:00',training_episode_ids=[x['episode_id'] for x in lessons if x['session']<date],evaluation_episode_ids=ids))
    assert weighted_median([0,10,20],[1,.1,.1])==0
    p,m=run(obs,lessons,folds)
    assert all('opposing_change_pct' not in x['feature_names'] for x in m)
    assert all('relative_return_30m__missing' in x['feature_names'] for x in m)
    assert len(p)==48 and len(m)==2 and all(x['score'] is None for x in p[:24])
    assert p[24]['score']<p[25]['score']
    assert run(obs[:36],lessons[:36],folds[:3])[0]==p[:36]
    # Later observations must not influence training or evaluation.
    from copy import deepcopy
    expanded=deepcopy(obs); longer=deepcopy(lessons)
    for e,r in zip(longer,obs):
        extra=deepcopy(r)
        extra['candle_index']+=100
        extra['candle_time']=e['session']+'T10:05:00'
        extra['available_time_provisional']=e['session']+'T10:10:00'
        extra['features']={k:999.0 for k in FEATURES}
        extra['features']['warning_age']=2
        expanded.append(extra)
        e['recognition_count']=2
        if e['eligible']: e['outcome_available_time']=e['session']+'T10:15:00'
    assert run(expanded,longer,folds)==(p,m)
    print('SELF TEST PASS: later-warning exclusion, unit episode weighting, first-warning evaluation')
    folds[2]['training_episode_ids'].append(folds[2]['evaluation_episode_ids'][0])
    try: run(obs,lessons,folds)
    except ValueError: pass
    else: raise AssertionError('Leakage accepted')
    print('SELF TEST PASS: weighted median, missingness, class orientation, cold start, fitting, censoring, prefix parity, same-day leakage rejection')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--dataset',type=Path); p.add_argument('--out',type=Path); p.add_argument('--self-test',action='store_true'); a=p.parse_args()
    if a.self_test: self_test(); return
    require(a.dataset and a.out and not a.out.exists(),'Required paths or output exists')
    data={name:load(a.dataset,name) for name in PINS}
    obs=data['observations.json']; lessons=data['lessons.json']; folds=data['folds.json']
    require(data['summary.json']['feature_names']==list(FEATURES),'Feature order')
    targets={r['episode_id']:r for r in data['targets.json']}
    av={r['episode_id']:r for r in data['availability.json']}
    require(len(targets)==len(av)==len(lessons)==368,'Metadata count')
    for e in lessons:
        k=e['episode_id']; t=targets[k]; arow=av[k]
        require(t['outcome']==e['outcome'] and t['eligible_for_supervised_learning']==e['eligible'] and arow['outcome_available_time_provisional']==e['outcome_available_time'],'Metadata parity')
    require((len(obs),len(lessons),len(folds))==(1401,368,59),'Unexpected counts')
    predictions,models=run(obs,lessons,folds)
    require(len(predictions)==368 and len(models)==56 and all(x['age']==1 for x in predictions),'Prediction/fold coverage')
    summary=dict(experiment='ACADEMY-009A',model='M007-A',training_policy='FIRST_WARNING_ONLY_UNIT_EPISODE_WEIGHT',evaluation_policy='FIRST_WARNING_ONLY',research_only=True,input_sha256=PINS,model_trained=bool(models),trained_folds=len(models),session_folds=len(folds),observations=len(predictions),scored=sum(x['score'] is not None for x in predictions),decisions=dict(Counter(x['decision'] for x in predictions)),calibrated=False,preprocessing='TRAIN_ONLY_UNIT_WEIGHT_MEDIAN_AND_SCALING; TRAIN_OBSERVED_MISSING_INDICATORS; DROP_ALL_MISSING_COLUMNS',decision_policy='NO_TRADING_SIGNALS',parameters=dict(C=1.0,min_episodes=20,min_per_class=5,recovery_threshold=.4,escalation_threshold=.6))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'output'; stage.mkdir()
        for name,data in [('predictions.json',predictions),('models.json',models),('summary.json',summary)]: (stage/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
        require(not a.out.exists(),'Output exists'); stage.rename(a.out)
    print(json.dumps(summary,indent=2))

if __name__=='__main__': main()
