#!/usr/bin/env python3
"""EXP40BD: all 51 IEX reference openings, read-only collection."""
import datetime as dt
import hashlib
import json
import time
from collections import defaultdict
from pathlib import Path
import aimn_exp40bb_opening_minute_downloader as bb

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'instance/exp40bd_all_opening_minutes'
PERIODS = {'SEP_OCT': 43, 'NOV': 8}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def compare(day, rows, expected, reference):
    bytime = {r['timestamp']: r for r in rows}
    checks = []
    for i in (0, 5):
        stamps = expected[i:i+5]
        missing = [s for s in stamps if s not in bytime]
        agg = bb.aggregate([bytime[s] for s in stamps]) if not missing else None
        ref = reference[stamps[0]]
        delta = {k: agg[k]-ref[k] for k in ('open','high','low','close','volume')} if agg else None
        match = delta is not None and all(abs(delta[k]) < 1e-8 for k in ('open','high','low','close'))
        checks.append(dict(start=stamps[0], missing=missing, aggregate=agg, reference=ref,
                           delta=delta, ohlc_match=match, volume_match=delta is not None and abs(delta['volume']) < 1e-8))
    return checks


def main():
    if OUT.exists():
        raise FileExistsError(f'Refusing to overwrite {OUT}')
    plans = []
    hashes = {}
    for period, n in PERIODS.items():
        rel, sha = bb.FILES[period]
        raw = (ROOT/'kiss/visual_research'/rel).read_bytes()
        if digest(raw) != sha:
            raise ValueError(f'Reference fingerprint mismatch: {period}')
        hashes[period] = sha
        rows = json.loads(raw)
        days = defaultdict(list)
        for r in rows:
            days[r['timestamp'][:10]].append(r)
        if len(days) != n or len(rows) != n*78:
            raise ValueError(f'Unexpected session counts: {period}')
        prev = None
        for day, candles in sorted(days.items()):
            start = dt.datetime.fromisoformat(day+' 09:30:00')
            expected = [(start+dt.timedelta(minutes=5*i)).isoformat(sep=' ') for i in range(78)]
            if [r['timestamp'] for r in candles] != expected:
                raise ValueError(f'Invalid reference session: {day}')
            plans.append((period, day, {r['timestamp']:r for r in candles}, prev))
            prev = candles[-1]
    key, secret = bb.source.credentials()
    report = []
    for period, day, reference, prev in plans:
        rows, expected = bb.fetch(day, key, secret)
        checks = compare(day, rows, expected, reference)
        report.append(dict(period=period, date=day, previous_reference_close=prev,
                           minutes=rows, checks=checks))
        print(period, day, 'MINUTES', len(rows), 'BOTH_OHLC_MATCH',
              all(c['ohlc_match'] for c in checks), flush=True)
        time.sleep(.15)
    OUT.mkdir(parents=True, exist_ok=False)
    payload = (json.dumps(report, indent=2, allow_nan=False)+'\n').encode()
    (OUT/'opening_minutes.json').write_bytes(payload)
    def stats(group):
        return dict(sessions=len(group), minutes=sum(len(r['minutes']) for r in group),
                    complete_sessions=sum(len(r['minutes'])==10 for r in group),
                    both_ohlc_matches=sum(all(c['ohlc_match'] for c in r['checks']) for r in group),
                    both_volume_matches=sum(all(c['volume_match'] for c in r['checks']) for r in group),
                    prior_close_available=sum(r['previous_reference_close'] is not None for r in group))
    manifest = dict(experiment='EXP40BD', symbol='NVDA', feed='iex', adjustment='raw',
                    timezone='America/New_York', timeframe='1Min', window='09:30–09:39',
                    collected_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                    expected_minutes=510, totals=stats(report),
                    periods={p:stats([r for r in report if r['period']==p]) for p in PERIODS},
                    source_hashes=hashes, output_sha256=digest(payload),
                    notes=['All reference sessions, regardless of entry or outcome.',
                           'Missing minutes never fabricated; unmatched sessions retained and flagged.',
                           'Previous close absent on first session of each file; no cross-file gap assumptions.',
                           'First five minutes are potential early-entry features; second five minutes are retrospective for 09:35 entry.',
                           'Historical discovery only; no trading replay or orders.'])
    (OUT/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2))
    print('Saved:', OUT)
    print('DATA ONLY — no orders, no strategy changes')

if __name__ == '__main__':
    main()
