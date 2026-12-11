#!/usr/bin/env python3
"""EXP40BY: descriptive causal major-context audit; no orders or strategy edits."""
import csv
import hashlib
import json
import statistics
from pathlib import Path
from collections import Counter

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'kiss/results/exp40by_major_context_audit'
DATA={
 'instance/exp40bq_matched_feed_data/nvda_jun_aug_2026_5m_iex.json':('77f8abdd98898dbe42710cd0291abf1f119193e92a6738284a4fe05b6f2e53d1',4680),
 'kiss/visual_research/independent_holdout_exp127/nvda_sep_oct_2026_5m_iex.json':('3e944cd4cdeba1adb650804a0a3e81d5355c225d9ad05546176b1de8ef9e9718',3354),
 'kiss/visual_research/independent_holdout_exp144/nvda_nov_2026_5m_iex.json':('d038f8c34226810c0ef397fee3a393c2757535f12e5243da7f35674ac548d3ec',780),
 'kiss/visual_research/independent_holdout_exp40l/nvda_2026-11-16_2026-11-25_5m_iex.json':('eabb5477fc612d1d7ad21973282bc2a527c94da26fefdb9931172c89950b572d',624)}
TRADES={
 'kiss/results/exp40br_protection_attribution/trades.csv':('bbade0aca71f10f6a576d6f46a752ef313aa8483bd7cfc89e4cc8f0db7ed801e','BR1',18),
 'kiss/results/exp40bk_protected_replay/trades.csv':('7befe96ed58b1c64bb871a71553d087dd600d7f28a9ab0c195e3987968220713','BK1',11)}

def require(ok,msg):
    if not ok: raise ValueError(msg)

def checked(name,sha):
    raw=(ROOT/name).read_bytes()
    require(hashlib.sha256(raw).hexdigest()==sha,'Fingerprint mismatch '+name)
    return raw

def pct(a,b): return round(100*(a/b-1),8)

def main():
    require(not OUT.exists(),'Refusing overwrite '+str(OUT))
    import aimn_exp40m_supertrend_forensics as m
    rows=[]
    for name,(sha,n) in DATA.items():
        block=json.loads(checked(name,sha)); require(len(block)==n,'Count mismatch '+name); rows.extend(block)
    times=[r['timestamp'] for r in rows]
    require(len(rows)==9438 and times==sorted(set(times)),'Calendar/order mismatch')
    days={}
    for r in rows: days.setdefault(r['timestamp'][:10],[]).append(r)
    for day,block in days.items():
        require(len(block)==78 and block[0]['timestamp']==day+' 09:30:00' and block[-1]['timestamp']==day+' 15:55:00','Incomplete day '+day)
        m.aggregate(block)
    dates=list(days); indices={t:i for i,t in enumerate(times)}
    trades=[]
    for name,(sha,v,n) in TRADES.items():
        subset=[r for r in csv.DictReader(checked(name,sha).decode().splitlines()) if r['variant']==v]
        require(len(subset)==n,'Trade count mismatch '+v); trades.extend(subset)
    require(len({r['signal_time'] for r in trades})==29,'Duplicate signals')
    output=[]
    for t in sorted(trades,key=lambda x:x['signal_time']):
        stamp=t['signal_time']; day=stamp[:10]; i=indices[stamp]; entry=t['entry_time']; r=rows[i]
        require(stamp==day+' 09:30:00' and entry==day+' 09:35:00','Unexpected entry '+day)
        require(rows[i+1]['open']==float(t['entry_price']),'Entry mismatch '+day)
        prev=days[dates[dates.index(day)-1]]; require(i>=78 and dates.index(day)>0,'No previous session')
        require(r['open']>prev[-1]['close'] and r['close']<r['open'],'Candidate mismatch '+day)
        # Prefix-only calculation: no current-session 30m bar exists yet.
        s5=m.snapshots(rows[:i+1],5)[-1]
        s30=m.snapshots(m.aggregate(rows[:i]),30)[-1]
        require(s5['available_time']==entry and s30['available_time']<=entry,'Future snapshot '+day)
        hi=max(x['high'] for x in prev); lo=min(x['low'] for x in prev)
        net=float(t['net_pnl_pct']); outcome='WIN' if net>0 else 'LOSS' if net<0 else 'FLAT'
        rec=dict(date=day,entry_time=entry,control_variant=t['variant'],control_net=net,outcome=outcome,
                 previous_date=prev[0]['timestamp'][:10],previous_session_return_pct=pct(prev[-1]['close'],prev[0]['open']),
                 previous_last30_return_pct=pct(prev[-1]['close'],prev[-6]['open']),
                 opening_gap_pct=pct(r['open'],prev[-1]['close']),opening_body_pct=pct(r['close'],r['open']),
                 open_vs_previous_high_pct=pct(r['open'],hi),open_vs_previous_low_pct=pct(r['open'],lo),
                 open_previous_range_location=round((r['open']-lo)/(hi-lo),8) if hi>lo else None,
                 opening_above_previous_high=r['open']>hi,opening_below_previous_low=r['open']<lo)
        for prefix,s in [('local_',s5),('major_',s30)]:
            rec.update({prefix+k:v for k,v in s.items()})
        rec['trend_pair']=str(s30['trend'])+'/'+str(s5['trend']) if s30['st'] is not None and s5['st'] is not None else 'UNAVAILABLE'
        output.append(rec); print(day,outcome,rec['trend_pair'],'GAP',rec['opening_gap_pct'],'PREV',rec['previous_session_return_pct'],flush=True)
    counts=Counter(r['outcome'] for r in output); require(counts=={'WIN':9,'LOSS':20},'BW outcome parity failed')
    numeric=['previous_session_return_pct','previous_last30_return_pct','opening_gap_pct','opening_body_pct','open_vs_previous_high_pct','open_vs_previous_low_pct','open_previous_range_location']+[p+k for p in ('local_','major_') for k in ('trend_age_bars','distance_pct','distance_atr','st_change')]
    comparisons=[]
    for k in numeric:
        rec={'feature':k}
        for g in ('WIN','LOSS'):
            vals=[r[k] for r in output if r['outcome']==g and r[k] is not None]
            rec.update({g.lower()+'_n':len(vals),g.lower()+'_median':statistics.median(vals) if vals else None,g.lower()+'_min':min(vals) if vals else None,g.lower()+'_max':max(vals) if vals else None})
        comparisons.append(rec)
    groups=[]
    for pair in sorted({r['trend_pair'] for r in output}):
        subset=[r for r in output if r['trend_pair']==pair]
        groups.append(dict(trend_pair=pair,trades=len(subset),winners=sum(r['outcome']=='WIN' for r in subset),losers=sum(r['outcome']=='LOSS' for r in subset),net_sum_pct=round(sum(r['control_net'] for r in subset),6)))
    report=dict(experiment='EXP40BY',trades=29,control_outcomes=dict(counts),context_candles=len(rows),trend_pairs=groups,source_hashes={k:v[0] for k,v in {**DATA,**TRADES}.items()},context_module_sha256=hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest(),notes=['Historical descriptive audit; no replay or threshold selection. Control labels are BR1/BK1, not baseline BR0/BK0.','All IEX context datasets concatenated chronologically, including November warmup. This context is not a claim of exact original indicator-history parity.','Snapshots calculated on prefixes only. Major snapshot uses previous completed 30-minute candle; local uses completed opening five-minute candle. Prior-session range is not a confirmed swing-pivot model.','Calendar coverage inherited from fingerprinted files; no independent calendar verification. No orders or production changes.'])
    OUT.mkdir(parents=True,exist_ok=False)
    for name,records in [('events.csv',output),('feature_comparison.csv',comparisons),('trend_pairs.csv',groups)]:
        with (OUT/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(records[0])); w.writeheader(); w.writerows(records)
    with (OUT/'summary.json').open('x') as f: json.dump(report,f,indent=2,allow_nan=False); f.write('\n')
    print(json.dumps(report,indent=2)); print('29 TRADE CONTEXT AUDIT PASSED. Saved:',OUT)

if __name__=='__main__': main()
