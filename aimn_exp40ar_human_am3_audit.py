#!/usr/bin/env python3
"""EXP40AR: private discovery audit. No orders, fitting, or strategy edits."""
import argparse
import collections
import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path
import tempfile
from zoneinfo import ZoneInfo
import aimn_exp40aq_visual_exporter as aq

ROOT = Path(__file__).resolve().parent
EXPECTED = '7d73bbaa3f51e3fb204350cb7739b1d6df9f1864dfe1569fc227fd49028bc9c8'
OUT = ROOT / 'instance/exp40ar_human_am3_audit'

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def epoch(s):
    return int(dt.datetime.fromisoformat(s).timestamp())

def market_epoch(s):
    t = dt.datetime.fromisoformat(s)
    require(t.tzinfo is None, 'Expected NY wall clock')
    return int(t.replace(tzinfo=ZoneInfo('America/New_York')).timestamp())

def write_csv(path, rows):
    with path.open('x', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('research_json', type=Path)
    args = parser.parse_args()
    raw = args.research_json.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == EXPECTED, 'Unexpected research export fingerprint')
    human = json.loads(raw)
    require(human['research_only'] is True and human['ai_inference_performed'] is False, 'Wrong research type')
    # Rebuild from the frozen, fingerprint-checked inputs rather than trusting UI data.
    with tempfile.TemporaryDirectory() as tmp:
        aq.OUT = Path(tmp) / 'reference.json'
        aq.main()
        ref = json.loads(aq.OUT.read_text())
    candles = ref['candles']; events = ref['events']
    require(len(candles) == 4680, 'Candle count')
    times = [market_epoch(c[0]) for c in candles]
    require(times == sorted(set(times)), 'Candle chronology')
    identity = ['NVDA','2','5m','AIMn API / NVDA',len(candles),times[0],*candles[0][1:],times[-1],*candles[-1][1:]]
    require(json.loads(human['dataset_id']) == identity, 'Dataset identity mismatch')
    records = human['records']
    require([r['visible_candles'] for r in records] == list(range(100,4680,5)), 'Judgment coverage mismatch')
    def check(n, t, iso, price):
        require(isinstance(n,int) and 1 <= n <= len(candles), 'Bad candle index')
        require(t == times[n-1] == epoch(iso) and float(price) == float(candles[n-1][4]), f'Candle mismatch: {n}')
    valid=[]; active=None; closed=0
    for r in records:
        n=r['visible_candles']; o=r['outcome']
        require((r['symbol'],r['broker_id'],r['timeframe'],r['source_file'],r['research_direction']) == ('NVDA','2','5m','AIMn API / NVDA','SHORT'), 'Wrong record identity')
        require(r['ai_assessment'] is None, 'Unexpected AI assessment')
        check(n,r['cutoff_unix'],r['cutoff_utc'],r['cutoff_close'])
        require(o['revealed_candles']==5 and o['start_close']==r['cutoff_close'], 'Bad outcome')
        check(n+5,o['revealed_to_unix'],o['revealed_to_utc'],o['end_close'])
        require(math.isclose(o['price_change_pct'],100*(o['end_close']/o['start_close']-1),abs_tol=1e-9), 'Outcome return mismatch')
        if r.get('accidental_click',{}).get('excluded_from_scoring'): continue
        valid.append(r)
        if r['decision']=='ENTER_SHORT':
            require(active is None,'Overlapping human position'); active=r
        elif r['decision']=='EXIT_SHORT':
            require(active is not None,'Orphan exit'); t=r['trade_result']
            check(t['entry_visible_candles'],t['entry_cutoff_unix'],t['entry_cutoff_utc'],t['entry_close'])
            check(n,t['exit_cutoff_unix'],t['exit_cutoff_utc'],t['exit_close'])
            require(t['entry_visible_candles']==active['visible_candles'],'Entry linkage mismatch')
            gross=100*(t['entry_close']-t['exit_close'])/t['entry_close']
            require(math.isclose(t['gross_pct'],gross,abs_tol=1e-9) and math.isclose(t['net_pct'],gross-2*t['commission_pct_per_side'],abs_tol=1e-9),'Trade return mismatch')
            active=None; closed+=1
    require(len(valid)==913 and closed==3 and active['visible_candles']==3205,'Human counts mismatch')
    signals=[e for e in events if e['kind']=='EXECUTION_DECISION' and e['status']=='SCHEDULED']
    require(len(signals)==11,'Frozen signal count')
    # One-based counts; only completed signals at or before a human cutoff.
    # A 4-bar backward window is descriptive, not an optimization.
    def same_day(a,b): return candles[a-1][0][:10]==candles[b-1][0][:10]
    def nearby(n, es): return [e for e in es if 0<=n-(e['candle_index']+1)<=4 and same_day(n,e['candle_index']+1)]
    rows=[]; position=False
    for r in valid:
        n=r['visible_candles']; near=nearby(n,signals)
        rows.append(dict(candle=n,utc=r['cutoff_utc'],human_decision=r['decision'],human_reason=r['reason'],human_position_before='SHORT' if position else 'FLAT',am3_scheduled_exact=sum(e['candle_index']+1==n for e in near),am3_scheduled_prior_0_4=len(near),am3_signal_candles=';'.join(str(e['candle_index']+1) for e in near)))
        if r['decision']=='ENTER_SHORT': position=True
        elif r['decision']=='EXIT_SHORT': position=False
    # Separate signal-centric view; following human decision is retrospective only.
    sigrows=[]
    for e in signals:
        n=e['candle_index']+1
        following=next((r for r in records if r['visible_candles']>=n),None)
        comparable=following is not None and following['visible_candles']-n<=4 and same_day(n,following['visible_candles']) and not following.get('accidental_click',{}).get('excluded_from_scoring')
        sigrows.append(dict(signal_candle=n,signal_time_ny=e['candle_time'],next_human_candle=following['visible_candles'] if comparable else '',next_human_decision=following['decision'] if comparable else 'NOT_COMPARABLE',lag_bars=following['visible_candles']-n if comparable else ''))
    summary=dict(research_only=True,discovery_only=True,input_sha256=EXPECTED,records=len(records),eligible=len(valid),decision_counts=dict(collections.Counter(r['decision'] for r in valid)),human_entries=4,human_closed=closed,am3_scheduled=len(signals),human_entries_exact=sum(bool(x['am3_scheduled_exact']) for x in rows if x['human_decision']=='ENTER_SHORT'),human_entries_prior_0_4=sum(bool(x['am3_scheduled_prior_0_4']) for x in rows if x['human_decision']=='ENTER_SHORT'),signal_next_human_counts=dict(collections.Counter(x['next_human_decision'] for x in sigrows)),limitations=['Historical discovery data, not independent validation','WAIT is not an explicit negative transition label','Only four eligible human entries','Signal times are distinct from next-open fills','Human positions can span sessions; AM3 is intraday','Following human cutoff comparison is retrospective only'])
    OUT.mkdir(parents=True,exist_ok=False)
    write_csv(OUT/'human_cutoffs.csv',rows); write_csv(OUT/'am3_signals.csv',sigrows)
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('ALL 916 JUDGMENTS MATCH FROZEN CANDLES')
    print(json.dumps(summary,indent=2)); print('PRIVATE OUTPUT:',OUT)
    print('NO ORDERS, NO STRATEGY CHANGES')

if __name__=='__main__': main()
