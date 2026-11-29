#!/usr/bin/env python3
"""EXP40AZ: paired opening replay, historical discovery only."""
import csv, json, hashlib
from pathlib import Path
import aimn_exp40aw_protected_opening_replay as aw
am=aw.am
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'kiss/results/exp40az_two_candle_opening_replay'
EXPECTED={'JUN_AUG':(19,10),'SEP_OCT':(8,4),'NOV':(3,3)}

def confirmed(a,b):
    return all(b[k]<a[k] for k in ('high','low','close'))

def replay(rows, signals):
    t,ev,op,a=am.aa.replay(rows,True,lambda i:(True,dict(signals[i])),True,True,True,warning='bullish_upper_close',entry_detector=lambda i:i in signals,supplemental='higher_high')
    assert op is None and len(t)==len(a)==len(signals)
    assert {r['signal_time'] for r in t}=={rows[i]['timestamp'] for i in signals}
    assert all(not r['overnight'] and r['entry_time'][:10]==r['signal_time'][:10] for r in t)
    return t,a

def net(t): return 100*(1-t['exit_price']/t['entry_price'])-.2

def read(path):
    with path.open(newline='') as f: return list(csv.DictReader(f))

def main():
    if OUT.exists(): raise FileExistsError(OUT)
    am.ab.check_sources()
    assert hashlib.sha256((ROOT/'aimn_exp40am_relative_trajectory_replay.py').read_bytes()).hexdigest()=='f19067752e1a917da0a277a9bf4e363e57632b9fced7eac8ce4f28a0c382b79f'
    assert abs(am.aa.FEE-.2)<1e-12
    prior=[]; outputs={}; comparisons=[]
    report=dict(research_only=True,notes=['All periods historical discovery. No orders or production changes.', 'AZ0 exact AW trade parity; AZ1 requires lower high, low and close on second completed bar, entry at third open.', 'Matched AZ0 subset is retrospective diagnostic only, not an executable rule. No change to AA exits.', 'Entry-denominator returns for all comparisons; inverse-price returns also retained in trade files. Sums not portfolio returns.'],periods={})
    for period,src,sha,n,*rest in am.ae.ad.SETS:
        data=am.m.load(src,sha); am.v.validate_rows(data,n,data[0]['timestamp'],data[-1]['timestamp'])
        warm=am.m.load(am.m.WARM,'d038f8c34226810c0ef397fee3a393c2757535f12e5243da7f35674ac548d3ec') if period=='NOV' else prior
        rows=warm+data; prior=rows; offset=len(warm)
        assert [r['timestamp'] for r in rows]==sorted({r['timestamp'] for r in rows})
        s0={}; s1={}
        for i,r in enumerate(data):
            if not i or r['timestamp'][11:16]!='09:30' or not (r['open']>data[i-1]['close'] and r['close']<r['open']): continue
            assert data[i+1]['timestamp']==r['timestamp'][:10]+' 09:35:00' and data[i+2]['timestamp']==r['timestamp'][:10]+' 09:40:00'
            s0[offset+i]=dict(detector='AW_OPEN_GAP_UP_BEARISH',gap_pct=100*(r['open']/data[i-1]['close']-1),first_body_pct=100*(r['close']/r['open']-1))
            if confirmed(r,data[i+1]): s1[offset+i+1]=dict(detector='AZ_TWO_CANDLE',original_warning=r['timestamp'])
        assert (len(s0),len(s1))==EXPECTED[period]
        t0,a0=replay(rows,s0); t1,a1=replay(rows,s1)
        ref=read(aw.OUT/f'{period}_trades.csv')
        assert len(ref)==len(t0)
        for old,new in zip(ref,t0):
            assert all(str(val)==old[key] for key,val in new.items()),(period,new,old)
        assert all(t['entry_time'][11:16]=='09:35' for t in t0) and all(t['entry_time'][11:16]=='09:40' for t in t1)
        byday={t['signal_time'][:10]:t for t in t1}; assert len(byday)==len(t1)
        local=[]
        for t in t0:
            day=t['signal_time'][:10]; z=byday.get(day)
            local.append(dict(period=period,date=day,confirmed=z is not None,az0_entry=t['entry_price'],az0_exit=t['exit_price'],az0_reason=t['exit_reason'],az0_net=net(t),az1_entry=z['entry_price'] if z else None,az1_exit=z['exit_price'] if z else None,az1_reason=z['exit_reason'] if z else '',az1_net=net(z) if z else None,paired_delta=net(z)-net(t) if z else None))
        comparisons+=local; outputs[period]=(t0,a0,t1,a1)
        report['periods'][period]=summarize(local)
        print(period,'AW EXACT PARITY PASSED',json.dumps(report['periods'][period]))
    report['combined']=summarize(comparisons)
    OUT.mkdir(parents=True,exist_ok=False)
    for period,(t0,a0,t1,a1) in outputs.items():
        for name,rr in [('AZ0_trades',t0),('AZ0_candidates',a0),('AZ1_trades',t1),('AZ1_candidates',a1)]: aw.write(OUT/f'{period}_{name}.csv',rr)
    aw.write(OUT/'paired_comparison.csv',comparisons)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('COMBINED',json.dumps(report['combined'],indent=2)); print('NOVEMBER 23',*[r for r in comparisons if r['date']=='2026-11-23']); print('Saved:',OUT); print('NO ORDERS OR STRATEGY CHANGES')

def summarize(rr):
    matched=[r for r in rr if r['confirmed']]
    return dict(AZ0=aw.metrics([r['az0_net'] for r in rr]),AZ0_matched_diagnostic=aw.metrics([r['az0_net'] for r in matched]),AZ1=aw.metrics([r['az1_net'] for r in matched]),AZ0_excluded_diagnostic=aw.metrics([r['az0_net'] for r in rr if not r['confirmed']]),paired_delta_pct=round(sum(r['paired_delta'] for r in matched),6),extra_cost_AZ1={str(c):round(sum(r['az1_net']-c for r in matched),6) for c in (.02,.05,.10)})

if __name__=='__main__': main()
