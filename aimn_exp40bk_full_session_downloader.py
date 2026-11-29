#!/usr/bin/env python3
"""EXP40BK data preparation. Historical IEX data only; no orders."""
import datetime as dt
import hashlib
import json
import math
import time
import urllib.request
import urllib.parse
from pathlib import Path
from zoneinfo import ZoneInfo
import aimn_exp40bb_opening_minute_downloader as bb

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'instance/exp40bk_full_session_data'
BD = ROOT / 'instance/exp40bd_all_opening_minutes/opening_minutes.json'
BD_SHA = '3eb53dcb4378680bbaa6ac01643520105e7c373c4b202d93f1e2a37c80c62c3b'
DATES = {'SEP_OCT': ['2026-09-08','2026-09-11','2026-09-16','2026-09-17','2026-10-06','2026-10-09','2026-10-19','2026-10-28'], 'NOV': ['2026-11-17','2026-11-18','2026-11-23']}
NY = ZoneInfo('America/New_York')
FIELDS = ('open','high','low','close','volume')

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def expected(day, interval=1):
    start = dt.datetime.fromisoformat(day+' 09:30:00')
    return [(start+dt.timedelta(minutes=i)).isoformat(sep=' ') for i in range(0,390,interval)]

def fetch(day,key,secret):
    start = dt.datetime.combine(dt.date.fromisoformat(day),dt.time(9,30),NY)
    end = start+dt.timedelta(minutes=390)
    q = dict(symbols='NVDA',timeframe='1Min',start=start.astimezone(dt.timezone.utc).isoformat(),end=end.astimezone(dt.timezone.utc).isoformat(),limit=10000,adjustment='raw',feed='iex',sort='asc')
    rows=[]; tokens=set()
    while True:
        req=urllib.request.Request('https://data.alpaca.markets/v2/stocks/bars?'+urllib.parse.urlencode(q),headers={'APCA-API-KEY-ID':key,'APCA-API-SECRET-KEY':secret,'Accept':'application/json','User-Agent':'AIMn-EXP40BK-readonly'})
        with urllib.request.urlopen(req,timeout=40) as response:
            payload=json.load(response)
        for bar in payload.get('bars',{}).get('NVDA',[]):
            stamp=dt.datetime.fromisoformat(bar['t'].replace('Z','+00:00')).astimezone(NY)
            if not start<=stamp<end: continue
            if stamp.second or stamp.microsecond: raise ValueError('Non-minute timestamp: '+day)
            row=dict(timestamp=stamp.strftime('%Y-%m-%d %H:%M:%S'),**{k:float(bar[v]) for k,v in zip(FIELDS,('o','h','l','c','v'))})
            if not all(math.isfinite(row[k]) for k in FIELDS) or row['volume']<0 or row['low']<=0 or row['low']>min(row['open'],row['close']) or row['high']<max(row['open'],row['close']):
                raise ValueError('Invalid OHLCV: '+day)
            rows.append(row)
        token=payload.get('next_page_token')
        if not token: break
        if token in tokens: raise ValueError('Repeated page token')
        tokens.add(token); q['page_token']=token
    rows.sort(key=lambda r:r['timestamp'])
    stamps=[r['timestamp'] for r in rows]
    if len(set(stamps))!=len(stamps) or not set(stamps)<=set(expected(day)):
        raise ValueError('Invalid minute timestamps: '+day)
    return rows

def aggregate(rows):
    return dict(open=rows[0]['open'],high=max(r['high'] for r in rows),low=min(r['low'] for r in rows),close=rows[-1]['close'],volume=sum(r['volume'] for r in rows))

def compare(day,rows,reference,opening):
    bytime={r['timestamp']:r for r in rows}; stamps=expected(day)
    checks=[]
    for i in range(0,390,5):
        group=stamps[i:i+5]; missing=[s for s in group if s not in bytime]
        agg=aggregate([bytime[s] for s in group]) if not missing else None
        ref=reference[group[0]]
        delta={k:agg[k]-ref[k] for k in FIELDS} if agg is not None else None
        checks.append(dict(start=group[0],missing=missing,aggregate=agg,reference=ref,delta=delta,ohlc_match=delta is not None and all(abs(delta[k])<1e-8 for k in FIELDS[:4]),volume_match=delta is not None and abs(delta['volume'])<1e-8))
    opening_match=len(opening)==10 and all(r['timestamp']==s and s in bytime and all(abs(r[k]-bytime[s][k])<1e-8 for k in FIELDS) for r,s in zip(opening,stamps[:10]))
    return checks,opening_match

def main():
    if OUT.exists(): raise FileExistsError('Refusing to overwrite '+str(OUT))
    raw=BD.read_bytes()
    if digest(raw)!=BD_SHA: raise ValueError('BD fingerprint mismatch')
    bd={(r['period'],r['date']):r for r in json.loads(raw)}
    plans=[]; hashes={}
    for period,dates in DATES.items():
        rel,sha=bb.FILES[period]; raw=(ROOT/'kiss/visual_research'/rel).read_bytes()
        if digest(raw)!=sha: raise ValueError('Reference fingerprint mismatch: '+period)
        hashes[period]=sha; ref={r['timestamp']:r for r in json.loads(raw)}
        for day in dates:
            stamps=expected(day,5); reference={s:ref[s] for s in stamps}; opening=bd[(period,day)]['minutes']
            if len(opening)!=10: raise ValueError('Invalid BD opening: '+day)
            plans.append((period,day,reference,opening))
    key,secret=bb.source.credentials(); report=[]
    for period,day,reference,opening in plans:
        rows=fetch(day,key,secret); checks,opening_match=compare(day,rows,reference,opening)
        report.append(dict(period=period,date=day,minutes=rows,checks=checks,bd_opening_match=opening_match))
        print(period,day,'MINUTES',len(rows),'OHLC',sum(c['ohlc_match'] for c in checks),'VOLUME',sum(c['volume_match'] for c in checks),'BD_MATCH',opening_match,flush=True)
        time.sleep(.15)
    payload=(json.dumps(report,indent=2,allow_nan=False)+'\n').encode()
    totals=dict(sessions=len(report),minutes=sum(len(r['minutes']) for r in report),complete_sessions=sum(len(r['minutes'])==390 for r in report),ohlc_matches=sum(c['ohlc_match'] for r in report for c in r['checks']),volume_matches=sum(c['volume_match'] for r in report for c in r['checks']),bd_opening_matches=sum(r['bd_opening_match'] for r in report))
    passed=totals==dict(sessions=11,minutes=4290,complete_sessions=11,ohlc_matches=858,volume_matches=858,bd_opening_matches=11)
    manifest=dict(experiment='EXP40BK_DATA',symbol='NVDA',feed='iex',adjustment='raw',timezone='America/New_York',timeframe='1Min',collected_utc=dt.datetime.now(dt.timezone.utc).isoformat(),source_hashes=hashes,bd_sha256=BD_SHA,output_sha256=digest(payload),totals=totals,full_parity=passed,notes=['Historical candidate dates only. No future cohort data. Missing minutes not fabricated. No orders or strategy changes.'])
    OUT.mkdir(parents=True,exist_ok=False)
    (OUT/'full_session_minutes.json').write_bytes(payload)
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2)); print('Saved:',OUT)
    print('DATA PARITY PASSED' if passed else 'DATA PARITY FAILED — DO NOT REPLAY')

if __name__=='__main__': main()
