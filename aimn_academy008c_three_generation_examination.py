# aimn_academy008c_three_generation_examination.py
"""Frozen three-generation historical examination; no fitting or trading signals."""
import argparse, hashlib, importlib.util, json, tempfile
from pathlib import Path
from collections import Counter

ROOT=Path(__file__).resolve().parent
SOURCE='aimn_academy007c_comparative_recognition_examination.py'
SOURCE_SHA='26984338018efbb86c32c61ad38f8f42b26dcd5df2b2ae39f3f336186de1694b'
PINS6={'predictions.json':'ddbb918fe1e8fd08c0001e55d1f1dd91ef544d00612c0db570b555484c32323a','models.json':'61a26c828f0e057239b2d9ec377b36d9c8f6a30332e3cd82dceda4d4d41c7dae','training_summary':'032216bdab43090fcd3ec617ab865182443f0878cc4a97a8cd50f65ecee3dd74','observations.json':'229392cef60f93e7702dca1ce124bac01c80fe01bd2b6149ea42a2d254a0625f'}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def engine():
    path=ROOT/SOURCE
    require(hashlib.sha256(path.read_bytes()).hexdigest()==SOURCE_SHA,'Examination source hash mismatch')
    spec=importlib.util.spec_from_file_location('frozen_exam007c',path)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def load6(root,key):
    b=(root/('summary.json' if key=='training_summary' else key)).read_bytes()
    require(hashlib.sha256(b).hexdigest()==PINS6[key],'M006 hash mismatch: '+key)
    return json.loads(b)

def comparison(m,a,b,c):
    old,ab=m.comparative(a,b)
    ac=m.pair(a,c); bc=m.pair(b,c)
    require(len(ab)==len(ac)==len(bc),'Triple coverage')
    lookup={(r['episode_id'],r['candle_index']):r for r in ac}
    rows=[dict(r,m006_score=lookup[(r['episode_id'],r['candle_index'])]['m005_score'],m006_decision=lookup[(r['episode_id'],r['candle_index'])]['m005_decision']) for r in ab]
    prefixes={'M004':'','M005':'m005_','M006':'m006_','baseline':'baseline_'}
    def report(rs,balanced=False):
        eligible=[r for r in rs if r['outcome'] in (m.R,m.E)]
        matched=[r for r in eligible if all(r[p+'score'] is not None for p in prefixes.values())]
        def metrics(xs): return {n:m.metrics(xs,p,balanced) for n,p in prefixes.items()}
        result=metrics(matched); transitions={}; deltas={}
        def status(r,p): return 'unknown' if r[p+'decision']==m.U else 'correct' if r[p+'decision']==r['outcome'] else 'wrong'
        for x,y in [('M004','M005'),('M004','M006'),('M005','M006')]:
            k=y+'_minus_'+x
            matrix={s:{t:0 for t in ('correct','wrong','unknown')} for s in ('correct','wrong','unknown')}
            for r in matched: matrix[status(r,prefixes[x])][status(r,prefixes[y])]+=1
            transitions[k]=matrix
            deltas[k]={f:None if result[x][f] is None or result[y][f] is None else result[y][f]-result[x][f] for f in ('coverage','selective_accuracy','correct_fraction_all','forced_accuracy_scored','brier','log_loss')}
        return dict(all_resolved=metrics(eligible),matched_scored=result,deltas=deltas,unweighted_paired_decision_transitions=transitions)
    first=[r for r in rows if r['age']==1]
    s=dict(first_warning=report(first),all_observations=report(rows),episode_balanced=report(rows,True),later_observations=report([r for r in rows if r['age']>1],True))
    for field in ('symbol','direction','session'):
        s['by_'+field]={k:report([r for r in first if r[field]==k]) for k in sorted({r[field] for r in first})}
    s['by_symbol_direction']={k:report([r for r in first if r['symbol']+'_'+r['direction']==k]) for k in sorted({r['symbol']+'_'+r['direction'] for r in first})}
    for field,source,bands,balanced in [('training_episodes',first,[(0,20),(20,100),(100,200),(200,10000)],False),('age',rows,[(1,2),(2,3),(3,5),(5,10000)],True)]:
        s['by_'+field]={f'{lo}-{hi-1}':report([r for r in source if lo<=r[field]<hi],balanced) for lo,hi in bands}
    s['unresolved_decisions']={n:dict(Counter(r[p+'decision'] for r in rows if r['outcome'] not in (m.R,m.E))) for n,p in prefixes.items()}
    # Verify unchanged M004/M005 metrics against the original examination.
    for k in ('first_warning','all_observations','episode_balanced','later_observations'):
        for scope in ('all_resolved','matched_scored'):
            for n in ('M004','M005','baseline'):
                require(s[k][scope][n]==old[k][scope][n],'Original metric parity: '+k+' '+n)
    return s,rows

def self_test(m):
    m.test_comparison()
    r=dict(episode_id='a',candle_index=1,symbol='TEST',direction='SHORT',session='2026-01-01',age=1,available_time_provisional='2026-01-01T10:00:00',training_episodes=20,baseline_score=.5,baseline_decision=m.U,outcome=m.E,lead_minutes=5,score=.2,decision=m.R)
    b=dict(r,score=.5,decision=m.U); c=dict(r,score=.8,decision=m.E)
    s,rows=comparison(m,[r],[b],[c]); x=s['first_warning']
    require(x['unweighted_paired_decision_transitions']['M006_minus_M005']['unknown']['correct']==1,'Transition')
    require(x['deltas']['M006_minus_M005']['brier']<0,'Brier')
    for bad in (dict(c,score=None,decision=m.U),dict(c,baseline_score=.7),dict(c,candle_index=2)):
        try: comparison(m,[r],[b],[bad])
        except ValueError: pass
        else: raise AssertionError('Mismatch accepted')
    print('SELF TEST PASS: triple pairing, original metric parity, transitions, Brier, mismatch rejection')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); a=p.parse_args(); m=engine()
    if a.self_test: self_test(m); return
    base=ROOT/'kiss/results'; out=base/'academy008c_three_generation_examination'
    require(not out.exists(),'Output exists')
    lessons=m.load(base/'academy006c_structural_curriculum','lessons.json'); folds=m.load(base/'academy006c_structural_curriculum','folds.json')
    outputs=[]
    for name,ds,tr,loader in [('M004','academy006b_causal_dataset','academy006d_structural_learning',m.load),('M005','academy007a_direction_relative_dataset','academy007b_direction_relative_learning',m.load5),('M006','academy008a_contextual_structural_dataset','academy008b_contextual_structural_learning',load6)]:
        pred=loader(base/tr,'predictions.json'); models=loader(base/tr,'models.json'); ts=loader(base/tr,'training_summary'); obs=loader(base/ds,'observations.json')
        require((len(pred),len(lessons),len(folds),len(models))==(1401,368,59,56),'Frozen counts')
        require(ts['model']==name and ts['decisions']==dict(Counter(r['decision'] for r in pred)) and sum(r['score'] is not None for r in pred)==1345,'Training summary mismatch')
        outputs.append(m.examine(pred,lessons,obs,folds))
    s,rows=comparison(m,*(o[2] for o in outputs))
    s.update(experiment='ACADEMY-008C',research_only=True,episodes=len(lessons),observations=len(rows),outcomes=dict(Counter(e['outcome'] for e in lessons)),first_decisive={**{n:o[0]['first_decisive']['model'] for n,o in zip(('M004','M005','M006'),outputs)},'baseline':outputs[0][0]['first_decisive']['baseline']},input_sha256={'M004_and_curriculum':m.PINS,'M005':m.M005_PINS,'M006':PINS6,'examination_source':SOURCE_SHA},evaluation_policy='HISTORICAL_DEVELOPMENT_ONLY_NO_REFIT',decision_policy='NO_TRADING_SIGNALS')
    files={'summary.json':s,'observation_audit.json':rows}
    for n,o in zip(('m004','m005','m006'),outputs): files['episode_audit_'+n+'.json']=o[1]; files['errors_'+n+'.json']=o[3]
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        stage=Path(tmp)/'output'; stage.mkdir()
        for name,data in files.items(): (stage/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
        require(not out.exists(),'Output exists'); stage.rename(out)
    print(json.dumps({k:s[k] for k in ('experiment','episodes','observations','outcomes','unresolved_decisions')},indent=2))
    for k in ('first_warning','all_observations','episode_balanced','later_observations'):
        print(k,json.dumps({n:{f:v[f] for f in ('rows','episodes','coverage','selective_accuracy','correct_fraction_all','forced_accuracy_scored','brier','log_loss')} for n,v in s[k]['matched_scored'].items()},indent=2))

if __name__=='__main__': main()
