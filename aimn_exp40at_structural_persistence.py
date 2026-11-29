#!/usr/bin/env python3
"""EXP40AT: discovery-only confirmation persistence, frozen AM3 execution."""
import json, hashlib
from pathlib import Path
from collections import Counter, defaultdict
from bisect import bisect_right
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'kiss/results/exp40at_structural_persistence'
AM=ROOT/'aimn_exp40am_relative_trajectory_replay.py'
assert hashlib.sha256(AM.read_bytes()).hexdigest()=='f19067752e1a917da0a277a9bf4e363e57632b9fced7eac8ce4f28a0c382b79f', 'Frozen AM source mismatch'
import aimn_exp40am_relative_trajectory_replay as am
aj,ak,ai,ab,aa,m,b,k,v,ae=am.aj,am.ak,am.ai,am.ab,am.aa,am.m,am.b,am.k,am.v,am.ae
POLICIES={'AT0':(1,False),'AT1':(2,False),'AT2':(3,False),'AT3':(3,True)}

def monitor(rows,early,s5,s30,name):
    limit,structural=POLICIES[name]
    avail=[z['available_time'] for z in s30]
    signals={}; audit=[]; pending=None
    def resolve(status,i):
        nonlocal pending
        pending.update(status=status,resolution_time=rows[i]['timestamp'])
        pending=None
    for i,r in enumerate(rows):
        stamp=r['timestamp']; clock=stamp[11:16]; had_pending=pending is not None
        if pending is not None:
            orig=pending['warning_index']; age=i-orig
            j=bisect_right(avail,s5[i]['available_time'])-1
            if stamp[:10]!=rows[orig]['timestamp'][:10] or clock>='15:30': resolve('SESSION_OR_CUTOFF',i)
            elif j<0 or s30[j]['st'] is None or s30[j]['trend']!='SHORT': resolve('MAJOR_CONTEXT_LOST',i)
            elif r['high']>=pending['original_peak']: resolve('PEAK_INVALIDATED',i)
            else:
                prev=rows[i-1]; hh=r['high']<prev['high']; ll=r['low']<prev['low']; cc=r['close']<prev['close']
                if hh and cc:
                    signals[i]=dict(detector='AJ1' if name=='AT0' else name,warning_time=rows[orig]['timestamp'],delay_bars=age,st5=s5[i]['trend'],st30=s30[j]['trend'],major_available=s30[j]['available_time'])
                    pending['delay_bars']=age; resolve('AUTHORIZED',i)
                elif age>=limit: resolve('EXPIRED',i)
                elif structural and not (hh and ll): resolve('STRUCTURE_LOST',i)
        if i in early:
            rec=dict(warning_time=stamp,warning_index=i,original_peak=rows[i-1]['high'],status='PENDING',resolution_time='',delay_bars=None)
            audit.append(rec)
            if clock>='15:30': rec.update(status='SESSION_OR_CUTOFF',resolution_time=stamp)
            elif had_pending: rec.update(status='OVERLAPPING_IGNORED',resolution_time=stamp)
            else: pending=rec
    if pending is not None: resolve('END_OF_DATA',len(rows)-1)
    assert len(audit)==len(early) and all(r['status']!='PENDING' for r in audit)
    assert len(signals)==sum(r['status']=='AUTHORIZED' for r in audit)
    return signals,audit

def features(rows,signals):
    days=defaultdict(list); index={}
    for r in rows:
        day=days[r['timestamp'][:10]]; index[r['timestamp']]=(day,len(day)); day.append(r)
    out={}
    for i,s in signals.items():
        day,j=index[rows[i]['timestamp']]; dd,w=index[s['warning_time']]
        assert day is dd and j-w==s['delay_bars'] and 1<=j-w<=3 and w>=1
        out[i]={n:ak.features(day,w-1,j,n)['retracement'] for n in (6,12)}
    return out

def main():
    if OUT.exists(): raise FileExistsError(OUT)
    ab.check_sources(); prior=[]; results={}; report={'research_only':True,'discovery_only':True,'notes':['AT0 exact frozen AM3 parity. AT1/2 extend AJ1 to 2/3 bars. AT3 permits a nonconfirming bar only if both high and low decline; confirmation remains lower high and lower close.','Original peak and major context invalidation take priority; earliest pending warning owns window. W12 origin fixed before original peak.','All periods previously inspected; no independent validation or production changes. Net trade sums, not portfolio returns.'], 'periods':{},'combined':{}}
    expired=[]; files={}
    for period,src,sha,n,*_ in ae.ad.SETS:
        data=m.load(src,sha); v.validate_rows(data,n,data[0]['timestamp'],data[-1]['timestamp'])
        warm=m.load(m.WARM,'d038f8c34226810c0ef397fee3a393c2757535f12e5243da7f35674ac548d3ec') if period=='NOV' else prior
        rows=warm+data; prior=rows; start=data[0]['timestamp']
        assert [r['timestamp'] for r in rows]==sorted({r['timestamp'] for r in rows})
        s5=m.snapshots(rows,5); s30=m.snapshots(m.aggregate(rows),30); early=ai.focus(rows,start,s5)
        base,ba=aj.monitor(rows,early,s5,s30,'AJ1'); baseline={r['warning_time']:r for r in ba if r['status']=='EXPIRED'}
        report['periods'][period]={}
        for name in POLICIES:
            signals,audit=monitor(rows,early,s5,s30,name); f=features(rows,signals)
            if name=='AT0':
                assert signals==base and audit==ba and f==am.features(rows,base)
            selected={}; gates=[]
            for i,s in signals.items():
                val=f[i][12]; decision='MISSING' if val is None else 'PASS' if val>=.6 else 'BELOW_THRESHOLD'
                gates.append(dict(signal_time=rows[i]['timestamp'],warning_time=s['warning_time'],w6=f[i][6],w12=val,decision=decision))
                if decision=='PASS': selected[i]=dict(s)
            t,ev,op,a=aa.replay(rows,True,lambda i:(True,dict(selected[i])),True,True,True,warning='bullish_upper_close',entry_detector=lambda i:i in selected,supplemental='higher_high')
            ai.check(t,a,op,start,{rows[i]['timestamp'] for i in selected})
            if name=='AT0':
                for suffix,rr in [('trades',t),('candidates',a),('gate',gates)]: k.e.verify_csv(rr,am.OUT/f'{period}_AM3_{suffix}.csv')
                print(period,'FROZEN AM3 PARITY PASSED',flush=True)
            results[period,name]=t
            report['periods'][period][name]=dict(**ab.metrics(t),authorizations=len(signals),gate_pass=len(selected),warning_statuses=dict(Counter(r['status'] for r in audit)),candidate_statuses=dict(Counter(r['status'] for r in a)))
            gm={r['warning_time']:r for r in gates}; cm={r['warning_time']:r for r in a}; tm={r['signal_time']:r for r in t}
            for r in audit:
                if r['warning_time'] not in baseline: continue
                g=gm.get(r['warning_time'],{}); c=cm.get(r['warning_time'],{}); tr=tm.get(c.get('signal_time'),{})
                expired.append(dict(period=period,variant=name,warning_time=r['warning_time'],baseline_status='EXPIRED',status=r['status'],resolution_time=r['resolution_time'],delay_bars=r['delay_bars'],w12=g.get('w12'),gate=g.get('decision'),candidate=c.get('status'),trade_net_pct=tr.get('net_pnl_pct')))
            for suffix,rr in [('trades',t),('candidates',a),('gate',gates),('warnings',audit)]: files[f'{period}_{name}_{suffix}.csv']=rr
            print(period,name,json.dumps(report['periods'][period][name]),flush=True)
    for name in POLICIES:
        trades=[r for (p,n),tt in results.items() if n==name for r in tt]; rr=[r for r in expired if r['variant']==name]
        assert len(rr)==61
        report['combined'][name]=dict(**ab.metrics(trades),original_expired_count=len(rr),original_expired_statuses=dict(Counter(r['status'] for r in rr)),original_expired_gate_pass=sum(r['gate']=='PASS' for r in rr),original_expired_trades=sum(r['trade_net_pct'] is not None for r in rr))
    assert report['combined']['AT0']['net_sum_pct']==.946169
    OUT.mkdir(parents=True,exist_ok=False)
    for name,rr in files.items(): v.write_csv(OUT/name,rr)
    v.write_csv(OUT/'original_expired_warning_audit.csv',expired)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('COMBINED',json.dumps(report['combined'],indent=2)); print('Saved:',OUT); print('NO ORDERS OR STRATEGY CHANGES')
if __name__=='__main__': main()
