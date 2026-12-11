# aimn_academy006d_structural_learning.py
"""M004 research-only expanding-session structural learning."""
import argparse, hashlib, json, tempfile
from pathlib import Path
from collections import defaultdict, Counter
import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

PINS = {'observations.json':'069dceecb8855b9155925bbd82775b4591cd39ac41936bd3385bf828ef9e5bf2','lessons.json':'443d2cdac046f2cccec623f8487f315ebcfea410ccaa54917daa9ebadf7b733c','folds.json':'780b19441acf63f526e520e4de7611bb2a0884acbcbe423bd180b8d4aee272e4','summary.json':'a72abe56ac37dcef035944db9264d44daa04abb48a408b0348a4cf732fcba5f9'}
LABELS={'LOCAL_RECOVERY':0,'BROADER_ESCALATION':1}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def load(root,name):
    b=(root/name).read_bytes()
    require(hashlib.sha256(b).hexdigest()==PINS[name],f'Hash mismatch: {name}')
    return json.loads(b)

def encode(r, medians):
    out={'direction='+r['direction']:1.0}
    for k,v in r['features'].items():
        if k in medians:
            out[k]=medians[k] if v is None else float(v)
            out[k+'__missing']=float(v is None)
        elif isinstance(v,str): out[k+'='+v]=1.0
        elif isinstance(v,bool): out[k+'='+str(v)]=1.0
        elif v is None: out[k+'__missing']=1.0
    return out

def fit(rows, labels, weights):
    medians={}
    for k in rows[0]['features']:
        vals=[r['features'][k] for r in rows if r['features'][k] is not None]
        if vals and all(type(v) in (int,float) for v in vals):
            require(all(np.isfinite(vals)), 'Nonfinite feature')
            medians[k]=float(np.median(vals))
    vec=DictVectorizer(sparse=False)
    x=vec.fit_transform([encode(r,medians) for r in rows])
    scale=StandardScaler().fit(x,sample_weight=weights)
    model=LogisticRegression(C=1.0,solver='lbfgs',max_iter=2000).fit(scale.transform(x),labels,sample_weight=weights)
    require(model.n_iter_[0]<2000,'Model did not converge')
    return medians,vec,scale,model

def score(bundle,rows):
    m,v,s,model=bundle
    return model.predict_proba(s.transform(v.transform([encode(r,m) for r in rows])))[:,1]

def decision(p):
    return 'UNKNOWN' if p is None or .4<p<.6 else ('BROADER_ESCALATION' if p>=.6 else 'LOCAL_RECOVERY')

def run(obs,lessons,folds):
    meta={r['episode_id']:r for r in lessons}; groups=defaultdict(list)
    require(len(meta)==len(lessons),'Duplicate lesson')
    schema=set(obs[0]['features'])
    for r in obs:
        require(set(r['features'])==schema,'Schema mismatch')
        require(not any('outcome' in k or 'target' in k for k in schema),'Forbidden feature')
        e=meta[r['episode_id']]; t=r['available_time_provisional']
        require(r['direction']==e['direction'] and r['symbol']==e['symbol'] and r['candle_time'][:10]==e['session'],'Alignment')
        require(not e['eligible'] or t<e['outcome_available_time'],'Terminal leakage')
        prefix='cl_'+r['direction'].lower()+'_warning_'
        require(r['features'][prefix+'state'] in ('WARNING_STARTED','DETERIORATING'),'Terminal state')
        groups[r['episode_id']].append(r)
    require(set(groups)==set(meta),'Coverage')
    for eid,rows in groups.items():
        rows.sort(key=lambda r:r['candle_index'])
        require(len(rows)==meta[eid]['recognition_count'],'Count mismatch')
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
                rows.extend(groups[e]); y.extend([LABELS[meta[e]['outcome']]]*len(groups[e])); w.extend([1/len(groups[e])]*len(groups[e]))
            bundle=fit(rows,y,w)
            m,v,s,model=bundle
            models.append(dict(session=day,training_episodes=len(train),class_counts=dict(counts),medians=m,feature_names=list(v.get_feature_names_out()),mean=s.mean_.tolist(),scale=s.scale_.tolist(),coefficients=model.coef_[0].tolist(),intercept=float(model.intercept_[0])))
        for e in sorted(test):
            rows=groups[e]; scores=score(bundle,rows).tolist() if bundle else [None]*len(rows)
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
            obs.append(dict(episode_id=e,symbol='TEST',direction='SHORT',candle_index=i,candle_time=date+'T10:00:00',available_time_provisional=t,features={'cl_short_warning_state':'WARNING_STARTED','x':float(i%2),'missing':None if i%3 else 2.0}))
        folds.append(dict(session=date,cutoff=date+'T10:05:00',training_episode_ids=[x['episode_id'] for x in lessons if x['session']<date],evaluation_episode_ids=ids))
    p,m=run(obs,lessons,folds)
    assert len(p)==48 and len(m)==2 and all(x['score'] is None for x in p[:24])
    assert p[24]['score']<p[25]['score']
    assert run(obs[:36],lessons[:36],folds[:3])[0]==p[:36]
    folds[2]['training_episode_ids'].append(folds[2]['evaluation_episode_ids'][0])
    try: run(obs,lessons,folds)
    except ValueError: pass
    else: raise AssertionError('Leakage accepted')
    print('SELF TEST PASS: cold start, fitting, censoring, prefix parity, same-day leakage rejection')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--dataset',type=Path); p.add_argument('--curriculum',type=Path); p.add_argument('--out',type=Path); p.add_argument('--self-test',action='store_true'); a=p.parse_args()
    if a.self_test: self_test(); return
    require(a.dataset and a.curriculum and a.out and not a.out.exists(),'Required paths or output exists')
    obs=load(a.dataset,'observations.json'); lessons=load(a.curriculum,'lessons.json'); folds=load(a.curriculum,'folds.json'); load(a.curriculum,'summary.json')
    require((len(obs),len(lessons),len(folds))==(1401,368,59),'Unexpected counts')
    predictions,models=run(obs,lessons,folds)
    require(len(predictions)==1401,'Prediction coverage')
    summary=dict(experiment='ACADEMY-006D',model='M004',research_only=True,input_sha256=PINS,model_trained=bool(models),trained_folds=len(models),session_folds=len(folds),observations=len(predictions),scored=sum(x['score'] is not None for x in predictions),decisions=dict(Counter(x['decision'] for x in predictions)),calibrated=False,decision_policy='NO_TRADING_SIGNALS',parameters=dict(C=1.0,min_episodes=20,min_per_class=5,recovery_threshold=.4,escalation_threshold=.6))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'output'; stage.mkdir()
        for name,data in [('predictions.json',predictions),('models.json',models),('summary.json',summary)]: (stage/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
        require(not a.out.exists(),'Output exists'); stage.rename(a.out)
    print(json.dumps(summary,indent=2))

if __name__=='__main__': main()
