#!/usr/bin/env python3
"""EXP40CB: expanded matched-feed opening opportunity audit. No orders."""
import csv
import hashlib
import json
from pathlib import Path
import aimn_exp40be_opening_trajectory_audit as be

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'instance/exp40bq_matched_feed_data'
OUT = ROOT / 'kiss/results/exp40cb_opening_opportunity_audit'
SOURCES = {
    DATA / 'nvda_jun_aug_2026_5m_iex.json': '77f8abdd98898dbe42710cd0291abf1f119193e92a6738284a4fe05b6f2e53d1',
    DATA / 'full_session_minutes.json': '438911b3b304a6d5d600a0539f068d27b78e0ca0d7bd6c7944875ad50b51a915',
}

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def main():
    require(not OUT.exists(), 'Refusing overwrite: ' + str(OUT))
    loaded = []
    for path, expected in SOURCES.items():
        raw = path.read_bytes()
        require(hashlib.sha256(raw).hexdigest() == expected, 'Fingerprint mismatch: ' + str(path))
        loaded.append(json.loads(raw))
    five, sessions = loaded
    dates = sorted({r['timestamp'][:10] for r in five})
    byday = {s['date']: s for s in sessions}
    require(len(five) == 4680 and len(dates) == len(sessions) == len(byday) == 60 and set(dates) == set(byday), 'Unexpected cohort')
    require([r['timestamp'] for r in five] == sorted({r['timestamp'] for r in five}), 'Invalid 5m ordering')
    rows = []
    previous = None
    for day in dates:
        ref = [r for r in five if r['timestamp'][:10] == day]
        require(len(ref) == 78, 'Incomplete 5m session ' + day)
        require(ref[0]['timestamp'] == day + ' 09:30:00' and ref[-1]['timestamp'] == day + ' 15:55:00', 'Invalid session boundaries ' + day)
        s = byday[day]
        minutes = s['minutes'][:10]
        checks = s['checks'][:2]
        require(len(minutes) == 10 and len(checks) == 2, 'Missing opening data ' + day)
        for i, check in enumerate(checks):
            group = minutes[i*5:i*5+5]
            require([r['timestamp'] for r in group] == [f'{day} 09:{30+i*5+j}:00' for j in range(5)], 'Minute alignment ' + day)
            agg = dict(open=group[0]['open'], high=max(r['high'] for r in group), low=min(r['low'] for r in group), close=group[-1]['close'], volume=sum(r['volume'] for r in group))
            require(check['start'] == ref[i]['timestamp'] and not check['missing'] and check['ohlc_match'] and check['volume_match'], 'Opening parity failed ' + day)
            require(all(abs(v-ref[i][k]) < 1e-8 and abs(v-check['reference'][k]) < 1e-8 for k,v in agg.items()), 'Independent opening aggregation mismatch ' + day)
        row = be.audit(dict(period='JUN_AUG_IEX', date=day, minutes=minutes, checks=checks, previous_reference_close=previous))
        rows.append(row)
        previous = ref[-1]
    selected = [r for r in rows if r['original_candidate'] is True]
    other = [r for r in rows if r['original_candidate'] is False]
    unknown = [r for r in rows if r['original_candidate'] is None]
    require((len(selected),len(other),len(unknown)) == (18,41,1), 'BQ population mismatch')
    with (ROOT/'kiss/results/exp40bq_expanded_replay/candidates.csv').open(newline='') as f:
        candidates = list(csv.DictReader(f))
    require(len(candidates)==18 and {r['date'] for r in candidates} == {r['date'] for r in selected}, 'BQ candidate dates mismatch')
    for row in selected:
        c = next(r for r in candidates if r['date']==row['date'])
        require(abs(float(c['gap_pct'])-row['gap_pct'])<1e-8 and abs(float(c['first_body_pct'])-row['first_body_pct'])<1e-8, 'BQ candidate feature mismatch '+row['date'])
    groups = {'original_candidates':selected,'other_sessions':other,'unknown_prior_close':unknown}
    results = {k:be.stats(v) for k,v in groups.items()}
    quadrants = {}
    for gap_up in (True,False):
        for bearish in (True,False):
            name = ('GAP_UP' if gap_up else 'GAP_NONPOSITIVE')+'_'+('BEARISH' if bearish else 'NONBEARISH')
            quadrants[name] = be.stats([r for r in selected+other if (r['gap_pct']>0)==gap_up and (r['first_body_pct']<0)==bearish])
    opportunities = [r for r in other if r['future_terminal_covers_fee']]
    summary = dict(experiment='EXP40CB', source_hashes={str(k.relative_to(ROOT)):v for k,v in SOURCES.items()}, be_module_sha256=hashlib.sha256(Path(be.__file__).read_bytes()).hexdigest(), exact_bq_candidate_parity=True, opening_groups_matched=120, fee_proxy_pct=0.2, results=results, gap_body_groups=quadrants, unselected_terminal_fee_proxy_dates=[r['date'] for r in opportunities], notes=['Historical discovery only; no fitting or new rules.', 'BE simple-price denominator and 0.2% fee proxy retained for comparability, not inverse-return replay P&L.', 'All future fields are retrospective labels only. No stop or fill simulation; unselected opportunities are not proven missed profitable trades.', 'First session has unknown previous close. Missing August 14 13:06 minute lies outside opening evaluation window.', 'No orders or production changes.'])
    OUT.mkdir(parents=True,exist_ok=False)
    for name, records in [('opening_trajectory_audit.csv',rows),('unselected_terminal_opportunities.csv',opportunities)]:
        with (OUT/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(records)
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    print('120 OPENING GROUPS MATCHED. EXACT BQ CANDIDATE PARITY PASSED.')
    print(json.dumps(summary,indent=2,allow_nan=False))
    print('Saved:',OUT)

if __name__=='__main__':
    main()
