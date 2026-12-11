#!/usr/bin/env python3
"""EXP40CD: historical late-peak DDD entry, protected exit comparison. No orders."""
import csv
import datetime as dt
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'instance/exp40bq_matched_feed_data'
OUT = ROOT / 'kiss/results/exp40cd_protected_transition_replay'
SOURCES = {
    'nvda_jun_aug_2026_5m_iex.json': '77f8abdd98898dbe42710cd0291abf1f119193e92a6738284a4fe05b6f2e53d1',
    'full_session_minutes.json': '438911b3b304a6d5d600a0539f068d27b78e0ca0d7bd6c7944875ad50b51a915',
}
# Date-level reference returns reported in steps 630–632 (rounded to 4 decimals).
REF = {
    '06-29': (-.3185,.1350), '06-30': (.0481,.0481),
    '07-07': (-.1168,.0339), '07-10': (-.2392,-.2392),
    '07-13': (.4653,.4653), '07-15': (.0258,.0258),
    '07-22': (-.6799,-.8883), '07-24': (-.2337,.4456),
    '07-29': (-.2662,-.2662), '07-31': (-.4538,.0639),
    '08-06': (-.4154,-.0833), '08-07': (-.3442,-.3329),
    '08-25': (-.2142,-1.0242),
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def aligned(a,b,up):
    return all((b[k]>a[k] if up else b[k]<a[k]) for k in ('high','low','close'))

def simulate(m,i,variant,rsi_at,fee,stop,trail):
    entry=m[i]['open']; trough=entry; covered=False
    pending=None; best_close=entry
    protected=variant in ('CD2','CD3')
    def finish(j,price,reason,phase):
        return dict(date=m[i]['timestamp'][:10],variant=variant,
                    signal_time=m[i-1]['timestamp'],entry_time=m[i]['timestamp'],
                    entry_price=entry,exit_time=m[j]['timestamp'],exit_price=price,
                    exit_reason=reason,exit_phase=phase,
                    net_pnl_pct=round(100*(1-price/entry)-fee,8),
                    inverse_net_pnl_pct=round(100*(entry/price-1)-fee,8),
                    best_completed_close_pct=round(100*(1-best_close/entry),8))
    for j in range(i,31):
        b=m[j]; stamp=b['timestamp']
        # Scheduled market exit at open, before evaluating current bar range.
        if pending or j==30:
            return finish(j,b['open'],pending or 'TIME_1000','OPEN')
        if protected:
            levels=[(entry*(1+stop),'STOP_LOSS')]
            if variant=='CD3': levels.append((trough*(1+trail),'TRAILING_REVERSE'))
            level,reason=min(levels,key=lambda x:x[0])
            if b['high']>=level:
                return finish(j,max(b['open'],level),reason,'OPEN_GAP' if b['open']>=level else 'INTRABAR')
        # Only survived, completed minutes can update trailing or profit state.
        trough=min(trough,b['low']); best_close=min(best_close,b['close'])
        covered=covered or b['close']<entry*(1-fee/100)
        available=(dt.datetime.fromisoformat(stamp)+dt.timedelta(minutes=1)).isoformat(sep=' ')
        rsi=rsi_at.get(available)
        if protected and rsi is not None and rsi>80:
            pending='RSI_EMERGENCY'
        elif aligned(m[j-1],b,True) and (variant=='CD0' or covered):
            pending='UUU' if variant=='CD0' else 'PROFIT_AWARE_UUU'
    raise ValueError('Unclosed position')

def metrics(rows):
    v=[r['net_pnl_pct'] for r in rows]
    return dict(trades=len(v),winners=sum(x>0 for x in v),losers=sum(x<0 for x in v),flat=sum(x==0 for x in v),net_sum_pct=round(sum(v),6),inverse_net_sum_pct=round(sum(r['inverse_net_pnl_pct'] for r in rows),6),exits={k:sum(r['exit_reason']==k for r in rows) for k in sorted({r['exit_reason'] for r in rows})})

def main():
    import aimn_exp40am_relative_trajectory_replay as am
    require(not OUT.exists(),'Refusing overwrite: '+str(OUT))
    fee,stop,trail=am.aa.FEE,am.aa.STOP,am.aa.TRAIL
    require((fee,stop,trail)==(.2,.015,.005),'Frozen parameters changed')
    loaded=[]
    for name,sha in SOURCES.items():
        raw=(DATA/name).read_bytes(); require(hashlib.sha256(raw).hexdigest()==sha,'Fingerprint mismatch '+name); loaded.append(json.loads(raw))
    five,sessions=loaded
    require(len(five)==4680 and len(sessions)==60,'Cohort mismatch')
    require([b['timestamp'] for b in five]==sorted({b['timestamp'] for b in five}),'5m order mismatch')
    rsi=am.aa.base.rsi_wilder([b['close'] for b in five])
    require(len(rsi)==len(five),'RSI alignment mismatch')
    rsi_at={(dt.datetime.fromisoformat(b['timestamp'])+dt.timedelta(minutes=5)).isoformat(sep=' '):v for b,v in zip(five,rsi)}
    # Reconstruct eligibility from prices, not future opportunity labels.
    previous={}; ref={}
    for b in five: ref.setdefault(b['timestamp'][:10],[]).append(b)
    prev=None
    for day in sorted(ref):
        previous[day]=prev; prev=ref[day][-1]['close']
    path=ROOT/'kiss/results/exp40cb_opening_opportunity_audit/opening_trajectory_audit.csv'
    audit=list(csv.DictReader(path.open(newline='')))
    expected={r['date'] for r in audit if r['original_candidate']=='False' and r['peak_minute']=='4'}
    cohort=[]; output=[]
    for s in sorted(sessions,key=lambda s:s['date']):
        day=s['date']; m=s['minutes'][:31]; p=previous[day]
        require(len(m)==31 and [b['timestamp'] for b in m]==[(dt.datetime.fromisoformat(day+' 09:30:00')+dt.timedelta(minutes=j)).isoformat(sep=' ') for j in range(31)],'Minute alignment '+day)
        for j in range(6):
            group=m[j*5:j*5+5]; b=ref[day][j]
            agg=dict(open=group[0]['open'],high=max(x['high'] for x in group),low=min(x['low'] for x in group),close=group[-1]['close'],volume=sum(x['volume'] for x in group))
            require(all(abs(v-b[k])<1e-8 for k,v in agg.items()),'OHLCV mismatch '+day)
        if p is None or (m[0]['open']>p and m[4]['close']<m[0]['open']): continue
        if max(range(5),key=lambda j:m[j]['high'])!=4: continue
        signal=next((j for j in range(5,9) if aligned(m[j-1],m[j],False)),None)
        cohort.append(dict(date=day,signal_time=m[signal]['timestamp'] if signal is not None else '',entry_time=m[signal+1]['timestamp'] if signal is not None else ''))
        if signal is None: continue
        for variant in ('CD0','CD1','CD2','CD3'):
            t=simulate(m,signal+1,variant,rsi_at,fee,stop,trail)
            if variant in ('CD0','CD1'):
                require(day[5:] in REF and abs(round(t['net_pnl_pct'],4)-REF[day[5:]][int(variant[-1])])<1e-9,'Reference return mismatch '+day+' '+variant)
            output.append(t)
    require(len(cohort)==15 and {r['date'] for r in cohort}==expected,'Late peak parity mismatch')
    require(len(output)==52 and {r['date'][5:] for r in output}==set(REF),'Entry parity mismatch')
    report=dict(experiment='EXP40CD',source_hashes=SOURCES,reference_parity=True,late_peak_sessions=15,entries=13,no_signal=2,parameters=dict(fee_pct=fee,stop=stop,trail=trail,rsi_rescue_above=80),results={v:metrics([r for r in output if r['variant']==v]) for v in ('CD0','CD1','CD2','CD3')},notes=['Historical selected discovery cohort only. No parameter fitting or orders.','Simple-price return and fee coverage retained for exact diagnostic parity; inverse return also reported.','CD2 adds fixed stop and completed 5m RSI rescue; CD3 adds 1m trailing (no fee-recovery stop or other AA exits).','RSI uses continuous matched June-August 5m history, no future bars at decision time.','All scheduled exits next minute open; resting stops use adverse gap fill. Current-minute low never ratchets current-minute stop.','10:00 open fallback for all variants. No slippage beyond stop gap model.'])
    OUT.mkdir(parents=True,exist_ok=False)
    for name,rows in [('trades.csv',output),('cohort.csv',cohort)]:
        with (OUT/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('EXACT CD0/CD1 DATE-LEVEL REFERENCE PARITY PASSED.'); print(json.dumps(report,indent=2)); print('Saved:',OUT)

if __name__=='__main__': main()
