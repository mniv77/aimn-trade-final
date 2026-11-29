#!/usr/bin/env python3
"""EXP40BB: read-only opening minute data pilot; no strategy changes."""
import csv, datetime as dt, hashlib, json, math, time
import urllib.request, urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
import aimn_exp127_alpaca_holdout_downloader as source

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'instance/exp40bb_opening_minute_data'
NY = ZoneInfo('America/New_York')
FILES = {
    'JUN_AUG': ('aimn_nvda_candles.json', '020dd41d6a023f236d5bd62e38b98dc2e141a3761280c69aec7ec1c58f0d8f50'),
    'SEP_OCT': ('independent_holdout_exp127/nvda_sep_oct_2026_5m_iex.json', '3e944cd4cdeba1adb650804a0a3e81d5355c225d9ad05546176b1de8ef9e9718'),
    'NOV': ('independent_holdout_exp40l/nvda_2026-11-16_2026-11-25_5m_iex.json', 'eabb5477fc612d1d7ad21973282bc2a527c94da26fefdb9931172c89950b572d'),
}

def fetch(day, key, secret):
    start = dt.datetime.combine(dt.date.fromisoformat(day), dt.time(9,30), NY)
    end = start + dt.timedelta(minutes=10)
    q = dict(symbols='NVDA', timeframe='1Min', start=start.astimezone(dt.timezone.utc).isoformat(), end=end.astimezone(dt.timezone.utc).isoformat(), limit=10000, adjustment='raw', feed='iex', sort='asc')
    req = urllib.request.Request('https://data.alpaca.markets/v2/stocks/bars?' + urllib.parse.urlencode(q), headers={'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret,'Accept':'application/json','User-Agent':'AIMn-EXP40BB-readonly'})
    with urllib.request.urlopen(req, timeout=40) as response:
        payload = json.load(response)
    if payload.get('next_page_token'):
        raise ValueError('Unexpected pagination for ten-minute request')
    rows = []
    for bar in payload.get('bars', {}).get('NVDA', []):
        stamp = dt.datetime.fromisoformat(bar['t'].replace('Z','+00:00')).astimezone(NY)
        if not start <= stamp < end:
            continue
        row = dict(timestamp=stamp.strftime('%Y-%m-%d %H:%M:%S'), **{k:float(bar[v]) for k,v in [('open','o'),('high','h'),('low','l'),('close','c'),('volume','v')]})
        if not all(math.isfinite(row[k]) for k in ('open','high','low','close','volume')) or row['volume']<0 or row['low']<=0 or row['low']>min(row['open'],row['close']) or row['high']<max(row['open'],row['close']):
            raise ValueError('Invalid minute OHLCV: '+day)
        rows.append(row)
    rows.sort(key=lambda r:r['timestamp'])
    expected=[(start+dt.timedelta(minutes=i)).strftime('%Y-%m-%d %H:%M:%S') for i in range(10)]
    if len({r['timestamp'] for r in rows})!=len(rows) or any(r['timestamp'] not in expected for r in rows):
        raise ValueError('Invalid minute timestamps: '+day)
    return rows, expected

def aggregate(rows):
    return dict(open=rows[0]['open'], high=max(r['high'] for r in rows), low=min(r['low'] for r in rows), close=rows[-1]['close'], volume=sum(r['volume'] for r in rows))

def main():
    if OUT.exists():
        raise FileExistsError(str(OUT))
    paired=ROOT/'kiss/results/exp40az_two_candle_opening_replay/paired_comparison.csv'
    cases=list(csv.DictReader(paired.open(newline='')))
    assert len(cases)==30 and len({(r['period'],r['date']) for r in cases})==30
    assert sum(r['confirmed']=='True' for r in cases)==17
    refs={}
    for period,(rel,sha) in FILES.items():
        path=ROOT/'kiss/visual_research'/rel
        raw=path.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==sha, rel
        rows=json.loads(raw)
        refs[period]={r['timestamp']:r for r in rows}
    key,secret=source.credentials()
    report=[]
    for case in cases:
        day,period=case['date'],case['period']
        rows,expected=fetch(day,key,secret)
        bytime={r['timestamp']:r for r in rows}
        checks=[]
        for i in (0,5):
            stamps=expected[i:i+5]
            ref=refs[period][stamps[0]]
            missing=[s for s in stamps if s not in bytime]
            agg=aggregate([bytime[s] for s in stamps]) if not missing else None
            delta={k:agg[k]-ref[k] for k in ('open','high','low','close','volume')} if agg else None
            match=bool(delta is not None and all(abs(delta[k])<1e-8 for k in ('open','high','low','close')))
            checks.append(dict(start=stamps[0],missing=missing,aggregate=agg,reference=ref,delta=delta,ohlc_match=match))
        report.append(dict(period=period,date=day,minutes=rows,checks=checks))
        print(period,day,'MINUTES',len(rows),'FIRST_OHLC_MATCH',checks[0]['ohlc_match'],'SECOND_OHLC_MATCH',checks[1]['ohlc_match'],flush=True)
        time.sleep(.15)
    OUT.mkdir(parents=True,exist_ok=False)
    payload=json.dumps(report,indent=2,allow_nan=False)+'\n'
    (OUT/'opening_minutes.json').write_text(payload)
    manifest=dict(symbol='NVDA',feed='iex',adjustment='raw',timezone='America/New_York',timeframe='1Min',collected_utc=dt.datetime.now(dt.timezone.utc).isoformat(),cases=len(report),minutes=sum(len(r['minutes']) for r in report),complete_cases=sum(len(r['minutes'])==10 for r in report),first_ohlc_matches=sum(r['checks'][0]['ohlc_match'] for r in report),both_ohlc_matches=sum(all(c['ohlc_match'] for c in r['checks']) for r in report),paired_sha256=hashlib.sha256(paired.read_bytes()).hexdigest(),source_hashes={p:s for p,(_,s) in FILES.items()},output_sha256=hashlib.sha256(payload.encode()).hexdigest(),notes=['Pilot limited to existing 30 opening candidates, not all sessions.','Missing minutes are not fabricated. OHLC matches checked separately from volume.','First five minutes only for future early-entry features; second five minutes retrospective only.','Original discovery feed may differ from IEX. No strategy replay or orders.'])
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2)); print('Saved:',OUT)
    print('DATA ONLY — no orders, no strategy changes')

if __name__=='__main__':
    main()
