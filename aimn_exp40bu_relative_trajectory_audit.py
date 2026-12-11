#!/usr/bin/env python3
"""EXP40BU: descriptive pre/post-entry trajectory comparison; no orders."""
import csv
import hashlib
import json
import statistics
import datetime as dt
from pathlib import Path
import aimn_exp40bt_trajectory_audit as bt

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'kiss/results/exp40bu_relative_trajectory_audit'
EVENTS = ROOT / 'kiss/results/exp40bt_trajectory_audit/events.csv'
BQ = ROOT / 'instance/exp40bq_matched_feed_data/full_session_minutes.json'
BK = ROOT / 'instance/exp40bk_full_session_data/full_session_minutes.json'

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def window_features(rows, prefix):
    result = bt.features(rows, prefix)
    n = len(rows)-1
    displacement = result.get(prefix+'close_displacement_pct')
    result[prefix+'close_velocity_pct_per_min'] = round(displacement/n, 8) if n>0 and displacement is not None else None
    return result

def main():
    require(not OUT.exists(), 'Refusing overwrite: '+str(OUT))
    for name, expected in bt.SOURCES.items():
        require(digest(ROOT/name)==expected, 'Source fingerprint mismatch: '+name)
    events = list(csv.DictReader(EVENTS.open()))
    require(len(events)==12 and len({r['date'] for r in events})==12, 'Unexpected event cohort')
    require(sum(r['effect']=='HELPFUL' for r in events)==7 and sum(r['effect']=='HARMFUL' for r in events)==5, 'Unexpected effect groups')
    # Validate event labels and timing against frozen control/protected trades.
    refs={}
    for path, control, protected in [(ROOT/'kiss/results/exp40br_protection_attribution/trades.csv','BR1','BR2'),(ROOT/'kiss/results/exp40bk_protected_replay/trades.csv','BK1','BK2')]:
        records=list(csv.DictReader(path.open()))
        controls={r['signal_time']:r for r in records if r['variant']==control}
        for r in records:
            if r['variant']==protected and r['exit_reason']=='FEE_RECOVERY_STOP':
                day=r['entry_time'][:10]
                require(day not in refs and r['signal_time'] in controls,'Duplicate or missing reference '+day)
                refs[day]=(controls[r['signal_time']],r)
    require(set(refs)=={r['date'] for r in events},'Event cohort mismatch')
    sessions={}
    for path in (BQ,BK):
        for s in json.loads(path.read_bytes()):
            require(s['date'] not in sessions,'Duplicate session')
            sessions[s['date']]=s['minutes']
    keys=('signed_short_efficiency','close_velocity_pct_per_min','recovery_to_decline','falling_high_fraction','falling_low_fraction','falling_close_fraction')
    output=[]
    for e in sorted(events,key=lambda r:r['date']):
        day=e['date']; control,protected=refs[day]
        entry=e['entry_time']; exit_time=e['exit_time']; arm=e['arming_candle']
        require(entry==protected['entry_time'] and exit_time==protected['exit_time'],'Event timing mismatch '+day)
        c,p=float(control['net_pnl_pct']),float(protected['net_pnl_pct'])
        require(abs(c-float(e['control_net']))<1e-8 and abs(p-float(e['protected_net']))<1e-8 and e['effect']==('HELPFUL' if p>c else 'HARMFUL'),'Effect mismatch '+day)
        minute={r['timestamp']:r for r in sessions[day]}
        require(len(minute)==len(sessions[day]),'Duplicate minute '+day)
        start=dt.datetime.fromisoformat(day+' 09:30:00'); end=dt.datetime.fromisoformat(exit_time)
        stamps=[(start+dt.timedelta(minutes=i)).isoformat(sep=' ') for i in range(int((end-start).total_seconds()/60))]
        require(all(s in minute for s in stamps),'Missing pre-exit minute '+day)
        pre=[minute[s] for s in stamps if s<entry]
        held=[minute[s] for s in stamps if s>=entry]
        armed=[r for r in held if r['timestamp']<=arm]
        actual_arm=next((r['timestamp'] for r in held if 100*(float(protected['entry_price'])/r['close']-1)>.2),None)
        require(len(pre)==5 and len(armed)>=1 and arm==actual_arm,'Arming or pre-entry mismatch '+day)
        record={k:e[k] for k in ('group','date','entry_time','arming_candle','exit_time','control_net','protected_net','effect','delta')}
        for prefix,rows in [('pre_',pre),('arm_',armed),('exit_',held)]:
            record.update(window_features(rows,prefix))
        for stage,old_prefix in [('arm_','arm_held_'),('exit_','exit_held_')]:
            for k in ('bars','signed_short_efficiency','close_displacement_pct','recovery_to_decline','falling_high_fraction','falling_low_fraction','falling_close_fraction'):
                actual=record.get(stage+k); old=e[old_prefix+k]
                require((actual is None and old=='') or (actual is not None and old!='' and abs(actual-float(old))<1e-8),'BT feature parity failed '+day+' '+stage+k)
            for k in keys:
                a,b=record.get(stage+k),record.get('pre_'+k)
                record[stage+'minus_pre_'+k]=round(a-b,8) if a is not None and b is not None else None
        output.append(record)
        print(day,e['effect'],'PRE EFF',record['pre_signed_short_efficiency'],'ARM EFF',record.get('arm_signed_short_efficiency'),'EXIT EFF',record.get('exit_signed_short_efficiency'),'ARM DELTA',record['arm_minus_pre_signed_short_efficiency'],flush=True)
    comparisons=[]
    for key in [s+k for s in ('pre_','arm_','exit_','arm_minus_pre_','exit_minus_pre_') for k in keys]:
        record={'feature':key}
        for effect in ('HELPFUL','HARMFUL'):
            values=[r[key] for r in output if r['effect']==effect and r.get(key) is not None]
            p=effect.lower()+'_'
            record.update({p+'n':len(values),p+'median':statistics.median(values) if values else None,p+'min':min(values) if values else None,p+'max':max(values) if values else None})
        comparisons.append(record)
    summary=dict(experiment='EXP40BU',events=12,helpful=7,harmful=5,bt_events_sha256=digest(EVENTS),bt_source_sha256=digest(Path(bt.__file__)),source_hashes=bt.SOURCES,bt_feature_parity=True,notes=['Descriptive historical event-conditioned audit; no strategy replay or threshold selection.','PRE uses 09:30 through 09:34; ARM includes the completed arming candle; EXIT excludes the exit candle.','Velocity is close displacement divided by elapsed close-to-close minute intervals, not entry-to-close return. One candle gives undefined velocity and efficiency.','Unequal window lengths remain a limitation. Outcome labels are retrospective and never recognition inputs.'],comparisons=comparisons)
    OUT.mkdir(parents=True,exist_ok=False)
    for name,records in [('events.csv',output),('feature_comparison.csv',comparisons)]:
        with (OUT/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(records[0])); w.writeheader(); w.writerows(records)
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    print('12 EVENT AUDIT AND BT FEATURE PARITY PASSED. Saved:',OUT)

if __name__=='__main__':
    main()
