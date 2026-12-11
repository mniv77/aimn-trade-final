#!/usr/bin/env python3
"""EXP40BW: fixed-window descriptive audit of all 29 matched opening trades."""
import csv
import json
import statistics
from pathlib import Path
import aimn_exp40bu_relative_trajectory_audit as bu
import aimn_exp40bt_trajectory_audit as bt

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'kiss/results/exp40bw_fixed_window_audit'
require = bu.require
KEYS = ('signed_short_efficiency','close_velocity_pct_per_min','recovery_to_decline',
        'falling_high_fraction','falling_low_fraction','falling_close_fraction')

def sign(v):
    return 'WIN' if v > 0 else 'LOSS' if v < 0 else 'FLAT'

def main():
    require(not OUT.exists(), 'Refusing overwrite: '+str(OUT))
    for name, sha in bt.SOURCES.items():
        require(bu.digest(ROOT/name)==sha, 'Source fingerprint mismatch: '+name)
    sessions = {}
    for path in (bu.BQ, bu.BK):
        for s in json.loads(path.read_bytes()):
            day=s['date']
            require(day not in sessions,'Duplicate session '+day)
            minute={m['timestamp']:m for m in s['minutes']}
            require(len(minute)==len(s['minutes']),'Duplicate minute '+day)
            sessions[day]=minute
    output=[]
    for rel, variants, count in [
        ('kiss/results/exp40br_protection_attribution/trades.csv',('BR0','BR1','BR2'),18),
        ('kiss/results/exp40bk_protected_replay/trades.csv',('BK0','BK1','BK2'),11)]:
        with (ROOT/rel).open() as f: records=list(csv.DictReader(f))
        maps={}
        for v in variants:
            subset=[r for r in records if r['variant']==v]
            maps[v]={r['signal_time']:r for r in subset}
            require(len(subset)==len(maps[v])==count,'Unexpected trade count '+v)
        require(all(set(maps[v])==set(maps[variants[0]]) for v in variants),'Candidate mismatch')
        for stamp in sorted(maps[variants[0]]):
            baseline,control,protected=[maps[v][stamp] for v in variants]
            day=stamp[:10]; entry=day+' 09:35:00'; cutoff=day+' 09:37:00'
            require(stamp==day+' 09:30:00','Unexpected signal '+day)
            require(all(r['entry_time']==entry and float(r['entry_price'])==float(control['entry_price']) for r in (baseline,control,protected)),'Entry mismatch '+day)
            minute=sessions[day]
            times=[day+f' 09:{m:02d}:00' for m in range(30,37)]
            require(all(t in minute for t in times),'Missing opening minute '+day)
            pre=[minute[t] for t in times[:5]]
            # The control is BK1/BR1. A 09:37 exit can use 09:36 close.
            # An intrabar or open exit before 09:37 cannot use the full window.
            eligible=control['exit_time']>=cutoff
            protected_eligible=protected['exit_time']>=cutoff
            b,c,p=[float(r['net_pnl_pct']) for r in (baseline,control,protected)]
            row=dict(date=day,period='JUN_AUG' if variants[0]=='BR0' else control['period'],
                     entry_time=entry,cutoff=cutoff,baseline_net=b,control_net=c,protected_net=p,
                     control_outcome=sign(c),protected_outcome=sign(p),fee_effect=round(p-c,6),
                     control_exit=control['exit_time'],protected_exit=protected['exit_time'],
                     control_exit_reason=control['exit_reason'],protected_exit_reason=protected['exit_reason'],
                     control_window_complete=eligible,protected_window_complete=protected_eligible,
                     window_status='AVAILABLE' if eligible else 'EARLY_CONTROL_EXIT')
            row.update(bu.window_features(pre,'pre_'))
            if eligible:
                row.update(bu.window_features([minute[t] for t in times[5:]],'post_'))
                for k in KEYS:
                    a,z=row.get('post_'+k),row.get('pre_'+k)
                    row['post_minus_pre_'+k]=round(a-z,8) if a is not None and z is not None else None
            output.append(row)
            print(day, row['control_outcome'], row['window_status'], 'PRE',row['pre_signed_short_efficiency'],'POST',row.get('post_signed_short_efficiency'),'DELTA',row.get('post_minus_pre_signed_short_efficiency'),flush=True)
    require(len(output)==len({r['date'] for r in output})==29,'Unexpected combined cohort')
    output.sort(key=lambda r:r['date'])
    comparisons=[]
    for key in [prefix+k for prefix in ('pre_','post_','post_minus_pre_') for k in KEYS]:
        record={'feature':key}
        for group in ('WIN','LOSS','FLAT'):
            values=[r[key] for r in output if r['control_outcome']==group and r.get(key) is not None]
            record.update({group.lower()+'_n':len(values),group.lower()+'_median':statistics.median(values) if values else None,group.lower()+'_min':min(values) if values else None,group.lower()+'_max':max(values) if values else None})
        comparisons.append(record)
    counts={g:sum(r['control_outcome']==g for r in output) for g in ('WIN','LOSS','FLAT')}
    eligible=[r for r in output if r['control_window_complete']]
    report=dict(experiment='EXP40BW',trades=29,control_outcomes=counts,
                control_window_complete=len(eligible),early_control_exits=29-len(eligible),
                protected_window_complete=sum(r['protected_window_complete'] for r in output),
                eligible_outcomes={g:sum(r['control_outcome']==g for r in eligible) for g in counts},
                source_hashes=bt.SOURCES,bu_source_sha256=bu.digest(Path(bu.__file__)),bt_source_sha256=bu.digest(Path(bt.__file__)),comparisons=comparisons,
                notes=['Historical descriptive audit of all original matched opening trades, not all market sessions. No new rules or replay.',
                       'Control is BR1/BK1 minute trailing without fee recovery. PRE uses 09:30–09:34; POST uses 09:35–09:36 only when control survives to 09:37. Protected survival is separately recorded.',
                       'POST efficiency has only one close-to-close interval, so it is normally +1 or -1; it is not independent evidence of sustained trend strength.',
                       'Full trade outcomes are retrospective labels, not post-cutoff returns or recognition inputs. Post-window comparisons are conditional on control survival. No production edits or orders.'])
    OUT.mkdir(parents=True,exist_ok=False)
    for name,rows in [('events.csv',output),('feature_comparison.csv',comparisons)]:
        fields=list(dict.fromkeys(k for r in rows for k in r))
        with (OUT/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    with (OUT/'summary.json').open('x') as f: json.dump(report,f,indent=2,allow_nan=False); f.write('\n')
    print('29 TRADE AUDIT PASSED. CONTROL OUTCOMES',counts,'WINDOW COMPLETE',len(eligible),'EARLY EXITS',29-len(eligible),'Saved:',OUT)

if __name__=='__main__': main()
