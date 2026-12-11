#!/usr/bin/env python3
"""EXP40CG: independent historical structural exits; no orders."""
import csv, datetime as dt, hashlib, json
from pathlib import Path
import aimn_exp40cd_protected_transition_replay as cd
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'kiss/results/exp40cg_structural_protection_replay'
CD=ROOT/'kiss/results/exp40cd_protected_transition_replay'
SHA='cbaca8b38e3fda5bcc0b947d6090604ad94f1c032c0d0613eed47ed825fce739'
require=cd.require

def simulate(m,i,variant,rsi_at,fee,stop,trail):
    if variant=='CG0':
        return dict(cd.simulate(m,i,'CD2',rsi_at,fee,stop,trail),variant=variant)
    entry=m[i]['open']; best=entry; covered=False; pending=None
    boundary=m[i-1 if variant=='CG1' else i-2]['high']
    def finish(j,price,reason,phase):
        return dict(date=m[i]['timestamp'][:10],variant=variant,signal_time=m[i-1]['timestamp'],entry_time=m[i]['timestamp'],entry_price=entry,exit_time=m[j]['timestamp'],exit_price=price,exit_reason=reason,exit_phase=phase,net_pnl_pct=round(100*(1-price/entry)-fee,8),inverse_net_pnl_pct=round(100*(entry/price-1)-fee,8),best_completed_close_pct=round(100*(1-best/entry),8))
    for j in range(i,31):
        b=m[j]
        if pending or j==30:
            return finish(j,b['open'],pending or 'TIME_1000','OPEN')
        level=entry*(1+stop)
        if b['high']>=level:
            return finish(j,max(b['open'],level),'STOP_LOSS','OPEN_GAP' if b['open']>=level else 'INTRABAR')
        best=min(best,b['close']); covered=covered or b['close']<entry*(1-fee/100)
        available=(dt.datetime.fromisoformat(b['timestamp'])+dt.timedelta(minutes=1)).isoformat(sep=' ')
        rsi=rsi_at.get(available)
        if rsi is not None and rsi>80: pending='RSI_EMERGENCY'
        elif cd.aligned(m[j-1],b,True) and covered: pending='PROFIT_AWARE_UUU'
        elif b['close']>boundary: pending='STRUCTURAL_INVALIDATION'
    raise ValueError('Unclosed position')

def main():
    import aimn_exp40am_relative_trajectory_replay as am
    require(not OUT.exists(),'Refusing overwrite: '+str(OUT))
    require(hashlib.sha256(Path(cd.__file__).read_bytes()).hexdigest()==SHA,'CD engine fingerprint mismatch')
    fee,stop,trail=am.aa.FEE,am.aa.STOP,am.aa.TRAIL
    require((fee,stop,trail)==(.2,.015,.005),'Frozen parameters changed')
    loaded=[]
    for name,sha in cd.SOURCES.items():
        raw=(cd.DATA/name).read_bytes(); require(hashlib.sha256(raw).hexdigest()==sha,'Fingerprint mismatch '+name); loaded.append(json.loads(raw))
    five,sessions=loaded
    require(len(five)==4680 and len(sessions)==60,'Cohort mismatch')
    require([b['timestamp'] for b in five]==sorted({b['timestamp'] for b in five}),'5m order mismatch')
    rsi=am.aa.base.rsi_wilder([b['close'] for b in five]); require(len(rsi)==len(five),'RSI mismatch')
    rsi_at={(dt.datetime.fromisoformat(b['timestamp'])+dt.timedelta(minutes=5)).isoformat(sep=' '):v for b,v in zip(five,rsi)}
    refs=[r for r in csv.DictReader((CD/'trades.csv').open(newline='')) if r['variant']=='CD2']
    require(len(refs)==13 and len({r['date'] for r in refs})==13,'CD2 reference count mismatch')
    expected={r['date']:r for r in refs}
    days={}; previous={}; prev=None
    for b in five: days.setdefault(b['timestamp'][:10],[]).append(b)
    for day in sorted(days): previous[day]=prev; prev=days[day][-1]['close']
    output=[]; cohort=[]; paired=[]
    for s in sorted(sessions,key=lambda s:s['date']):
        day=s['date']; m=s['minutes'][:31]; p=previous[day]
        require(len(m)==31 and [b['timestamp'] for b in m]==[(dt.datetime.fromisoformat(day+' 09:30:00')+dt.timedelta(minutes=j)).isoformat(sep=' ') for j in range(31)],'Minute alignment '+day)
        for j in range(6):
            g=m[j*5:j*5+5]; b=days[day][j]
            agg=dict(open=g[0]['open'],high=max(x['high'] for x in g),low=min(x['low'] for x in g),close=g[-1]['close'],volume=sum(x['volume'] for x in g))
            require(all(abs(v-b[k])<1e-8 for k,v in agg.items()),'OHLCV mismatch '+day)
        if p is None or (m[0]['open']>p and m[4]['close']<m[0]['open']): continue
        if max(range(5),key=lambda j:m[j]['high'])!=4: continue
        cohort.append(day)
        signal=next((j for j in range(5,9) if cd.aligned(m[j-1],m[j],False)),None)
        if signal is None: continue
        require(day in expected,'Unexpected signal '+day)
        ts=[simulate(m,signal+1,v,rsi_at,fee,stop,trail) for v in ('CG0','CG1','CG2')]
        for k,v in ts[0].items():
            if k=='variant': continue
            ref=expected[day][k]
            require(abs(float(ref)-v)<1e-8 if isinstance(v,(int,float)) else ref==v,'CD2 parity mismatch '+day+' '+k)
        output.extend(ts)
        paired.append(dict(date=day,signal_time=ts[0]['signal_time'],signal_high=m[signal]['high'],preceding_high=m[signal-1]['high'],**{t['variant']+'_net':t['net_pnl_pct'] for t in ts},**{t['variant']+'_exit':t['exit_reason'] for t in ts},**{t['variant']+'_exit_time':t['exit_time'] for t in ts},CG1_minus_CG0=round(ts[1]['net_pnl_pct']-ts[0]['net_pnl_pct'],8),CG2_minus_CG0=round(ts[2]['net_pnl_pct']-ts[0]['net_pnl_pct'],8)))
    require(len(cohort)==15 and len(output)==39 and {r['date'] for r in output}==set(expected),'Cohort parity mismatch')
    report=dict(experiment='EXP40CG',source_hashes=cd.SOURCES,cd_engine_sha256=SHA,cd2_exact_parity=True,late_peak_sessions=15,entries=13,parameters=dict(fee_pct=fee,stop=stop,rsi_rescue_above=80),results={v:cd.metrics([r for r in output if r['variant']==v]) for v in ('CG0','CG1','CG2')},notes=['Selected historical discovery cohort; structural boundaries chosen after prior outcome inspection. No independent validation.','CG1/CG2 add a strict completed close above the fixed signal/preceding high respectively. Next-minute open execution.','Existing CD2 stop, RSI and profit-aware UUU retained; no trailing. RSI then UUU then structural invalidation priority for simultaneous close signals.','Simple price net return retained for parity; inverse return also reported. 10:00 open fallback. No slippage beyond stop gap model. No orders or production edits.'])
    OUT.mkdir(parents=True,exist_ok=False)
    for name,rows in [('trades.csv',output),('paired_comparison.csv',paired)]:
        with (OUT/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('EXACT CG0/CD2 TRADE-LEVEL PARITY PASSED.'); print(json.dumps(report,indent=2)); print('Saved:',OUT)

if __name__=='__main__': main()
