#!/usr/bin/env python3
"""EXP40CJ: frozen CG2 plus one fresh transition reentry; research only."""
import csv, datetime as dt, hashlib, json
from pathlib import Path
import aimn_exp40cg_structural_protection_replay as cg
import aimn_exp40cd_protected_transition_replay as cd
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'kiss/results/exp40cj_protected_reentry_replay'
CG=ROOT/'kiss/results/exp40cg_structural_protection_replay'
CD_SHA='cbaca8b38e3fda5bcc0b947d6090604ad94f1c032c0d0613eed47ed825fce739'
CG_SHA='843a90672a0a775c0c7ea2a6ab0cda49e8779d9bf6a1a78dec0f0b4f898f68bf'
require=cd.require
EXPECTED={'2026-06-29':'09:46','2026-08-06':'09:50','2026-08-25':'09:43'}

def signals(m,s):
    # Exact STEP 660 convention: exit candle may be used after completion;
    # its rise versus the preceding candle may count as the first advance.
    return [i for i in range(s+2,29)
            if all(m[j][k]>m[j-1][k] for j in (i-2,i-1) for k in ('high','close'))
            and cd.aligned(m[i-1],m[i],False)]

def main():
    import aimn_exp40am_relative_trajectory_replay as am
    require(not OUT.exists(),'Refusing overwrite '+str(OUT))
    for module,sha in ((cg,CG_SHA),(cd,CD_SHA)):
        require(hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()==sha,'Engine fingerprint mismatch '+module.__name__)
    fee,stop,trail=am.aa.FEE,am.aa.STOP,am.aa.TRAIL
    require((fee,stop,trail)==(.2,.015,.005),'Parameter mismatch')
    loaded=[]
    for name,sha in cd.SOURCES.items():
        raw=(cd.DATA/name).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==sha,'Source mismatch '+name)
        loaded.append(json.loads(raw))
    five,sessions=loaded
    require(len(five)==4680 and len(sessions)==60,'Dataset count mismatch')
    require([b['timestamp'] for b in five]==sorted({b['timestamp'] for b in five}),'5m order mismatch')
    rsi=am.aa.base.rsi_wilder([b['close'] for b in five])
    require(len(rsi)==len(five),'RSI count mismatch')
    rsi_at={(dt.datetime.fromisoformat(b['timestamp'])+dt.timedelta(minutes=5)).isoformat(sep=' '):v for b,v in zip(five,rsi)}
    raw=(CG/'trades.csv').read_bytes()
    refs=[r for r in csv.DictReader(raw.decode().splitlines()) if r['variant']=='CG2']
    require(len(refs)==13 and len({r['date'] for r in refs})==13,'CG2 reference count mismatch')
    expected={r['date']:r for r in refs}
    days={}; previous={}; prev=None
    for b in five: days.setdefault(b['timestamp'][:10],[]).append(b)
    for day in sorted(days): previous[day]=prev; prev=days[day][-1]['close']
    output=[]; audit=[]; found={}; cohort=[]; base=[]; reentries=[]
    require(len({s['date'] for s in sessions})==60 and {s['date'] for s in sessions}==set(days),'Session identity mismatch')
    for session in sorted(sessions,key=lambda s:s['date']):
        day=session['date']; m=session['minutes'][:31]; p=previous[day]
        require(len(m)==31 and [b['timestamp'] for b in m]==[(dt.datetime.fromisoformat(day+' 09:30:00')+dt.timedelta(minutes=j)).isoformat(sep=' ') for j in range(31)],'Minute alignment '+day)
        for j in range(6):
            g=m[5*j:5*j+5]; b=days[day][j]
            agg=dict(open=g[0]['open'],high=max(x['high'] for x in g),low=min(x['low'] for x in g),close=g[-1]['close'],volume=sum(x['volume'] for x in g))
            require(all(abs(v-b[k])<1e-8 for k,v in agg.items()),'OHLCV mismatch '+day)
        if p is None or (m[0]['open']>p and m[4]['close']<m[0]['open']): continue
        if max(range(5),key=lambda j:m[j]['high'])!=4: continue
        cohort.append(day)
        i=next((j for j in range(5,9) if cd.aligned(m[j-1],m[j],False)),None)
        if i is None: continue
        require(day in expected,'Unexpected entry '+day)
        t=cg.simulate(m,i+1,'CG2',rsi_at,fee,stop,trail)
        for k,v in t.items():
            ref=expected[day][k]
            require(abs(float(ref)-v)<1e-8 if isinstance(v,(int,float)) else ref==v,'CG2 parity '+day+' '+k)
        base.append(t)
        output.extend([dict(t,variant=v,trade_role='ORIGINAL') for v in ('CJ0','CJ1')])
        s=next(j for j,b in enumerate(m) if b['timestamp']==t['exit_time'])
        ss=signals(m,s)
        audit.append(dict(date=day,original_exit=t['exit_time'],original_reason=t['exit_reason'],signals=';'.join(m[j]['timestamp'] for j in ss),reentry_time=m[ss[0]+1]['timestamp'] if ss else ''))
        if ss:
            j=ss[0]; found[day]=m[j]['timestamp'][11:16]
            u=cg.simulate(m,j+1,'CG2',rsi_at,fee,stop,trail)
            require(u['entry_time']>t['exit_time'],'Overlapping position '+day)
            reentries.append(u); output.append(dict(u,variant='CJ1',trade_role='REENTRY'))
    require(len(cohort)==15 and len(base)==13 and {t['date'] for t in base}==set(expected),'Cohort parity mismatch')
    require(found==EXPECTED,'STEP 660 signal parity mismatch '+str(found))
    require(len(output)==29 and len(reentries)==3,'Trade count mismatch')
    results={v:cd.metrics([t for t in output if t['variant']==v]) for v in ('CJ0','CJ1')}
    require(results['CJ0']['net_sum_pct']==-1.808282,'CG2 aggregate mismatch')
    report=dict(experiment='EXP40CJ',source_hashes=cd.SOURCES,cg_engine_sha256=CG_SHA,cd_engine_sha256=CD_SHA,cg_trades_sha256=hashlib.sha256(raw).hexdigest(),cg2_exact_parity=True,step660_signal_parity=True,parameters=dict(fee_pct=fee,stop=stop,rsi_rescue_above=80),results=results,reentries=cd.metrics(reentries),notes=['Historical selected discovery cohort only. No fitting or independent validation.','One fresh reentry per session, first eligible DDD after two consecutive rising high/close steps; exact STEP 660 scan including completed exit candle and its preceding reference.','Original CG2 replay unchanged. New position uses its own preceding-candle high, fixed stop, RSI rescue and profit-aware UUU.','Next-minute open execution; 10:00 open fallback. No slippage beyond CG2 stop gap model. No orders or production edits.'])
    OUT.mkdir(parents=True,exist_ok=False)
    for name,rows in [('trades.csv',output),('recognition.csv',audit)]:
        with (OUT/name).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('EXACT CG2 AND STEP 660 PARITY PASSED.'); print(json.dumps(report,indent=2)); print('Saved:',OUT)

if __name__=='__main__': main()

