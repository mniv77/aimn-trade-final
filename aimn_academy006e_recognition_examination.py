# aimn_academy006e_recognition_examination.py
"""Frozen M004 historical examination; no fitting or trading signals."""
import argparse, hashlib, json, math, tempfile
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime
from statistics import median

R='LOCAL_RECOVERY'; E='BROADER_ESCALATION'; U='UNKNOWN'
PINS={
 'predictions.json':'86e5c8c4592733123ba7becf9e0aed323ae53ecf66075038ce854acb4f50c4d8',
 'models.json':'c9f97bbe62077a6cab1b2ea22a42549aa4fbd4c5816513e072da89b7ed350f7e',
 'training_summary':'fb808f82b55813ae228280a461649b6f8fabf116ed2189ae6837ce93d8f5a368',
 'lessons.json':'443d2cdac046f2cccec623f8487f315ebcfea410ccaa54917daa9ebadf7b733c',
 'folds.json':'780b19441acf63f526e520e4de7611bb2a0884acbcbe423bd180b8d4aee272e4',
 'observations.json':'069dceecb8855b9155925bbd82775b4591cd39ac41936bd3385bf828ef9e5bf2'}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def load(root,key):
    b=(root/('summary.json' if key=='training_summary' else key)).read_bytes()
    require(hashlib.sha256(b).hexdigest()==PINS[key], 'Hash mismatch: '+key)
    return json.loads(b)

def decision(p):
    return U if p is None or .4<p<.6 else E if p>=.6 else R

def ratio(a,b): return a/b if b else None

def metrics(rows, prefix='', balanced=False):
    rows=[r for r in rows if r['outcome'] in (R,E)]
    counts=Counter(r['episode_id'] for r in rows)
    weights=[1/counts[r['episode_id']] if balanced else 1 for r in rows]
    matrix={k:{d:0.0 for d in (R,E,U)} for k in (R,E)}
    total=sum(weights); scored=correct=forced=brier=loss=0.; bins=[dict(weight=0.,score_sum=0.,positive_sum=0.) for _ in range(10)]
    for r,w in zip(rows,weights):
        y=r['outcome']; d=r[prefix+'decision']; p=r[prefix+'score']; matrix[y][d]+=w
        if p is None: continue
        scored+=w; target=int(y==E); forced+=w*((p>=.5)==bool(target)); brier+=w*(p-target)**2
        q=min(1-1e-15,max(1e-15,p)); loss-=w*(target*math.log(q)+(1-target)*math.log(1-q))
        b=bins[min(9,int(p*10))]; b['weight']+=w; b['score_sum']+=w*p; b['positive_sum']+=w*target
    correct=sum(matrix[k][k] for k in (R,E)); decisive=total-sum(matrix[k][U] for k in (R,E))
    return dict(rows=len(rows),episodes=len(counts),weight=total,scored_weight=scored,confusion=matrix,coverage=ratio(decisive,total),selective_accuracy=ratio(correct,decisive),correct_fraction_all=ratio(correct,total),forced_accuracy_scored=ratio(forced,scored),brier=ratio(brier,scored),log_loss=ratio(loss,scored),calibration_bins=[dict(lower=i/10,upper=(i+1)/10,weight=b['weight'],mean_score=ratio(b['score_sum'],b['weight']),observed_frequency=ratio(b['positive_sum'],b['weight'])) for i,b in enumerate(bins)])

def compare(rows,balanced=False):
    paired=[r for r in rows if r['score'] is not None and r['baseline_score'] is not None]
    return dict(model=metrics(rows,balanced=balanced),baseline=metrics(rows,'baseline_',balanced),paired_model=metrics(paired,balanced=balanced),paired_baseline=metrics(paired,'baseline_',balanced))

def examine(pred,lessons,obs,folds):
    meta={e['episode_id']:e for e in lessons}; require(len(meta)==len(lessons),'Duplicate lesson')
    om={(r['episode_id'],r['candle_index']):r for r in obs}; require(len(om)==len(obs),'Duplicate observation')
    fm={f['session']:f for f in folds}; require(len(fm)==len(folds),'Duplicate fold')
    groups=defaultdict(list); seen=set(); audit=[]
    for r in pred:
        key=(r['episode_id'],r['candle_index']); require(key in om and key not in seen,'Prediction coverage'); seen.add(key)
        e=meta[key[0]]; o=om[key]; f=fm[r['session']]; t=r['available_time_provisional']
        require(all(r[k]==e[k] for k in ('symbol','direction','session')) and t==o['available_time_provisional'],'Alignment')
        require(key[0] in f['evaluation_episode_ids'],'Fold alignment')
        train=f['training_episode_ids']; require(len(train)==len(set(train)) and r['training_episodes']==len(train),'Training count')
        require(all(meta[i]['eligible'] and meta[i]['session']<r['session'] and meta[i]['outcome_available_time']<f['cutoff'] for i in train),'Chronology')
        base=sum(meta[i]['outcome']==E for i in train)/len(train) if train else None
        require(r['baseline_score']==base,'Baseline mismatch')
        for prefix in ('','baseline_'):
            p=r[prefix+'score']; require(p is None or (math.isfinite(p) and 0<=p<=1),'Invalid score'); require(r[prefix+'decision']==decision(p),'Threshold mismatch')
        require(e['eligible']==(e['outcome'] in (R,E)),'Eligibility')
        require(not e['eligible'] or t<e['outcome_available_time'],'Terminal leakage')
        x=dict(r,outcome=e['outcome'],lead_minutes=(datetime.fromisoformat(e['outcome_available_time'])-datetime.fromisoformat(t)).total_seconds()/60 if e['eligible'] else None)
        groups[key[0]].append(x); audit.append(x)
    require(seen==set(om) and set(groups)==set(meta),'Incomplete coverage')
    first=[]; episode_audit=[]
    for eid,rows in sorted(groups.items()):
        rows.sort(key=lambda r:r['candle_index']); e=meta[eid]
        require(len(rows)==e['recognition_count'] and [r['age'] for r in rows]==list(range(1,len(rows)+1)),'Episode sequence')
        require(rows[0]['available_time_provisional']==e['first_available_time'],'First warning mismatch'); first.append(rows[0])
        record=dict(episode_id=eid,outcome=e['outcome'],symbol=e['symbol'],direction=e['direction'],session=e['session'])
        for prefix in ('','baseline_'):
            d=next((r for r in rows if r[prefix+'decision']!=U),None)
            record[prefix+'first_decisive']=d
            record[prefix+'first_decisive_correct']=None if d is None or not e['eligible'] else d[prefix+'decision']==e['outcome']
        episode_audit.append(record)
    def timing(prefix):
        resolved=[r for r in episode_audit if r['outcome'] in (R,E)]; decisive=[r for r in resolved if r[prefix+'first_decisive'] is not None]; correct=[r for r in decisive if r[prefix+'first_decisive_correct']]; wrong=[r for r in decisive if not r[prefix+'first_decisive_correct']]
        return dict(resolved=len(resolved),decisive=len(decisive),correct=len(correct),wrong=len(wrong),unknown=len(resolved)-len(decisive),coverage=ratio(len(decisive),len(resolved)),accuracy=ratio(len(correct),len(decisive)),correct_fraction_all=ratio(len(correct),len(resolved)),correct_lead_minutes=[r[prefix+'first_decisive']['lead_minutes'] for r in correct],wrong_lead_minutes=[r[prefix+'first_decisive']['lead_minutes'] for r in wrong],median_correct_lead_minutes=median([r[prefix+'first_decisive']['lead_minutes'] for r in correct]) if correct else None)
    summary=dict(experiment='ACADEMY-006E',model='M004',research_only=True,episodes=len(meta),observations=len(audit),outcomes=dict(Counter(e['outcome'] for e in lessons)),first_warning=compare(first),first_decisive=dict(model=timing(''),baseline=timing('baseline_')),all_observations=compare(audit),episode_balanced=compare(audit,True),later_observations=compare([r for r in audit if r['age']>1],True),by_symbol_direction={},by_experience={},by_age={},unresolved_decisions=dict(Counter(r['decision'] for r in audit if r['outcome'] not in (R,E))),decision_policy='NO_TRADING_SIGNALS',evaluation_policy='HISTORICAL_DEVELOPMENT_ONLY_NO_REFIT')
    for key in sorted({r['symbol']+'_'+r['direction'] for r in first}): summary['by_symbol_direction'][key]=compare([r for r in first if r['symbol']+'_'+r['direction']==key])
    for lo,hi in [(0,20),(20,100),(100,200),(200,10000)]: summary['by_experience'][f'{lo}-{hi-1}']=compare([r for r in first if lo<=r['training_episodes']<hi])
    for lo,hi in [(1,2),(2,3),(3,5),(5,10000)]: summary['by_age'][f'{lo}-{hi-1}']=compare([r for r in audit if lo<=r['age']<hi],True)
    errors=[r for r in audit if r['outcome'] in (R,E) and r['decision'] not in (U,r['outcome'])]
    return summary,episode_audit,audit,errors

def self_test():
    rows=[dict(episode_id='a',outcome=E,score=.8,decision=E,baseline_score=.5,baseline_decision=U),dict(episode_id='a',outcome=E,score=.2,decision=R,baseline_score=.5,baseline_decision=U),dict(episode_id='b',outcome=R,score=None,decision=U,baseline_score=.5,baseline_decision=U),dict(episode_id='c',outcome='UNRESOLVED_SESSION_END',score=.9,decision=E,baseline_score=.5,baseline_decision=U)]
    m=metrics(rows); require(m['rows']==3 and abs(m['coverage']-2/3)<1e-12 and m['selective_accuracy']==.5,'Metrics'); require(metrics(rows,balanced=True)['weight']==2,'Weighting'); require(compare(rows)['paired_model']['rows']==2,'Pairing')
    require(decision(.4)==R and decision(.6)==E and decision(None)==U,'Thresholds')
    print('SELF TEST PASS: confusion, abstention, censoring, episode weighting, paired baseline, thresholds')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('dataset','curriculum','training','out'): p.add_argument('--'+k,type=Path)
    p.add_argument('--self-test',action='store_true'); a=p.parse_args()
    if a.self_test: self_test(); return
    require(all((a.dataset,a.curriculum,a.training,a.out)) and not a.out.exists(),'Required paths or output exists')
    pred=load(a.training,'predictions.json'); models=load(a.training,'models.json'); ts=load(a.training,'training_summary'); lessons=load(a.curriculum,'lessons.json'); folds=load(a.curriculum,'folds.json'); obs=load(a.dataset,'observations.json')
    require((len(pred),len(lessons),len(folds),len(models))==(1401,368,59,56),'Frozen counts'); require(ts['decisions']==dict(Counter(r['decision'] for r in pred)),'Summary mismatch')
    s,e,r,errors=examine(pred,lessons,obs,folds); s['input_sha256']=PINS
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'output'; stage.mkdir()
        for name,data in [('summary.json',s),('episode_audit.json',e),('observation_audit.json',r),('errors.json',errors)]: (stage/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
        require(not a.out.exists(),'Output exists'); stage.rename(a.out)
    print(json.dumps({k:s[k] for k in ('experiment','episodes','observations','outcomes','first_warning','first_decisive','unresolved_decisions')},indent=2))
if __name__=='__main__': main()
