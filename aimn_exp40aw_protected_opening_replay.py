#!/usr/bin/env python3
"""EXP40AW: frozen opening signals, existing AA protective exits. Research only."""
import csv
import json
import hashlib
from pathlib import Path
import aimn_exp40am_relative_trajectory_replay as am

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'kiss/results/exp40aw_protected_opening_replay'
EXPECTED = {'JUN_AUG': (19, 13, 5.794335), 'SEP_OCT': (8, 4, -1.825115), 'NOV': (3, 1, -4.025794)}

def write(path, rows):
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

def metrics(vals):
    return dict(trades=len(vals), winners=sum(x>0 for x in vals), losers=sum(x<0 for x in vals), flat=sum(x==0 for x in vals), net_sum_pct=round(sum(vals),6))

def main():
    if OUT.exists(): raise FileExistsError(OUT)
    assert hashlib.sha256((ROOT/'aimn_exp40am_relative_trajectory_replay.py').read_bytes()).hexdigest() == 'f19067752e1a917da0a277a9bf4e363e57632b9fced7eac8ce4f28a0c382b79f'
    am.ab.check_sources()
    assert abs(am.aa.FEE-.2)<1e-12
    report={'research_only':True,'notes':['Historical discovery only. No orders or strategy changes.', 'First session per source excluded, exactly as AV. Same opening signals, next-open fills.', 'AV fixed exit uses entry-denominator return; AA uses inverse-price return. Both reported for comparison.', 'AA may exit later than 30 minutes. Existing protective parameters unchanged. Intrabar execution assumptions retained.'], 'periods':{}}
    prior=[]; allrows=[]; outputs={}
    for period,src,sha,n,*rest in am.ae.ad.SETS:
        data=am.m.load(src,sha)
        am.v.validate_rows(data,n,data[0]['timestamp'],data[-1]['timestamp'])
        warm=am.m.load(am.m.WARM,'d038f8c34226810c0ef397fee3a393c2757535f12e5243da7f35674ac548d3ec') if period=='NOV' else prior
        rows=warm+data; prior=rows; offset=len(warm)
        assert [r['timestamp'] for r in rows]==sorted({r['timestamp'] for r in rows})
        signals={}; baseline={}
        for i,r in enumerate(data):
            if i==0 or r['timestamp'][11:16]!='09:30': continue
            if not (r['open']>data[i-1]['close'] and r['close']<r['open']): continue
            assert data[i+5]['timestamp']==r['timestamp'][:10]+' 09:55:00'
            assert data[i+1]['timestamp']==r['timestamp'][:10]+' 09:35:00'
            entry=data[i+1]['open']; exit=data[i+5]['close']
            signals[offset+i]=dict(detector='AW_OPEN_GAP_UP_BEARISH',gap_pct=100*(r['open']/data[i-1]['close']-1),first_body_pct=100*(r['close']/r['open']-1))
            baseline[r['timestamp']]=dict(av_net_pct=100*(1-exit/entry)-.2,av_inverse_net_pct=100*(entry/exit-1)-.2)
        ref=metrics([r['av_net_pct'] for r in baseline.values()]); assert (ref['trades'],ref['winners'],ref['net_sum_pct'])==EXPECTED[period],(period,ref)
        trades,ev,op,audit=am.aa.replay(rows,True,lambda i:(True,dict(signals[i])),True,True,True,warning='bullish_upper_close',entry_detector=lambda i:i in signals,supplemental='higher_high')
        assert op is None
        assert len(trades)==len(signals)==len(audit)
        assert set(baseline)=={r['signal_time'] for r in trades}
        for t in trades:
            assert not t['overnight'] and t['entry_time']==t['signal_time'][:10]+' 09:35:00'
            assert t['exit_time'][:10]==t['entry_time'][:10]
            t.update(baseline[t['signal_time']]); t['aw_entry_denominator_net_pct']=100*(1-t['exit_price']/t['entry_price'])-.2
            t['delta_inverse_pct']=t['net_pnl_pct']-t['av_inverse_net_pct']
            t['period']=period
        allrows.extend(trades); outputs[period]=(trades,audit)
        report['periods'][period]=dict(AV=ref,AW=metrics([t['net_pnl_pct'] for t in trades]),AW_entry_denominator=metrics([t['aw_entry_denominator_net_pct'] for t in trades]),events=ev)
        print(period,'AV PARITY PASSED',json.dumps(report['periods'][period]))
    report['combined']={key:metrics([t[field] for t in allrows]) for key,field in [('AV','av_net_pct'),('AV_inverse','av_inverse_net_pct'),('AW','net_pnl_pct'),('AW_entry_denominator','aw_entry_denominator_net_pct')]}
    OUT.mkdir(parents=True,exist_ok=False)
    for period,(trades,audit) in outputs.items():
        write(OUT/f'{period}_trades.csv',trades); write(OUT/f'{period}_candidates.csv',audit)
    write(OUT/'all_trade_comparison.csv',allrows)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('COMBINED',json.dumps(report['combined'],indent=2)); print('NOVEMBER 23',*[t for t in allrows if t['signal_time'].startswith('2026-11-23')]); print('Saved:',OUT); print('NO ORDERS OR STRATEGY CHANGES')

if __name__=='__main__': main()
