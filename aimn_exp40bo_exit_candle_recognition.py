#!/usr/bin/env python3
"""EXP40BO: completed exit candle recognition comparison; no orders or production edits."""
import csv, json, hashlib, datetime as dt
from pathlib import Path
import aimn_exp40am_relative_trajectory_replay as am
import aimn_exp40bk_full_session_downloader as data_tools
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'kiss/results/exp40bo_exit_candle_recognition'
BN=ROOT/'kiss/results/exp40bn_fresh_transition_replay'
BK=ROOT/'kiss/results/exp40bk_protected_replay/trades.csv'
import aimn_exp40bk_protected_replay as bk
DATA=ROOT/'instance/exp40bk_full_session_data/full_session_minutes.json'
SHA='017c56d84b0901afec0705e4939f59f338dcd09c65630f61e76d293ce27d5666'
AW=ROOT/'kiss/results/exp40aw_protected_opening_replay/all_trade_comparison.csv'

require=bk.require
minute_stop=bk.minute_stop
metrics=bk.metrics

def recognize(minute, exit_time, confirmations, include_exit=False):
    """Completed candles only; optionally seed with completed exit candle."""
    day=exit_time[:10]; t=dt.datetime.fromisoformat(exit_time)+dt.timedelta(minutes=0 if include_exit else 1)
    end=dt.datetime.fromisoformat(day+' 10:30:00')
    prev=None; rises=0; armed=False; falls=0; peak=None
    while t+dt.timedelta(minutes=1)<end:
        stamp=t.isoformat(sep=' ')
        require(stamp in minute,'Missing minute during recognition '+stamp)
        m=minute[stamp]
        if prev is not None:
            up=m['high']>prev['high'] and m['close']>prev['close']
            down=all(m[k]<prev[k] for k in ('high','low','close'))
            if up:
                rises+=1; falls=0
                if rises>=2: armed=True; peak=stamp
                elif armed: peak=stamp
            elif armed and down:
                rises=0; falls+=1
                if falls==confirmations:
                    return dict(signal_time=stamp,entry_time=(t+dt.timedelta(minutes=1)).isoformat(sep=' '),peak_time=peak)
            else:
                rises=falls=0; armed=False; peak=None
        prev=m; t+=dt.timedelta(minutes=1)
    return None

def simulate_reentry(rows,i,minute,states,rsi,fee,stop,trail,base,signal):
    entry_stamp=signal['entry_time']; require(entry_stamp in minute,'Missing re-entry open'); entry=minute[entry_stamp]['open']; day=entry_stamp[:10]; trough=best=entry
    offset=dt.datetime.fromisoformat(entry_stamp).minute%5
    pending=None; flat=False; armed=False; fav=adv=0.; best_minute=entry
    def observe(price):
        nonlocal fav,adv
        value=100*(entry/price-1); fav=max(fav,value); adv=min(adv,value)
    def finish(stamp,price,reason,phase):
        observe(price); gross=round(100*(entry/price-1),6)
        return dict(signal_time=signal['signal_time'],entry_time=entry_stamp,exit_time=stamp,entry_price=entry,exit_price=round(price,8),exit_reason=reason,exit_phase=phase,net_pnl_pct=round(gross-fee,6),max_favorable_pct=round(fav,6),max_adverse_pct=round(adv,6),best_close_pct=round(100*(entry/best-1),6),best_minute_close_pct=round(100*(entry/best_minute-1),6))
    closes=[r['close'] for r in rows]
    for j in range(i,len(rows)):
        r=rows[j]; stamp=r['timestamp']; require(stamp[:10]==day,'Unexpected overnight position '+day)
        if pending or stamp[11:16]=='15:55':
            # Require observed minute open for a scheduled market exit.
            require(stamp in minute,'Missing minute at scheduled exit '+stamp)
            return finish(stamp,minute[stamp]['open'],pending or 'SESSION_FLATTEN','OPEN')
        start=dt.datetime.fromisoformat(stamp)
        for k in range(offset if j==i else 0,5):
            s=(start+dt.timedelta(minutes=k)).isoformat(sep=' ')
            require(s in minute,'INCOMPLETE: missing minute while held '+s)
            m=minute[s]; level,reason=minute_stop(entry,trough,armed,fee,stop,trail)
            observe(m['open'])
            if m['high']>=level:
                return finish(s,max(m['open'],level),reason,'OPEN_GAP' if m['open']>=level else 'INTRABAR')
            observe(m['low']); observe(m['high']); trough=min(trough,m['low'])
            best_minute=min(best_minute,m['close'])
            if 100*(entry/m['close']-1)>fee: armed=True
        fully_held=(j!=i or offset==0)
        if fully_held: best=min(best,r['close'])
        if states[j-1]=='SHORT' and states[j]=='FLAT': flat=True
        turn=(states[j-1]=='SHORT' and states[j]=='LONG') or (flat and states[j-1]=='FLAT' and states[j]=='LONG')
        pending=('V_PROFIT' if base.is_v_long(closes,j) and 100*(entry/r['close']-1)>fee else 'TREND_CHANGE' if turn else 'RSI_EMERGENCY' if rsi[j] is not None and rsi[j]>80 else None)
        if fully_held and 100*(entry/best-1)>fee:
            span=r['high']-r['low']; loc=(r['close']-r['low'])/span if span else .5; body=(r['close']-r['open'])/span if span else 0
            if pending is None and r['close']>rows[j-1]['close'] and body>=.5 and loc>=.75: pending='STRUCTURAL_BULLISH_UPPER_CLOSE'
            if pending is None and r['high']>rows[j-1]['high']: pending='SUPPLEMENTAL_HIGHER_HIGH'
    raise ValueError('INCOMPLETE: end of data while held '+day)

def main():
    require(not OUT.exists(),'Refusing overwrite '+str(OUT))
    require(hashlib.sha256((ROOT/'aimn_exp40am_relative_trajectory_replay.py').read_bytes()).hexdigest()=='f19067752e1a917da0a277a9bf4e363e57632b9fced7eac8ce4f28a0c382b79f','AM source changed')
    am.ab.check_sources()
    fee,stop,trail=am.aa.FEE,am.aa.STOP,am.aa.TRAIL
    require((fee,stop,trail)==(.2,.015,.005),'Unexpected protective constants')
    raw=DATA.read_bytes(); require(hashlib.sha256(raw).hexdigest()==SHA,'Minute source changed')
    sessions=json.loads(raw); byday={(s['period'],s['date']):s for s in sessions}
    require(len(sessions)==len(byday)==11,'Unexpected minute cohort')
    refs=list(csv.DictReader(AW.open())); prior=[]; output=[]; missing=[]; decisions=[]; original=[]
    frozen={(r['period'],r['signal_time']):r for r in csv.DictReader(BK.open()) if r['variant']=='BK2'}
    require(len(frozen)==11,'Unexpected frozen BK2 cohort')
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
            result=bk.simulate(rows,j+1,minute,'BK2',states,rsi,fee,stop,trail,base)
            ref=frozen[(period,stamp)]
            for k,val in result.items():
                require(abs(float(ref[k])-val)<1e-8 if isinstance(val,(int,float)) else ref[k]==val,'BK2 parity mismatch '+stamp+' '+k)
            original.append(result)
            for variant in ('BN0','BN1','BN2','BO1','BO2'):
                output.append(dict(period=period,variant=variant,leg='ORIGINAL',**result))
                if variant=='BN0' or result['exit_reason']!='FEE_RECOVERY_STOP': continue
                signal=recognize(minute,result['exit_time'],int(variant[-1]),variant.startswith('BO'))
                decisions.append(dict(period=period,date=day,variant=variant,original_exit=result['exit_time'],status='SIGNAL' if signal else 'NO_SIGNAL',signal_time=signal['signal_time'] if signal else '',entry_time=signal['entry_time'] if signal else '',peak_time=signal['peak_time'] if signal else ''))
                if signal:
                    entry_dt=dt.datetime.fromisoformat(signal['entry_time']); group=entry_dt.replace(minute=entry_dt.minute//5*5).isoformat(sep=' ')
                    index=next(k for k in range(j+1,len(rows)) if rows[k]['timestamp']==group)
                    trade=simulate_reentry(rows,index,minute,states,rsi,fee,stop,trail,base,signal)
                    output.append(dict(period=period,variant=variant,leg='REENTRY',**trade))
    require(sorted(missing)==['2026-09-11 12:57:00','2026-10-09 13:10:00'],'Unexpected missing timestamps')
    require(len(original)==11 and sum(t['exit_reason']=='FEE_RECOVERY_STOP' for t in original)==5,'BK2 cohort mismatch')
    require(len(decisions)==20,'Incomplete recognition audit')
    require(metrics(original)['net_sum_pct']==-.581502,'BK2 total mismatch')
    print('EXACT BK2 PARITY PASSED',len(original))
    # Require exact reproduction of all prior BN trade and recognition rows.
    for name,records in [('trades.csv',output),('recognition.csv',decisions)]:
        old=list(csv.DictReader((BN/name).open()))
        current=[{k:str(v) if v is not None else '' for k,v in r.items()} for r in records if r['variant'].startswith('BN')]
        require(old==current,'Exact BN parity failed: '+name)
    print('EXACT BN TRADE AND RECOGNITION PARITY PASSED',flush=True)
    report=dict(experiment='EXP40BO',source_sha256=SHA,missing_minutes=missing,all_positions_complete=True,results={p:{v:metrics([r for r in output if r['variant']==v and (p=='ALL' or r['period']==p)]) for v in ('BN0','BN1','BN2','BO1','BO2')} for p in ('ALL','SEP_OCT','NOV')},reentry_only={v:metrics([r for r in output if r['variant']==v and r['leg']=='REENTRY']) for v in ('BN1','BN2','BO1','BO2')},notes=['Historical discovery only. BO includes completed exit candle as initial reference; BN excludes it. Two consecutive rising highs and closes; first or second consecutive lower high, low and close; failed sequence resets unless rising structure continues. Only first signal before 10:30 NY; one reentry maximum.','Next-minute open, full BK2 stop logic, inverse return and independent fee. Partial first 5m bar excluded from best-close and structural warnings; completed market-state, V and RSI exits still evaluated.','No fabricated minutes; missing data during recognition or while held aborts. No production changes or orders.'])
    OUT.mkdir(parents=True,exist_ok=False)
    for name,records in [('trades.csv',output),('recognition.csv',decisions)]:
        with (OUT/name).open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(records[0])); w.writeheader(); w.writerows(records)
    (OUT/'summary.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report,indent=2)); print('Saved:',OUT)

if __name__=='__main__': main()
