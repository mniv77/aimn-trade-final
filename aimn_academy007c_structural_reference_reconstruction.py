# aimn_academy007c_structural_reference_reconstruction.py
"""ACADEMY-007C.5D.9: read-only structural reference examination."""
import hashlib
import json
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime

ROOT = Path(__file__).resolve().parent
PINS = {
    'aimn_academy005d_trajectory_dataset.py': '8e19ac40c91a53ec0124c319f5704dfd1e0a39b05d566dda29a9fc396e16c4df',
    'kiss/results/academy005d_trajectory_dataset/features.json': '3fad6dbd2fc5d6d9f7045899035e4909cc511ceeeeaa74906cdc8af444e838ec',
    'kiss/results/academy007a_direction_relative_dataset/observations.json': 'af32d035d271544c6cfd2b1cd75424de0689a67c7e44602a33c1cd7e8b036e04',
    'kiss/results/academy007c_comparative_recognition_examination/observation_audit.json': '2ae5a8243477cff7ec481217cdbc246c0310cd5e4a016c3d15b4bd5c2c52de32',
    'kiss/visual_research/aimn_nvda_candles.json': '020dd41d6a023f236d5bd62e38b98dc2e141a3761280c69aec7ec1c58f0d8f50',
    'kiss/visual_research/aimn_aapl_candles.json': '2a62ca229d2c93618049bb1619aa9772950f71d09d8f59329f54040ef59d2c7e',
}

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def load(name):
    return json.loads((ROOT / name).read_text())

def classify(old, new, close, direction):
    reclaimed = close >= old[1] if direction == 'LONG' else close <= old[1]
    changed = old[0] != new[0]
    if not changed:
        require(reclaimed, 'Unchanged reference remains breached')
        return 'SAME_REFERENCE_RECLAIMED'
    return 'REPLACED_AND_RECLAIMED' if reclaimed else 'REPLACED_NOT_RECLAIMED'

def self_test():
    for direction, prices in [('LONG', (99, 101)), ('SHORT', (101, 99))]:
        bad, good = prices
        assert classify((1,100),(1,100),good,direction) == 'SAME_REFERENCE_RECLAIMED'
        assert classify((1,100),(2,bad),bad,direction) == 'REPLACED_NOT_RECLAIMED'
        assert classify((1,100),(2,bad),good,direction) == 'REPLACED_AND_RECLAIMED'
    print('SELF TEST PASS: mirrored reference classification')

def main():
    self_test()
    for name, pin in PINS.items():
        require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == pin, 'Fingerprint mismatch: '+name)
    import aimn_academy005d_trajectory_dataset as original
    mods = original.engines()
    a,b,c,h,d = mods
    old = load('kiss/results/academy005d_trajectory_dataset/features.json')
    academy = load('kiss/results/academy007a_direction_relative_dataset/observations.json')
    audit = load('kiss/results/academy007c_comparative_recognition_examination/observation_audit.json')
    reconstructed = {}
    for sym in ('NVDA','AAPL'):
        rows = load(f'kiss/visual_research/aimn_{sym.lower()}_candles.json')
        enriched = original.enrich(rows,sym,mods)
        expected = [r for r in old if r['symbol']==sym]
        require(enriched == expected and len(expected)==4680, 'Full feature parity: '+sym)
        local,_ = c.observe(b.observe(a.observe(rows)))
        require(len(local)==4680, 'CL3 count')
        for n in (1,2,5,12,30,77,78,79,156,500,1000,2340,4679):
            prefix,_ = c.observe(b.observe(a.observe(rows[:n])))
            require(prefix == local[:n], 'CL3 prefix parity')
        for i,r in enumerate(local):
            e = expected[i]
            require(r['candle_index']==i and e['candle_index']==i+1, 'Index alignment')
            require(r['candle_time']==e['candle_time'] and r['available_time']==e['available_time_provisional'], 'Time alignment')
            for side in ('peak','trough'):
                t=r['latest_'+side+'_recognition_time']
                require(t is None or datetime.fromisoformat(t)<=datetime.fromisoformat(r['available_time']), 'Future reference')
            reconstructed[(sym,i+1)] = r
    require(len(reconstructed)==9360, 'Reconstruction count')
    refs = {}
    for r in academy:
        key=(r['episode_id'],r['candle_index'])
        require(key not in refs, 'Duplicate observation')
        q=reconstructed[(r['symbol'],r['candle_index'])]
        require(q['candle_time']==r['candle_time'] and q['available_time']==r['available_time_provisional'], 'Academy time alignment')
        side='trough' if r['direction']=='LONG' else 'peak'
        require(r['direction'] in ('LONG','SHORT'), 'Direction')
        breach=q['below_latest_trough' if side=='trough' else 'above_latest_peak']
        require((None if breach is None else int(breach))==r['features']['opposing_reference_breach'], 'Breach parity')
        refs[key]=(r,q,(q['latest_'+side+'_reference_id'],q['latest_'+side+'_price']))
    require(len(refs)==len(audit)==1401, 'Observation count')
    groups=defaultdict(dict)
    seen=set()
    for r in audit:
        key=(r['episode_id'],r['candle_index'])
        require(key in refs and key not in seen, 'Audit key parity')
        seen.add(key)
        e,q,ref=refs[key]
        require(all(r[k]==e[k] for k in ('symbol','direction','available_time_provisional')), 'Audit alignment')
        require(r['age']==e['features']['warning_age'], 'Age parity')
        if r['outcome'] in ('LOCAL_RECOVERY','BROADER_ESCALATION') and r['score'] is not None and r['m005_score'] is not None and r['age'] in (1,2):
            require(r['age'] not in groups[r['episode_id']], 'Duplicate age')
            groups[r['episode_id']][r['age']]=(r,e,q,ref)
    pairs=[g for g in groups.values() if set(g)=={1,2}]
    require(len(pairs)==239,'Pair count')
    counts=defaultdict(Counter)
    all_counts=defaultdict(Counter)
    for g in pairs:
        r1,e1,q1,ref1=g[1]; r2,e2,q2,ref2=g[2]
        require(r1['outcome']==r2['outcome'] and r1['session']==r2['session'] and r2['candle_index']==r1['candle_index']+1,'Pair alignment')
        x=e1['features']['opposing_reference_breach']; y=e2['features']['opposing_reference_breach']
        change=e2['features']['opposing_change_pct']
        movement='RETREAT' if change<0 else 'DETERIORATION' if change>0 else 'UNCHANGED'
        all_counts[(movement,f'{x}->{y}')][r2['outcome']]+=1
        if (x,y)!=(1,0): continue
        require(movement=='RETREAT' and all(v is not None for v in (*ref1,*ref2)), 'Unexpected disappearing breach')
        label=classify(ref1,ref2,q2['close'],r2['direction'])
        counts[label][r2['outcome']]+=1
        print('CASE',r2['episode_id'],label,'old',ref1,'new',ref2,'close',q2['close'],'outcome',r2['outcome'])
    total=sum(sum(v.values()) for v in counts.values())
    require(total==81,'Disappearing breach count')
    require(sum(v['LOCAL_RECOVERY'] for v in counts.values())==45,'Recovery count')
    print('\nFULL MATCHED POPULATION')
    for k,v in sorted(all_counts.items()): print(k,dict(v))
    print('\nREFERENCE RECONSTRUCTION')
    for k,v in sorted(counts.items()): print(k,dict(v),'TOTAL',sum(v.values()))
    print('PASS: 9360 candles, 1401 observations, 239 pairs, 81 disappearing breaches; 26 CL3 prefix checks')

if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--self-test']:
        self_test()
    elif not sys.argv[1:]:
        main()
    else:
        raise SystemExit('Usage: script.py [--self-test]')