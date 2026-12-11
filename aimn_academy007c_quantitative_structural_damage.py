# aimn_academy007c_quantitative_structural_damage.py
"""Read-only historical structural damage examination; no training or signals."""
import hashlib
from collections import defaultdict, Counter
from statistics import median
from datetime import datetime
import aimn_academy007c_structural_reference_reconstruction as prior


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def distance(close, reference, direction):
    require(direction in ('LONG', 'SHORT') and reference > 0, 'Invalid reference')
    return (1 if direction == 'LONG' else -1) * 100 * (close-reference)/reference


def self_test():
    assert distance(99,100,'LONG') == distance(101,100,'SHORT') == -1
    assert distance(101,100,'LONG') == distance(99,100,'SHORT') == 1
    assert distance(100,100,'LONG') == 0
    print('SELF TEST PASS: mirrored signed reference distances')


def main():
    self_test()
    require(hashlib.sha256(prior.ROOT.joinpath(prior.__file__).read_bytes()).hexdigest() == '44c3fc53720df03b7920a70d825e40d611d263de47730ed082618b8ffb43d9e3', 'Reconstruction fingerprint mismatch')
    for name,pin in prior.PINS.items():
        require(hashlib.sha256((prior.ROOT/name).read_bytes()).hexdigest()==pin,'Fingerprint mismatch: '+name)
    import aimn_academy005d_trajectory_dataset as original
    mods=original.engines(); a,b,c,h,d=mods
    old=prior.load('kiss/results/academy005d_trajectory_dataset/features.json')
    academy=prior.load('kiss/results/academy007a_direction_relative_dataset/observations.json')
    audit=prior.load('kiss/results/academy007c_comparative_recognition_examination/observation_audit.json')
    reconstructed={}
    for sym in ('NVDA','AAPL'):
        rows=prior.load(f'kiss/visual_research/aimn_{sym.lower()}_candles.json')
        expected=[r for r in old if r['symbol']==sym]
        require(original.enrich(rows,sym,mods)==expected and len(expected)==4680,'Feature parity')
        local,_=c.observe(b.observe(a.observe(rows)))
        require(len(local)==4680,'CL3 count')
        for n in (1,2,5,12,30,77,78,79,156,500,1000,2340,4679):
            prefix,_=c.observe(b.observe(a.observe(rows[:n])))
            require(prefix==local[:n],'Prefix parity')
        for i,(q,e) in enumerate(zip(local,expected)):
            require(q['candle_index']==i and e['candle_index']==i+1 and q['candle_time']==e['candle_time'] and q['available_time']==e['available_time_provisional'],'Candle alignment')
            for side in ('peak','trough'):
                t=q['latest_'+side+'_recognition_time']
                require(t is None or datetime.fromisoformat(t)<=datetime.fromisoformat(q['available_time']),'Future reference')
            reconstructed[sym,i+1]=q
    require(len(reconstructed)==9360,'Candle count')
    refs={}
    for r in academy:
        key=r['episode_id'],r['candle_index']; q=reconstructed[r['symbol'],r['candle_index']]
        require(key not in refs and q['candle_time']==r['candle_time'] and q['available_time']==r['available_time_provisional'],'Observation alignment')
        require(r['direction'] in ('LONG','SHORT'),'Direction')
        side='trough' if r['direction']=='LONG' else 'peak'
        breach=q['below_latest_trough' if side=='trough' else 'above_latest_peak']
        require((None if breach is None else int(breach))==r['features']['opposing_reference_breach'],'Breach parity')
        refs[key]=(r,q,(q['latest_'+side+'_reference_id'],q['latest_'+side+'_price']))
    require(len(refs)==len(audit)==1401,'Observation count')
    groups=defaultdict(dict); seen=set()
    for r in audit:
        key=r['episode_id'],r['candle_index']; e,q,ref=refs[key]
        require(key not in seen and all(r[k]==e[k] for k in ('symbol','direction','available_time_provisional')) and r['age']==e['features']['warning_age'],'Audit alignment'); seen.add(key)
        if r['outcome'] in ('LOCAL_RECOVERY','BROADER_ESCALATION') and r['score'] is not None and r['m005_score'] is not None and r['age'] in (1,2):
            require(r['age'] not in groups[r['episode_id']],'Duplicate age'); groups[r['episode_id']][r['age']]=(r,e,q,ref)
    pairs=[g for g in groups.values() if set(g)=={1,2}]; require(len(pairs)==239,'Pair count')
    results=defaultdict(list); classifications=Counter()
    for g in pairs:
        r1,e1,q1,ref1=g[1]; r2,e2,q2,ref2=g[2]
        require(r1['outcome']==r2['outcome'] and r1['session']==r2['session'] and r2['candle_index']==r1['candle_index']+1,'Pair alignment')
        f1,f2=e1['features'],e2['features']; x,y=f1['opposing_reference_breach'],f2['opposing_reference_breach']; change=f2['opposing_change_pct']; direction=r2['direction']
        movement='RETREAT' if change<0 else 'DETERIORATION' if change>0 else 'UNCHANGED'
        v=dict(original_distance=None,reference_displacement=None,max_damage=None,recovery_fraction=None,breach_seen=None,damage_recovery_interaction=None)
        if x==1 or y==1: v['breach_seen']=1
        elif x==y==0: v['breach_seen']=0
        if ref1[1] is not None:
            d1=distance(q1['close'],ref1[1],direction); d2=distance(q2['close'],ref1[1],direction)
            v['original_distance']=d2; v['max_damage']=max(0,-d1,-d2)
            if ref2[1] is not None: v['reference_displacement']=distance(ref2[1],ref1[1],direction)
        maximum=f2['warning_max_opposing_pct']; retreat=f2['retreat_from_max_pct']
        if maximum is not None and maximum>0 and retreat is not None:
            ratio=retreat/maximum; require(0<=ratio<=1.000001,'Recovery ratio'); v['recovery_fraction']=ratio
            if v['max_damage'] is not None: v['damage_recovery_interaction']=v['max_damage']*ratio
        outcome=r2['outcome']; results['ALL',outcome].append(v); results[movement,outcome].append(v)
        if (x,y)==(1,0):
            require(movement=='RETREAT' and all(z is not None for z in (*ref1,*ref2)),'Unexpected disappearing breach')
            label=prior.classify(ref1,ref2,q2['close'],direction); classifications[label,outcome]+=1
            results['DISAPPEARING_BREACH',outcome].append(v); results[label,outcome].append(v)
    require(classifications==Counter({('REPLACED_AND_RECLAIMED','LOCAL_RECOVERY'):19,('REPLACED_AND_RECLAIMED','BROADER_ESCALATION'):14,('REPLACED_NOT_RECLAIMED','LOCAL_RECOVERY'):26,('REPLACED_NOT_RECLAIMED','BROADER_ESCALATION'):22}),'Classification parity')
    print('CLASSIFICATIONS:',dict(classifications))
    for (group,outcome),cases in sorted(results.items()):
        print('\n',group,outcome,'N:',len(cases))
        for name in cases[0]:
            vals=[v[name] for v in cases if v[name] is not None]
            print(name,'available:',len(vals),'median:',round(median(vals),6) if vals else None)
    print('PASS: 9360 candles, 1401 observations, 239 pairs, 81 disappearing breaches, 26 prefix checks')


if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--self-test']: self_test()
    elif not sys.argv[1:]: main()
    else: raise SystemExit('Usage: script.py [--self-test]')
