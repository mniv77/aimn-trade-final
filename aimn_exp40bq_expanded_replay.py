#!/usr/bin/env python3
"""EXP40BQ: matched-feed historical replay, frozen BK0/BK2/BO1. No orders."""
import csv
import datetime as dt
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'instance/exp40bq_matched_feed_data'
OUT = ROOT / 'kiss/results/exp40bq_expanded_replay'
HASHES = {
    'aimn_exp40am_relative_trajectory_replay.py': 'f19067752e1a917da0a277a9bf4e363e57632b9fced7eac8ce4f28a0c382b79f',
    'aimn_exp40bk_protected_replay.py': 'f65290ac150860005dcd6e42803d142b1d0cac106a128cec3d61759299993c52',
    'aimn_exp40bo_exit_candle_recognition.py': '7f5c34ed3e1c728427872e87fda6090a5dafc91bb517effb63d4a8b3a2b45d92',
    'instance/exp40bq_matched_feed_data/nvda_jun_aug_2026_5m_iex.json': '77f8abdd98898dbe42710cd0291abf1f119193e92a6738284a4fe05b6f2e53d1',
    'instance/exp40bq_matched_feed_data/full_session_minutes.json': '438911b3b304a6d5d600a0539f068d27b78e0ca0d7bd6c7944875ad50b51a915',
    'kiss/visual_research/aimn_nvda_candles.json': '020dd41d6a023f236d5bd62e38b98dc2e141a3761280c69aec7ec1c58f0d8f50',
}
VARIANTS = ('BQ0', 'BQ1', 'BQ2')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes())


def main():
    require(not OUT.exists(), 'Refusing overwrite: ' + str(OUT))
    for name, expected in HASHES.items():
        require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected,
                'Frozen fingerprint mismatch: ' + name)
    import aimn_exp40am_relative_trajectory_replay as am
    import aimn_exp40bk_protected_replay as bk
    import aimn_exp40bo_exit_candle_recognition as bo
    import aimn_exp40bk_full_session_downloader as tools
    am.ab.check_sources()
    fee, stop, trail = am.aa.FEE, am.aa.STOP, am.aa.TRAIL
    require((fee, stop, trail) == (.2, .015, .005), 'Protection constants changed')
    rows = load(DATA/'nvda_jun_aug_2026_5m_iex.json')
    sessions = load(DATA/'full_session_minutes.json')
    original = load(ROOT/'kiss/visual_research/aimn_nvda_candles.json')
    dates = sorted({r['timestamp'][:10] for r in original})
    require(len(dates) == 60 and len(rows) == 4680 and
            [r['timestamp'] for r in rows] == [s for day in dates for s in tools.expected(day,5)],
            'Five-minute calendar mismatch')
    am.v.validate_rows(rows,4680,'2026-06-04 09:30:00','2026-08-28 15:55:00')
    byday = {s['date']:s for s in sessions}
    require(len(sessions)==len(byday)==60 and set(byday)==set(dates), 'Minute calendar mismatch')
    minute_maps = {}; missing = []; matched = 0
    for day in dates:
        minutes = byday[day]['minutes']
        minute = {m['timestamp']:m for m in minutes}
        require(len(minute)==len(minutes) and set(minute)<=set(tools.expected(day)), 'Invalid minutes '+day)
        ref = {r['timestamp']:r for r in rows if r['timestamp'][:10]==day}
        checks, opening_match = tools.compare(day,minutes,ref,minutes[:10])
        require(opening_match, 'Opening minutes incomplete '+day)
        for check in checks:
            if check['missing']:
                missing.extend(check['missing'])
            else:
                require(check['ohlc_match'] and check['volume_match'], 'Complete group mismatch '+check['start'])
                matched += 1
        minute_maps[day] = minute
    require(missing==['2026-08-14 13:06:00'] and matched==4679, 'Unexpected parity results')
    print('DATA FINGERPRINTS AND AGGREGATION PASSED', matched, 'Missing:', missing, flush=True)
    # First day excluded exactly as in BK/BO: no previous close in this file.
    signals = {j:dict(detector='AW_OPEN_GAP_UP_BEARISH',
                     gap_pct=100*(r['open']/rows[j-1]['close']-1),
                     first_body_pct=100*(r['close']/r['open']-1))
               for j,r in enumerate(rows) if j and r['timestamp'][11:16]=='09:30'
               and r['open']>rows[j-1]['close'] and r['close']<r['open']}
    baseline, events, op, audit = am.aa.replay(rows,True,lambda j:(True,dict(signals[j])),True,True,True,
                       warning='bullish_upper_close',entry_detector=lambda j:j in signals,supplemental='higher_high')
    require(op is None and len(baseline)==len(signals) and
            {t['signal_time'] for t in baseline}=={rows[j]['timestamp'] for j in signals}, 'BQ0 candidate parity failed')
    base = am.aa.base
    closes = [r['close'] for r in rows]
    states = [base.get_market_state(closes,j) for j in range(len(rows))]
    rsi = base.rsi_wilder(closes)
    indices = {r['timestamp']:j for j,r in enumerate(rows)}
    original_by_signal = {t['signal_time']:t for t in baseline}
    fields = ('signal_time','entry_time','exit_time','entry_price','exit_price','exit_reason','exit_phase','net_pnl_pct','max_favorable_pct','max_adverse_pct','best_close_pct')
    output=[]; decisions=[]; candidates=[]; pairs=[]
    for j, features in signals.items():
        stamp=rows[j]['timestamp']; day=stamp[:10]; minute=minute_maps[day]
        t=original_by_signal[stamp]
        # Coarse baseline cannot establish whether it held through a missing
        # minute in its exit bar; reject conservatively unless exit was at open.
        end=dt.datetime.fromisoformat(t['exit_time'])
        if t['exit_phase']!='OPEN': end+=dt.timedelta(minutes=4)
        require(not any(t['entry_time']<=s<=end.isoformat(sep=' ') for s in missing), 'Missing minute intersects BQ0 '+day)
        record={k:t[k] for k in fields}; record['best_minute_close_pct']=None
        result=bk.simulate(rows,j+1,minute,'BK2',states,rsi,fee,stop,trail,base)
        require(t['entry_time']==result['entry_time'] and t['entry_price']==result['entry_price'], 'Original entry mismatch '+day)
        output.extend([dict(variant='BQ0',leg='ORIGINAL',date=day,**record),
                       dict(variant='BQ1',leg='ORIGINAL',date=day,**result),
                       dict(variant='BQ2',leg='ORIGINAL',date=day,**result)])
        extra=None; signal=None
        if result['exit_reason']=='FEE_RECOVERY_STOP':
            signal=bo.recognize(minute,result['exit_time'],1,True)
            if signal:
                entry=dt.datetime.fromisoformat(signal['entry_time'])
                group=entry.replace(minute=entry.minute//5*5).isoformat(sep=' ')
                extra=bo.simulate_reentry(rows,indices[group],minute,states,rsi,fee,stop,trail,base,signal)
                output.append(dict(variant='BQ2',leg='REENTRY',date=day,**extra))
        decisions.append(dict(date=day,original_exit=result['exit_time'],original_exit_reason=result['exit_reason'],status='SIGNAL' if signal else 'NO_SIGNAL' if result['exit_reason']=='FEE_RECOVERY_STOP' else 'NOT_ELIGIBLE',signal_time=signal['signal_time'] if signal else '',entry_time=signal['entry_time'] if signal else '',peak_time=signal['peak_time'] if signal else ''))
        candidates.append(dict(date=day,signal_time=stamp,**features))
        a,b=t['net_pnl_pct'],result['net_pnl_pct']; c=round(b+(extra['net_pnl_pct'] if extra else 0),6)
        pairs.append(dict(date=day,signal_time=stamp,BQ0_net=a,BQ1_net=b,BQ2_net=c,BQ1_minus_BQ0=round(b-a,6),BQ2_minus_BQ1=round(c-b,6)))
        print(day,'BQ0',a,'BQ1',b,'BQ2',c,flush=True)
    require(all(r['entry_time'][:10]==r['exit_time'][:10]==r['date'] and r['entry_time']<=r['exit_time'] and r['exit_time'][11:16]<='15:55' for r in output),'Session protection failure')
    def summary(records):
        return dict(**bk.metrics(records),extra_cost_net_pct={str(cost):round(sum(r['net_pnl_pct']-cost for r in records),6) for cost in (.02,.05,.10)},exit_reasons=dict(Counter(r['exit_reason'] for r in records)))
    report=dict(experiment='EXP40BQ',period='JUN_AUG_IEX',sessions=60,eligible_sessions=59,candidates=len(signals),source_hashes=HASHES,missing_minutes=missing,complete_groups_matched=matched,all_positions_complete=True,results={period:{v:summary([r for r in output if r['variant']==v and (period=='ALL' or r['date'][5:7]==period)]) for v in VARIANTS} for period in ('ALL','06','07','08')},reentry_only=summary([r for r in output if r['leg']=='REENTRY']),paired_deltas={k:dict(improved=sum(r[k]>0 for r in pairs),unchanged=sum(r[k]==0 for r in pairs),deteriorated=sum(r[k]<0 for r in pairs),net_sum_pct=round(sum(r[k] for r in pairs),6)) for k in ('BQ1_minus_BQ0','BQ2_minus_BQ1')},notes=['Historical discovery dates; not an independent holdout. First session excluded from entry candidates; indicator history retained.','BQ0=AA original five-minute protection; BQ1=BK2; BQ2=BO1. Frozen functions called directly, not reimplemented.','Inverse-price return, 0.20% round-trip commission. Trade sums are not portfolio returns. Extra costs are sensitivity only.','Missing minute while held or during recognition aborts. No production changes or orders.'])
    OUT.mkdir(parents=True,exist_ok=False)
    for name, records in [('trades.csv',output),('recognition.csv',decisions),('candidates.csv',candidates),('paired_comparison.csv',pairs)]:
        if records:
            with (OUT/name).open('x',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=list(records[0])); writer.writeheader(); writer.writerows(records)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps(report,indent=2,allow_nan=False)); print('Saved:',OUT)


if __name__=='__main__':
    main()
