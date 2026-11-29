#!/usr/bin/env python3
"""EXP40BE: descriptive opening audit; no trading replay or fitting."""
import csv, json, hashlib, statistics
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'instance/exp40bd_all_opening_minutes/opening_minutes.json'
OUT=ROOT/'kiss/results/exp40be_opening_trajectory_audit'
SHA='3eb53dcb4378680bbaa6ac01643520105e7c373c4b202d93f1e2a37c80c62c3b'

def audit(r):
    m=r['minutes']; a,b=m[:5],m[5:]; date=r['date']
    assert len(m)==10 and [x['timestamp'] for x in m]==[f'{date} 09:{i}:00' for i in range(30,40)]
    assert len(r['checks'])==2
    for group,check in zip((a,b),r['checks']):
        agg=dict(open=group[0]['open'],high=max(x['high'] for x in group),low=min(x['low'] for x in group),close=group[-1]['close'],volume=sum(x['volume'] for x in group))
        assert check['ohlc_match'] and check['volume_match'] and all(abs(v-check['reference'][k])<1e-8 for k,v in agg.items())
    o=a[0]['open']; c=a[-1]['close']; h=max(x['high'] for x in a); l=min(x['low'] for x in a)
    prev=r['previous_reference_close']; gap=None if prev is None else 100*(o/prev['close']-1)
    changes=[100*(y['close']/x['close']-1) for x,y in zip(a,a[1:])]
    entry=b[0]['open']; terminal=100*(1-b[-1]['close']/entry); excursion=100*(1-min(x['low'] for x in b)/entry)
    adverse=100*(max(x['high'] for x in b)/entry-1)
    confirmed=max(x['high'] for x in b)<h and min(x['low'] for x in b)<l and b[-1]['close']<c
    return dict(period=r['period'],date=date,gap_pct=gap,first_body_pct=100*(c/o-1),original_candidate=None if gap is None else gap>0 and c<o,lower_highs=sum(y['high']<x['high'] for x,y in zip(a,a[1:])),lower_lows=sum(y['low']<x['low'] for x,y in zip(a,a[1:])),lower_closes=sum(y['close']<x['close'] for x,y in zip(a,a[1:])),peak_minute=max(range(5),key=lambda i:a[i]['high']),trough_minute=min(range(5),key=lambda i:a[i]['low']),last_body_range_pct=100*(a[-1]['open']-c)/(h-l) if h>l else None,close_location=(c-l)/(h-l) if h>l else None,**{f'change_{i+1}_pct':v for i,v in enumerate(changes)},future_entry=entry,future_terminal_short_pct=terminal,future_favorable_pct=excursion,future_adverse_pct=adverse,future_structural_confirmation=confirmed,future_terminal_covers_fee=terminal>0.2,future_excursion_covers_fee=excursion>0.2)

def stats(rows):
    return dict(sessions=len(rows),structural_confirmation=sum(r['future_structural_confirmation'] for r in rows),terminal_covers_fee=sum(r['future_terminal_covers_fee'] for r in rows),excursion_covers_fee=sum(r['future_excursion_covers_fee'] for r in rows),median_terminal_short_pct=round(statistics.median(r['future_terminal_short_pct'] for r in rows),6) if rows else None)

def main():
    raw=SRC.read_bytes(); assert hashlib.sha256(raw).hexdigest()==SHA,'Input fingerprint mismatch'
    rows=[audit(r) for r in json.loads(raw)]
    assert Counter(r['period'] for r in rows)=={'SEP_OCT':43,'NOV':8}
    assert len({r['date'] for r in rows})==51
    assert sum(r['original_candidate'] is True for r in rows)==11
    report={}
    for p in ('ALL','SEP_OCT','NOV'):
        group=[r for r in rows if p=='ALL' or r['period']==p]
        report[p]={name:stats([r for r in group if r['original_candidate'] is flag]) for name,flag in [('original_candidates',True),('other_sessions',False),('unknown_prior_close',None)]}
    summary=dict(experiment='EXP40BE',source_sha256=SHA,fee_proxy_pct=0.2,results=report,notes=['Historical discovery only. No thresholds fitted.','All future_ fields are retrospective, never entry features.','Fee coverage is an excursion or terminal-close proxy, not executed P&L; no stop or fill simulation.','Other sessions are not proven missed trades.'])
    OUT.mkdir(parents=True,exist_ok=False)
    with (OUT/'opening_trajectory_audit.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2)); print('Saved:',OUT)
if __name__=='__main__': main()
