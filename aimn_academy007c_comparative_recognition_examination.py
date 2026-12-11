# aimn_academy007c_comparative_recognition_examination.py
"""Frozen paired M004/M005 historical examination; no fitting or trading signals."""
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


M005_PINS = {
 'predictions.json':'10c6b5eaef67e28ed49e81f4d4bfd72dc28cf76c132de2891248058c644261ea',
 'models.json':'7aee3abe24e96efc2596fecca85cc43dd92a9f401c7b9f513781aaaa5da8d3a3',
 'training_summary':'1fbd251788d58786464f609921400b8bfb52f4e0f294a0f783ff3dee796c48d7',
 'observations.json':'af32d035d271544c6cfd2b1cd75424de0689a67c7e44602a33c1cd7e8b036e04'}

def load5(root,key):
    b=(root/('summary.json' if key=='training_summary' else key)).read_bytes()
    require(hashlib.sha256(b).hexdigest()==M005_PINS[key], 'M005 hash mismatch: '+key)
    return json.loads(b)

def pair(a,b):
    key=lambda r:(r['episode_id'],r['candle_index'])
    lookup={key(r):r for r in b}
    require(len(lookup)==len(b)==len(a) and set(lookup)=={key(r) for r in a},'Pair coverage')
    result=[]
    for r in a:
        t=lookup[key(r)]
        for k in ('episode_id','candle_index','symbol','direction','session','age','available_time_provisional','training_episodes','baseline_score','baseline_decision','outcome','lead_minutes'):
            require(r[k]==t[k],'Pair mismatch: '+k)
        require((r['score'] is None)==(t['score'] is None),'Score availability mismatch')
        result.append(dict(r,m005_score=t['score'],m005_decision=t['decision']))
    return result

def paired_metrics(rows,balanced=False):
    eligible=[r for r in rows if r['outcome'] in (R,E)]
    paired=[r for r in eligible if all(r[k] is not None for k in ('score','m005_score','baseline_score'))]
    def report(rs):
        return {name:metrics(rs,prefix,balanced) for name,prefix in [('M004',''),('M005','m005_'),('baseline','baseline_')]}
    def status(r,p):
        return 'unknown' if r[p+'decision']==U else 'correct' if r[p+'decision']==r['outcome'] else 'wrong'
    transitions={x:{y:0 for y in ('correct','wrong','unknown')} for x in ('correct','wrong','unknown')}
    for r in paired: transitions[status(r,'')][status(r,'m005_')]+=1
    m=report(paired)
    delta={k:None if m['M004'][k] is None or m['M005'][k] is None else m['M005'][k]-m['M004'][k] for k in ('coverage','selective_accuracy','correct_fraction_all','forced_accuracy_scored','brier','log_loss')}
    return dict(all_resolved=report(eligible),matched_scored=m,delta_M005_minus_M004=delta,unweighted_paired_decision_transitions=transitions)

def comparative(a,b):
    rows=pair(a,b); first=[r for r in rows if r['age']==1]
    result=dict(first_warning=paired_metrics(first),all_observations=paired_metrics(rows),episode_balanced=paired_metrics(rows,True),later_observations=paired_metrics([r for r in rows if r['age']>1],True))
    for field in ('symbol','direction','session'):
        result['by_'+field]={k:paired_metrics([r for r in first if r[field]==k]) for k in sorted({r[field] for r in first})}
    result['by_symbol_direction']={k:paired_metrics([r for r in first if r['symbol']+'_'+r['direction']==k]) for k in sorted({r['symbol']+'_'+r['direction'] for r in first})}
    for field,source,bands,balanced in [('training_episodes',first,[(0,20),(20,100),(100,200),(200,10000)],False),('age',rows,[(1,2),(2,3),(3,5),(5,10000)],True)]:
        result['by_'+field]={f'{lo}-{hi-1}':paired_metrics([r for r in source if lo<=r[field]<hi],balanced) for lo,hi in bands}
    result['unresolved_decisions']={name:dict(Counter(r[p+'decision'] for r in rows if r['outcome'] not in (R,E))) for name,p in [('M004',''),('M005','m005_'),('baseline','baseline_')]}
    return result,rows

def test_comparison():
    self_test()
    r=dict(episode_id='a',candle_index=1,symbol='TEST',direction='SHORT',session='2026-01-01',age=1,available_time_provisional='2026-01-01T10:00:00',training_episodes=20,baseline_score=.5,baseline_decision=U,outcome=E,lead_minutes=5,score=.2,decision=R)
    t=dict(r,score=.8,decision=E)
    s,rows=comparative([r],[t]); m=s['first_warning']
    require(m['delta_M005_minus_M004']['correct_fraction_all']==1,'Paired improvement')
    require(m['unweighted_paired_decision_transitions']['wrong']['correct']==1,'Transition')
    require(m['delta_M005_minus_M004']['brier']<0,'Brier')
    try: pair([r],[dict(t,baseline_score=.7)])
    except ValueError: pass
    else: raise AssertionError('Mismatched baseline accepted')
    print('SELF TEST PASS: paired comparison, decision transitions, score reliability, baseline mismatch rejection')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('dataset','curriculum','training','dataset5','training5','out'): p.add_argument('--'+k,type=Path)
    p.add_argument('--self-test',action='store_true'); a=p.parse_args()
    if a.self_test: test_comparison(); return
    require(all((a.dataset,a.curriculum,a.training,a.dataset5,a.training5,a.out)) and not a.out.exists(),'Required paths or output exists')
    lessons=load(a.curriculum,'lessons.json'); folds=load(a.curriculum,'folds.json')
    outputs=[]
    for name,root,ds,loader in [('M004',a.training,a.dataset,load),('M005',a.training5,a.dataset5,load5)]:
        pred=loader(root,'predictions.json'); models=loader(root,'models.json'); ts=loader(root,'training_summary'); obs=loader(ds,'observations.json')
        require((len(pred),len(lessons),len(folds),len(models))==(1401,368,59,56),'Frozen counts')
        require(ts['model']==name and ts['decisions']==dict(Counter(r['decision'] for r in pred)),'Summary mismatch')
        outputs.append(examine(pred,lessons,obs,folds))
    s,rows=comparative(outputs[0][2],outputs[1][2])
    s.update(experiment='ACADEMY-007C',research_only=True,episodes=len(lessons),observations=len(rows),outcomes=dict(Counter(e['outcome'] for e in lessons)),first_decisive={'M004':outputs[0][0]['first_decisive']['model'],'M005':outputs[1][0]['first_decisive']['model'],'baseline':outputs[0][0]['first_decisive']['baseline']},input_sha256={'M004_and_curriculum':PINS,'M005':M005_PINS},evaluation_policy='HISTORICAL_DEVELOPMENT_ONLY_NO_REFIT',decision_policy='NO_TRADING_SIGNALS')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'output'; stage.mkdir()
        for name,data in [('summary.json',s),('observation_audit.json',rows),('episode_audit_m004.json',outputs[0][1]),('episode_audit_m005.json',outputs[1][1]),('errors_m004.json',outputs[0][3]),('errors_m005.json',outputs[1][3])]:
            (stage/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
        require(not a.out.exists(),'Output exists'); stage.rename(a.out)
    print(json.dumps({k:s[k] for k in ('experiment','episodes','observations','outcomes','unresolved_decisions')},indent=2))
    for k in ('first_warning','all_observations','episode_balanced','later_observations'):
        print(k,json.dumps({n:{f:m[f] for f in ('rows','episodes','coverage','selective_accuracy','correct_fraction_all','forced_accuracy_scored','brier','log_loss')} for n,m in s[k]['matched_scored'].items()},indent=2))

if __name__=='__main__': main()
