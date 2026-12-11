# aimn_academy008a_contextual_structural_dataset.py
"""Research-only M006 causal educational expansion; no fitting or signals."""
import hashlib, json, math, tempfile, os, sys
from pathlib import Path
from collections import Counter
from datetime import datetime
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'kiss/results/academy007a_direction_relative_dataset'
OUT=ROOT/'kiss/results/academy008a_contextual_structural_dataset'
PINS={'observations.json':'af32d035d271544c6cfd2b1cd75424de0689a67c7e44602a33c1cd7e8b036e04','summary.json':'b637794a2730665bac613aabb24d08b880a838bab35c4b960e5536ffdb8c7259','availability.json':'61078f73439478cc698233f09289bcfd831e230ac75003718fbf897ab1ae4cd6','targets.json':'bdf6d2b36de87e706a8fe6b830b85221c1580a2ffa1f13bffbefd431473371d3','lessons.json':'443d2cdac046f2cccec623f8487f315ebcfea410ccaa54917daa9ebadf7b733c','folds.json':'780b19441acf63f526e520e4de7611bb2a0884acbcbe423bd180b8d4aee272e4'}
EXTRA='original_reference_distance reference_displacement max_structural_damage recovery_fraction persistent_breach_memory damage_recovery_interaction'.split()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def checked(p,sha):
    b=p.read_bytes(); require(hashlib.sha256(b).hexdigest()==sha,'Fingerprint: '+str(p)); return b
def transform(rows,refs):
    states={}; out=[]
    for r in rows:
        f=r['features']; eid=r['episode_id']; age=f['warning_age']; direction=r['direction']
        require(direction in ('LONG','SHORT'),'Direction')
        q=refs[r['symbol'],r['candle_index']]; close,ref,breach=q
        require(breach==f['opposing_reference_breach'],'Breach parity')
        require(math.isfinite(close) and close>0 and (ref is None or math.isfinite(ref) and ref>0),'Price')
        if eid not in states:
            require(age==1,'Onset'); anchor=ref; damage=None; memory=0; missing=False
        else:
            prev,anchor,damage,memory,missing=states[eid]
            require(age==prev['features']['warning_age']+1 and r['candle_index']==prev['candle_index']+1 and r['symbol']==prev['symbol'] and direction==prev['direction'] and r['candle_time'][:10]==prev['candle_time'][:10],'Continuity')
        require(breach in (None,0,1),'Breach value')
        missing=missing or breach is None; memory=max(memory,breach or 0)
        def dist(p): return (1 if direction=='LONG' else -1)*100*(p-anchor)/anchor
        d=dist(close) if anchor is not None else None
        displacement=dist(ref) if anchor is not None and ref is not None else None
        if d is not None: damage=max(0,damage or 0,-d)
        maximum=f['warning_max_opposing_pct']; retreat=f['retreat_from_max_pct']
        ratio=retreat/maximum if maximum is not None and maximum>0 and retreat is not None else None
        require(ratio is None or 0<=ratio<=1.000001,'Recovery ratio')
        values=[d,displacement,damage,ratio,1 if memory else None if missing else 0,damage*ratio if damage is not None and ratio is not None else None]
        require(all(v is None or math.isfinite(v) for v in values),'Nonfinite')
        require(not set(EXTRA)&set(f),'Feature collision')
        out.append({**r,'features':{**f,**dict(zip(EXTRA,values))}})
        states[eid]=(r,anchor,damage,memory,missing)
    return out

def self_test():
    def run(direction,prices,refs0,breaches):
        rows=[]; refs={}
        for i,(p,a,b) in enumerate(zip(prices,refs0,breaches),1):
            rows.append(dict(episode_id='test',symbol='T',direction=direction,candle_index=i,candle_time='2026-06-04',features=dict(warning_age=i,opposing_reference_breach=b,warning_max_opposing_pct=1,retreat_from_max_pct=.5)))
            refs['T',i]=(p,a,b)
        out=transform(rows,refs)
        for n in range(1,len(rows)+1): require(transform(rows[:n],refs)==out[:n],'Synthetic prefix')
        return [tuple(r['features'][k] for k in EXTRA) for r in out]
    a=run('LONG',[99,98,101],[100,98,98],[1,0,0]); b=run('SHORT',[101,102,99],[100,102,102],[1,0,0]); require(a==b,'Mirror')
    require(a[-1]==(1,-2,2,.5,1,1),'Memory')
    c=run('LONG',[99,98,101],[None,98,98],[None,0,1]); require(c[1][:3]==(None,None,None) and c[1][4] is None and c[2][4]==1,'Missing anchor')
    print('SELF TEST PASS: mirrored memory, missing anchor, persistent damage, prefix parity')

def main():
    self_test(); require(not OUT.exists(),'Output already exists')
    data={k:json.loads(checked(SRC/k,v)) for k,v in PINS.items()}
    checked(ROOT/'aimn_academy007a_direction_relative_dataset.py','767495b191c3d59ee42be80e5e12f704559e90317dd6494f3af1a4f95ec80803')
    checked(ROOT/'aimn_academy007c_structural_reference_reconstruction.py','44c3fc53720df03b7920a70d825e40d611d263de47730ed082618b8ffb43d9e3')
    import aimn_academy007a_direction_relative_dataset as base
    import aimn_academy007c_structural_reference_reconstruction as prior
    for name,pin in prior.PINS.items(): checked(ROOT/name,pin)
    import aimn_academy005d_trajectory_dataset as original
    mods=original.engines(); a,b,c,h,d=mods
    old=prior.load('kiss/results/academy005d_trajectory_dataset/features.json'); rows=data['observations.json']; refs={}; reconstructed={}
    for sym in ('NVDA','AAPL'):
        candles=prior.load(f'kiss/visual_research/aimn_{sym.lower()}_candles.json'); expected=[r for r in old if r['symbol']==sym]
        require(original.enrich(candles,sym,mods)==expected and len(expected)==4680,'Feature parity')
        local,_=c.observe(b.observe(a.observe(candles))); require(len(local)==4680,'CL3 count')
        for n in (1,2,5,12,30,77,78,79,156,500,1000,2340,4679):
            prefix,_=c.observe(b.observe(a.observe(candles[:n]))); require(prefix==local[:n],'CL3 prefix')
        for i,(q,e) in enumerate(zip(local,expected)):
            require(q['candle_index']==i and e['candle_index']==i+1 and q['candle_time']==e['candle_time'] and q['available_time']==e['available_time_provisional'],'Alignment')
            for side in ('peak','trough'):
                t=q['latest_'+side+'_recognition_time']; require(t is None or datetime.fromisoformat(t)<=datetime.fromisoformat(q['available_time']),'Future reference')
            reconstructed[sym,i+1]=q
    for r in rows:
        key=r['symbol'],r['candle_index']; q=reconstructed[key]; require(key not in refs and q['candle_time']==r['candle_time'] and q['available_time']==r['available_time_provisional'],'Observation alignment')
        side='trough' if r['direction']=='LONG' else 'peak'; breach=q['below_latest_trough' if side=='trough' else 'above_latest_peak']; refs[key]=(q['close'],q['latest_'+side+'_price'],None if breach is None else int(breach))
    out=transform(rows,refs); targets=data['targets.json']; folds=data['folds.json']; base.validate(out,targets,data['availability.json'],data['lessons.json'],folds)
    require(len(out)==1401 and len(targets)==368 and len(folds)==59,'Counts')
    outcomes=Counter(t['outcome'] for t in targets); require(outcomes=={'LOCAL_RECOVERY':162,'BROADER_ESCALATION':193,'UNRESOLVED_SESSION_END':13},'Outcomes')
    keys=data['summary.json']['feature_names']+EXTRA
    for r,s in zip(rows,out): require(list(s['features'])==keys and all(s['features'][k]==v for k,v in r['features'].items()),'Original feature parity')
    for n in range(1,len(out)+1,100): require(transform(rows[:n],refs)==out[:n],'Memory prefix')
    summary=dict(experiment='ACADEMY-008A',research_only=True,model_trained=False,episodes=368,recognition_observations=1401,session_folds=59,feature_count=len(keys),feature_names=keys,missing_counts={k:sum(r['features'][k] is None for r in out) for k in keys},outcomes=outcomes,input_sha256=PINS,reference_input_sha256=prior.PINS,timestamp_policy='PROVISIONAL_SOURCE_COORDINATES_PLUS_5_MINUTES',decision_policy='NO_TRADING_SIGNALS',design_policy='ONSET_REFERENCE_FIXED; COMPLETED_WARNING_OBSERVATIONS_ONLY; UNKNOWN_ANCHOR_NEVER_BACKFILLED')
    OUT.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT.parent) as tmp:
        stage=Path(tmp)/'results'; stage.mkdir()
        for name,obj in [('observations',out),('summary',summary)]: (stage/(name+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        for name in ('targets.json','availability.json','lessons.json','folds.json'): (stage/name).write_bytes(checked(SRC/name,PINS[name]))
        require(not OUT.exists(),'Output appeared'); os.rename(stage,OUT)
    print(json.dumps(summary,indent=2)); print('PASS: 9360 candles, 1401 observations, 368 episodes, 59 folds, 29 features')
if __name__=='__main__':
    if sys.argv[1:]==['--self-test']: self_test()
    elif not sys.argv[1:]: main()
    else: raise SystemExit('Usage: script.py [--self-test]')
