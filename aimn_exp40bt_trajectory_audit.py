#!/usr/bin/env python3
"""EXP40BT: descriptive, causal-cutoff fee recovery audit. No orders."""
import csv
import hashlib
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'kiss/results/exp40bt_trajectory_audit'
SOURCES = {
    'kiss/results/exp40br_protection_attribution/trades.csv': 'bbade0aca71f10f6a576d6f46a752ef313aa8483bd7cfc89e4cc8f0db7ed801e',
    'kiss/results/exp40bk_protected_replay/trades.csv': '7befe96ed58b1c64bb871a71553d087dd600d7f28a9ab0c195e3987968220713',
    'instance/exp40bq_matched_feed_data/full_session_minutes.json': '438911b3b304a6d5d600a0539f068d27b78e0ca0d7bd6c7944875ad50b51a915',
    'instance/exp40bk_full_session_data/full_session_minutes.json': '017c56d84b0901afec0705e4939f59f338dcd09c65630f61e76d293ce27d5666',
}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def features(rows, prefix):
    out = {prefix+'bars': len(rows)}
    if not rows:
        return out
    closes = [r['close'] for r in rows]
    changes = [b-a for a,b in zip(closes, closes[1:])]
    distance = sum(abs(x) for x in changes)
    peak = max(r['high'] for r in rows)
    peak_i = next(i for i,r in enumerate(rows) if r['high']==peak)
    # Measure only declines occurring after the observed peak.
    trough = min(r['low'] for r in rows[peak_i:])
    # Close-only chronological drawdown and recovery, no intrabar ordering assumption.
    running_peak = closes[0]
    max_decline = 0.0
    for c in closes:
        running_peak = max(running_peak,c)
        max_decline = max(max_decline,running_peak-c)
    running_low = closes[0]
    max_recovery = 0.0
    for c in closes:
        running_low = min(running_low,c)
        max_recovery = max(max_recovery,c-running_low)
    vals = dict(peak_to_last_close_pct=100*(peak/closes[-1]-1),
                peak_to_subsequent_low_pct=100*(peak/trough-1),
                close_displacement_pct=100*(closes[0]/closes[-1]-1),
                signed_short_efficiency=(closes[0]-closes[-1])/distance if distance else None,
                recovery_to_decline=max_recovery/max_decline if max_decline else None,
                falling_high_fraction=sum(b['high']<a['high'] for a,b in zip(rows,rows[1:]))/len(changes) if changes else None,
                falling_low_fraction=sum(b['low']<a['low'] for a,b in zip(rows,rows[1:]))/len(changes) if changes else None,
                falling_close_fraction=sum(x<0 for x in changes)/len(changes) if changes else None)
    out.update({prefix+k:round(v,8) if v is not None else None for k,v in vals.items()})
    return out

def main():
    require(not OUT.exists(), 'Refusing overwrite '+str(OUT))
    for name, expected in SOURCES.items():
        require(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected,'Fingerprint mismatch '+name)
    paths=list(SOURCES)
    records=[]
    for group, trade_path, minute_path, control, protected in [
        ('JUN_AUG',paths[0],paths[2],'BR1','BR2'),
        ('SEP_NOV',paths[1],paths[3],'BK1','BK2')]:
        with (ROOT/trade_path).open() as f:
            trades=list(csv.DictReader(f))
        sessions=json.loads((ROOT/minute_path).read_bytes())
        byday={s['date']:s['minutes'] for s in sessions}
        require(len(byday)==len(sessions),'Duplicate sessions')
        controls={r['signal_time']:r for r in trades if r['variant']==control}
        for t in trades:
            if t['variant']!=protected or t['exit_reason']!='FEE_RECOVERY_STOP': continue
            day=t['signal_time'][:10]
            ref=controls[t['signal_time']]
            require(ref['entry_time']==t['entry_time'] and float(ref['entry_price'])==float(t['entry_price']),'Entry mismatch '+day)
            minutes=sorted(byday[day],key=lambda m:m['timestamp'])
            entry=float(t['entry_price'])
            before=[m for m in minutes if m['timestamp']<t['exit_time']]
            held=[m for m in before if m['timestamp']>=t['entry_time']]
            armed=next((m['timestamp'] for m in held if 100*(entry/m['close']-1)>.2),None)
            require(armed is not None,'No completed arming candle '+day)
            require(len(before)>=2,'Insufficient history '+day)
            # Include arming candle only after its completion. Exclude exit candle entirely.
            arm_history=[m for m in before if m['timestamp']<=armed]
            arm_held=[m for m in held if m['timestamp']<=armed]
            net=float(ref['net_pnl_pct']); actual=float(t['net_pnl_pct'])
            effect='HELPFUL' if actual>net else 'HARMFUL' if actual<net else 'UNCHANGED'
            a,b=before[-2:]
            row=dict(group=group,date=day,entry_time=t['entry_time'],arming_candle=armed,exit_time=t['exit_time'],control_net=net,protected_net=actual,effect=effect,delta=round(actual-net,6),last_two_highs_down=b['high']<a['high'],last_two_closes_down=b['close']<a['close'])
            for seq,prefix in [(before,'exit_opening_'),(held,'exit_held_'),(arm_history,'arm_opening_'),(arm_held,'arm_held_')]:
                row.update(features(seq,prefix))
            records.append(row)
    require(len(records)==12 and sum(r['effect']=='HELPFUL' for r in records)==7 and sum(r['effect']=='HARMFUL' for r in records)==5,'Unexpected cohort')
    fields=list(dict.fromkeys(k for r in records for k in r))
    numeric=[k for k in fields if k.startswith(('exit_opening_','exit_held_','arm_opening_','arm_held_'))]
    comparison=[]
    for k in numeric:
        row={'feature':k}
        for label in ('HELPFUL','HARMFUL'):
            values=[r[k] for r in records if r['effect']==label and r.get(k) is not None]
            row.update({label.lower()+'_n':len(values),label.lower()+'_median':statistics.median(values) if values else None,label.lower()+'_min':min(values) if values else None,label.lower()+'_max':max(values) if values else None})
        comparison.append(row)
    OUT.mkdir(parents=True,exist_ok=False)
    for name,data,cols in [('events.csv',records,fields),('feature_comparison.csv',comparison,list(comparison[0]))]:
        with (OUT/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=cols); w.writeheader(); w.writerows(data)
    report=dict(experiment='EXP40BT',events=12,helpful=7,harmful=5,source_hashes=SOURCES,notes=['Descriptive selected-event audit, not a replay or validation.','Control outcomes are labels only, not recognition features.','Exit candle excluded; arming candle included only after completion.','One-bar efficiency and pair fractions undefined, not zero.','No threshold selection, no production changes.'],comparison=comparison)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    for r in records:
        print(r['date'],r['effect'],'ARM',r['arming_candle'][11:16],'EXIT',r['exit_time'][11:16],'OPENING EFF',r['exit_opening_signed_short_efficiency'],'HELD EFF',r['exit_held_signed_short_efficiency'],'RECOVERY',r['exit_opening_recovery_to_decline'])
    print('12 EVENT AUDIT PASSED. Saved:',OUT)

if __name__=='__main__':
    main()
