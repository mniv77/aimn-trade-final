#!/usr/bin/env python3
"""EXP40BI: bounded five-minute diagnostic, not full AW replay. No orders."""
import csv,json,hashlib
from pathlib import Path
import aimn_exp40be_opening_trajectory_audit as be
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'kiss/results/exp40bi_minute_profit_protection'
FEE=.2; STOP=.015; TRAIL=.005

def replay(b,mode):
    entry=b[0]['open']; trough=entry; covered=False; pending=False; prev=None
    def finish(i,price,reason,phase):
        return dict(entry=entry,exit=price,exit_bar=b[i]['timestamp'],phase=phase,reason=reason,net_pct=100*(1-price/entry)-FEE)
    for i,m in enumerate(b):
        level,reason=min((entry*(1+STOP),'FIXED_STOP'),(trough*(1+TRAIL),'TRAILING_STOP'))
        if mode=='BI2' and covered:
            level,reason=min((level,reason),(entry*(1-FEE/100),'FEE_RECOVERY_STOP'))
        # An opening gap can breach a resting stop. Do not ratchet from the current low.
        if m['open']>=level: return finish(i,m['open'],reason,'OPEN_GAP')
        if pending: return finish(i,m['open'],'HIGHER_CLOSE','NEXT_OPEN')
        if m['high']>=level: return finish(i,level,reason,'INTRABAR')
        if i==len(b)-1: return finish(i,m['close'],'WINDOW_MARK','CLOSE_MARK')
        if mode=='BI1' and covered and prev is not None and m['close']>prev: pending=True
        covered=covered or 100*(1-m['close']/entry)>FEE
        trough=min(trough,m['low']); prev=m['close']
    raise RuntimeError('empty window')

def main():
    raw=be.SRC.read_bytes(); assert hashlib.sha256(raw).hexdigest()==be.SHA
    data=json.loads(raw); assert len(data)==51
    selected=[r for r in data if be.audit(r)['original_candidate'] is True]
    assert len(selected)==11
    rows=[]
    for r in selected:
        for mode in ('BI0','BI1','BI2'):
            rows.append(dict(period=r['period'],date=r['date'],variant=mode,**replay(r['minutes'][5:],mode)))
    summary={}
    for p in ('ALL','SEP_OCT','NOV'):
        summary[p]={}
        for mode in ('BI0','BI1','BI2'):
            rr=[r for r in rows if r['variant']==mode and (p=='ALL' or p==r['period'])]; vals=[r['net_pct'] for r in rr]
            summary[p][mode]=dict(cases=len(rr),positive=sum(v>1e-9 for v in vals),negative=sum(v< -1e-9 for v in vals),flat=sum(abs(v)<=1e-9 for v in vals),net_sum_pct=round(sum(vals),6),window_marks=sum(r['reason']=='WINDOW_MARK' for r in rr))
    OUT.mkdir(parents=True,exist_ok=False)
    with (OUT/'trades.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    report=dict(experiment='EXP40BI',source_sha256=be.SHA,results=summary,notes=['Five-minute diagnostic only; not AW parity. Trail updated on completed 1m bars in all variants. No RSI/ST or later exits simulated.','Window close is a mark, not guaranteed execution. Fee recovery stop targets zero net before slippage, gaps may cause losses. No intrabar ratchet.','Historical discovery only; no orders or production changes.'])
    (OUT/'summary.json').write_text(json.dumps(report,indent=2)+'\n'); print(json.dumps(report,indent=2)); print('Saved:',OUT)
if __name__=='__main__': main()
