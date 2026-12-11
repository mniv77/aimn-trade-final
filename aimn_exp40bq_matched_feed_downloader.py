#!/usr/bin/env python3
"""EXP40BQ: matched IEX historical acquisition only. No orders or replay."""
import datetime as dt
import hashlib
import json
import math
import time
from pathlib import Path
import aimn_exp127_alpaca_holdout_downloader as source
import aimn_exp40bk_full_session_downloader as bk

ROOT = Path(__file__).resolve().parent
ORIGINAL = ROOT / 'kiss/visual_research/aimn_nvda_candles.json'
ORIGINAL_SHA = '020dd41d6a023f236d5bd62e38b98dc2e141a3761280c69aec7ec1c58f0d8f50'
OUT = ROOT / 'instance/exp40bq_matched_feed_data'
FIELDS = ('open', 'high', 'low', 'close', 'volume')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, indent=2, allow_nan=False) + '\n').encode('utf-8')


def validate(row):
    if not all(math.isfinite(row[k]) for k in FIELDS):
        raise ValueError('Nonfinite candle')
    if (row['volume'] < 0 or row['low'] <= 0 or
            row['low'] > min(row['open'], row['close']) or
            row['high'] < max(row['open'], row['close'])):
        raise ValueError('Invalid OHLCV')


def main():
    if OUT.exists():
        raise FileExistsError('Refusing to overwrite ' + str(OUT))
    raw = ORIGINAL.read_bytes()
    if digest(raw) != ORIGINAL_SHA:
        raise ValueError('Original discovery fingerprint mismatch')
    original = json.loads(raw)
    dates = sorted({r['timestamp'][:10] for r in original})
    expected = [s for day in dates for s in bk.expected(day, 5)]
    if (len(dates) != 60 or dates[0] != '2026-06-04' or
            dates[-1] != '2026-08-28' or
            [r['timestamp'] for r in original] != expected):
        raise ValueError('Original session calendar mismatch')
    key, secret = source.credentials()
    source.START = dates[0] + 'T00:00:00Z'
    source.END = (dt.date.fromisoformat(dates[-1]) + dt.timedelta(days=1)).isoformat() + 'T00:00:00Z'
    raw5 = source.fetch('NVDA', 'iex', key, secret)
    rows5, outside = source.convert(raw5)
    for row in rows5:
        validate(row)
    ref = {r['timestamp']: r for r in rows5}
    unexpected = sorted(set(ref) - set(expected))
    missing5 = sorted(set(expected) - set(ref))
    print('FIVE MINUTE:', len(rows5), 'MISSING:', len(missing5),
          'UNEXPECTED:', len(unexpected), flush=True)
    reports = []
    for day in dates:
        rows = bk.fetch(day, key, secret)
        for row in rows:
            validate(row)
        bytime = {r['timestamp']: r for r in rows}
        stamps = bk.expected(day)
        checks = []
        for i in range(0, 390, 5):
            group = stamps[i:i+5]
            absent = [s for s in group if s not in bytime]
            agg = bk.aggregate([bytime[s] for s in group]) if not absent else None
            reference = ref.get(group[0])
            delta = ({k: agg[k] - reference[k] for k in FIELDS}
                     if agg is not None and reference is not None else None)
            checks.append(dict(start=group[0], missing=absent,
                               aggregate=agg, reference=reference, delta=delta,
                               ohlc_match=delta is not None and all(abs(delta[k]) < 1e-8 for k in FIELDS[:4]),
                               volume_match=delta is not None and abs(delta['volume']) < 1e-8))
        reports.append(dict(period='JUN_AUG_IEX', date=day, minutes=rows, checks=checks))
        print(day, 'MINUTES', len(rows), 'OHLC', sum(c['ohlc_match'] for c in checks),
              'VOLUME', sum(c['volume_match'] for c in checks), flush=True)
        time.sleep(.15)
    totals = dict(sessions=len(reports), five_minute_candles=len(rows5),
                  minutes=sum(len(r['minutes']) for r in reports),
                  complete_sessions=sum(len(r['minutes']) == 390 for r in reports),
                  ohlc_matches=sum(c['ohlc_match'] for r in reports for c in r['checks']),
                  volume_matches=sum(c['volume_match'] for r in reports for c in r['checks']),
                  fully_matched_sessions=sum(all(c['ohlc_match'] and c['volume_match'] for c in r['checks']) for r in reports))
    payload5 = encode(rows5)
    payload1 = encode(reports)
    manifest = dict(experiment='EXP40BQ_DATA', symbol='NVDA', feed='iex', adjustment='raw',
                    timezone='America/New_York', start=dates[0], last=dates[-1],
                    original_sha256=ORIGINAL_SHA, five_minute_sha256=digest(payload5),
                    full_session_minutes_sha256=digest(payload1), totals=totals,
                    missing_five_minute=missing5, unexpected_five_minute=unexpected,
                    outside_regular_session_removed=outside,
                    full_parity=(not missing5 and not unexpected and totals['fully_matched_sessions'] == 60),
                    collected_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
                    notes=['Historical discovery dates, not an independent holdout.',
                           'Session calendar inherited from frozen discovery file, not independently verified.',
                           'Missing minutes are not fabricated; mismatches retained.',
                           'No replay authorization implied by data collection. No orders.'])
    OUT.mkdir(parents=True, exist_ok=False)
    for name, payload in [('nvda_jun_aug_2026_5m_iex.json', payload5),
                          ('full_session_minutes.json', payload1), ('manifest.json', encode(manifest))]:
        with (OUT / name).open('xb') as f:
            f.write(payload)
    print(json.dumps(manifest, indent=2))
    print('DATA ONLY — no orders, no production changes.')


if __name__ == '__main__':
    main()
