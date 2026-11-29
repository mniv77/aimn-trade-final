#!/usr/bin/env python3
"""EXP40BK: independent historical replay; no orders or production edits."""
import csv, json, hashlib, datetime as dt
from pathlib import Path
import aimn_exp40am_relative_trajectory_replay as am
import aimn_exp40bk_full_session_downloader as data_tools
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'kiss/results/exp40bk_protected_replay'
DATA=ROOT/'instance/exp40bk_full_session_data/full_session_minutes.json'
SHA='017c56d84b0901afec0705e4939f59f338dcd09c65630f61e76d293ce27d5666'
AW=ROOT/'kiss/results/exp40aw_protected_opening_replay/all_trade_comparison.csv'

def require(ok,msg):
    if not ok: raise ValueError(msg)

def minute_stop(entry,trough,armed,fee,stop,trail):
    levels=[(entry*(1+stop),'STOP_LOSS'),(trough*(1+trail),'TRAILING_REVERSE')]
    if armed: levels.append((entry/(1+fee/100),'FEE_RECOVERY_STOP'))
    return min(levels,key=lambda x:x[0])

def simulate(rows,i,minute,variant,states,rsi,fee,stop,trail,base):
    entry=rows[i]['open']; day=rows[i]['timestamp'][:10]; trough=best=entry
    pending=None; flat=False; armed=False; fav=adv=0.; best_minute=entry
    def observe(price):
        nonlocal fav,adv
        value=100*(entry/price-1); fav=max(fav,value); adv=min(adv,value)
    def finish(stamp,price,reason,phase):
        observe(price); gross=round(100*(entry/price-1),6)
        return dict(signal_time=rows[i-1]['timestamp'],entry_time=rows[i]['timestamp'],exit_time=stamp,entry_price=entry,exit_price=round(price,8),exit_reason=reason,exit_phase=phase,net_pnl_pct=round(gross-fee,6),max_favorable_pct=round(fav,6),max_adverse_pct=round(adv,6),best_close_pct=round(100*(entry/best-1),6),best_minute_close_pct=round(100*(entry/best_minute-1),6))
    closes=[r['close'] for r in rows]
    for j in range(i,len(rows)):
        r=rows[j]; stamp=r['timestamp']; require(stamp[:10]==day,'Unexpected overnight position '+day)
        if pending or stamp[11:16]=='15:55':
            # Require observed minute open for a scheduled market exit.
            require(stamp in minute,'Missing minute at scheduled exit '+stamp)
            return finish(stamp,minute[stamp]['open'],pending or 'SESSION_FLATTEN','OPEN')
        start=dt.datetime.fromisoformat(stamp)
        for k in range(5):
            s=(start+dt.timedelta(minutes=k)).isoformat(sep=' ')
            require(s in minute,'INCOMPLETE: missing minute while held '+s)
            m=minute[s]; level,reason=minute_stop(entry,trough,armed,fee,stop,trail)
            observe(m['open'])
            if m['high']>=level:
                return finish(s,max(m['open'],level),reason,'OPEN_GAP' if m['open']>=level else 'INTRABAR')
            observe(m['low']); observe(m['high']); trough=min(trough,m['low'])
            best_minute=min(best_minute,m['close'])
            if variant=='BK2' and 100*(entry/m['close']-1)>fee: armed=True
        best=min(best,r['close'])
        if states[j-1]=='SHORT' and states[j]=='FLAT': flat=True
        turn=(states[j-1]=='SHORT' and states[j]=='LONG') or (flat and states[j-1]=='FLAT' and states[j]=='LONG')
        pending=('V_PROFIT' if base.is_v_long(closes,j) and 100*(entry/r['close']-1)>fee else 'TREND_CHANGE' if turn else 'RSI_EMERGENCY' if rsi[j] is not None and rsi[j]>80 else None)
        if 100*(entry/best-1)>fee:
            span=r['high']-r['low']; loc=(r['close']-r['low'])/span if span else .5; body=(r['close']-r['open'])/span if span else 0
            if pending is None and r['close']>rows[j-1]['close'] and body>=.5 and loc>=.75: pending='STRUCTURAL_BULLISH_UPPER_CLOSE'
            if pending is None and r['high']>rows[j-1]['high']: pending='SUPPLEMENTAL_HIGHER_HIGH'
    raise ValueError('INCOMPLETE: end of data while held '+day)

def metrics(rows):
    v=[r['net_pnl_pct'] for r in rows]; return dict(trades=len(v),winners=sum(x>0 for x in v),losers=sum(x<0 for x in v),flat=sum(x==0 for x in v),net_sum_pct=round(sum(v),6))

def main():
    require(not OUT.exists(),'Refusing overwrite '+str(OUT))
    require(hashlib.sha256((ROOT/'aimn_exp40am_relative_trajectory_replay.py').read_bytes()).hexdigest()=='f19067752e1a917da0a277a9bf4e363e57632b9fced7eac8ce4f28a0c382b79f','AM source changed')
    am.ab.check_sources()
    fee,stop,trail=am.aa.FEE,am.aa.STOP,am.aa.TRAIL
    require((fee,stop,trail)==(.2,.015,.005),'Unexpected protective constants')
    raw=DATA.read_bytes(); require(hashlib.sha256(raw).hexdigest()==SHA,'Minute source changed')
    sessions=json.loads(raw); byday={(s['period'],s['date']):s for s in sessions}
    require(len(sessions)==len(byday)==11,'Unexpected minute cohort')
    refs=list(csv.DictReader(AW.open())); prior=[]; output=[]; missing=[]
    for period,src,sha,n,*rest in am.ae.ad.SETS:
        data=am.m.load(src,sha); am.v.validate_rows(data,n,data[0]['timestamp'],data[-1]['timestamp'])
        warm=am.m.load(am.m.WARM,'d038f8c34226810c0ef397fee3a393c2757535f12e5243da7f35674ac548d3ec') if period=='NOV' else prior
        rows=warm+data; prior=rows; offset=len(warm)
        if period=='JUN_AUG': continue
        signals={offset+j:dict(detector='AW_OPEN_GAP_UP_BEARISH',gap_pct=100*(r['open']/data[j-1]['close']-1),first_body_pct=100*(r['close']/r['open']-1)) for j,r in enumerate(data) if j and r['timestamp'][11:16]=='09:30' and r['open']>data[j-1]['close'] and r['close']<r['open']}
        trades,ev,op,audit=am.aa.replay(rows,True,lambda j:(True,dict(signals[j])),True,True,True,warning='bullish_upper_close',entry_detector=lambda j:j in signals,supplemental='higher_high')
        expected={r['signal_time']:r for r in refs if r['period']==period}
        require(op is None and len(trades)==len(signals)==len(expected),'BK0 count mismatch')
        require(set(expected)=={t['signal_time'] for t in trades},'BK0 signal mismatch')
        for t in trades:
            ref=expected[t['signal_time']]
            for k in t:
                if isinstance(t[k],bool): equal=str(t[k])==ref[k]
                elif isinstance(t[k],(float,int)): equal=abs(float(ref[k])-t[k])<1e-8
                else: equal=t[k]==ref[k]
                require(equal,'BK0 parity mismatch '+t['signal_time']+' '+k)
        print(period,'BK0 EXACT AW PARITY PASSED',len(trades),flush=True)
        base=am.aa.base; closes=[r['close'] for r in rows]; states=[base.get_market_state(closes,j) for j in range(len(rows))]; rsi=base.rsi_wilder(closes)
        baseline={t['signal_time']:t for t in trades}
        for j in signals:
            stamp=rows[j]['timestamp']; day=stamp[:10]; s=byday[(period,day)]; minutes=s['minutes']; minute={m['timestamp']:m for m in minutes}
            require(len(minute)==len(minutes) and s['bd_opening_match'],'Invalid minute session '+day)
            ref={r['timestamp']:r for r in data if r['timestamp'][:10]==day}
            checks,_=data_tools.compare(day,minutes,ref,minutes[:10])
            for check in checks:
                if check['missing']:
                    missing.extend(check['missing'])
                else: require(check['ohlc_match'] and check['volume_match'],'Complete group mismatch '+check['start'])
            t=baseline[stamp]; record={k:t[k] for k in ('signal_time','entry_time','exit_time','entry_price','exit_price','exit_reason','exit_phase','net_pnl_pct','max_favorable_pct','max_adverse_pct','best_close_pct')}; record['best_minute_close_pct']=None
            output.append(dict(period=period,variant='BK0',**record))
            for variant in ('BK1','BK2'):
                result=simulate(rows,j+1,minute,variant,states,rsi,fee,stop,trail,base)
                output.append(dict(period=period,variant=variant,**result))
    require(sorted(missing)==['2026-09-11 12:57:00','2026-10-09 13:10:00'],'Unexpected missing timestamps')
    require(len(output)==33,'Incomplete cohort')
    report=dict(experiment='EXP40BK',source_sha256=SHA,missing_minutes=missing,full_session_parity=False,all_positions_complete=True,results={p:{v:metrics([r for r in output if r['variant']==v and (p=='ALL' or r['period']==p)]) for v in ('BK0','BK1','BK2')} for p in ('ALL','SEP_OCT','NOV')},notes=['BK0 exact AW parity on matched cohort. BK1 and BK2 use completed one-minute trailing updates; 5m trend exits unchanged.','No current-minute low ratchet. Fee recovery uses inverse-price denominator and activates only after a completed profitable minute. Gap fills may lose money.','Missing data while held aborts the replay. Historical discovery only; no orders or production changes.'])
    OUT.mkdir(parents=True,exist_ok=False)
    with (OUT/'trades.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(output[0])); w.writeheader(); w.writerows(output)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report,indent=2)); print('Saved:',OUT)

if __name__=='__main__': main()
