 #!/usr/bin/env python3
"""Research-only reconstruction of session-local structural warning episodes."""
import argparse, json, hashlib, os, tempfile
from pathlib import Path
from collections import Counter
from datetime import datetime, timedelta

PIN='3fad6dbd2fc5d6d9f7045899035e4909cc511ceeeeaa74906cdc8af444e838ec'
TERMINAL={'LOCAL_RECOVERY','BROADER_ESCALATION'}
def require(ok,msg):
    if not ok: raise ValueError(msg)
def reconstruct(rows):
    episodes=[]
    for symbol in sorted({r['symbol'] for r in rows}):
        seq=sorted((r for r in rows if r['symbol']==symbol),key=lambda r:r['candle_index'])
        for direction in ('long','short'):
            prefix='cl_'+direction+'_warning_'; active=None; prev=None
            def finish(outcome):
                nonlocal active
                active['outcome']=outcome
                active['last_observed_time']=active['observations'][-1]['candle_time']
                episodes.append(active); active=None
            for r in seq:
                t=datetime.fromisoformat(r['candle_time']); state=r[prefix+'state']; age=r[prefix+'age']
                if prev is not None:
                    require(r['candle_index']==prev['candle_index']+1,'Index discontinuity')
                    pt=datetime.fromisoformat(prev['candle_time'])
                    require(t>pt,'Time order')
                    if t.date()!=pt.date():
                        if active: finish('UNRESOLVED_SESSION_END')
                        require(r['cl_session_bar']==0,'Session reset')
                    else:
                        require(t-pt==timedelta(minutes=5) and r['cl_session_bar']==prev['cl_session_bar']+1,'Session discontinuity')
                prev=r
                if state=='INACTIVE':
                    require(active is None and age is None,'Unexpected inactive state'); continue
                require(state in TERMINAL|{'WARNING_STARTED','DETERIORATING'},'Unknown state '+str(state))
                if state=='WARNING_STARTED':
                    require(active is None and age==1,'Invalid start')
                    active=dict(episode_id=f"{symbol}:{direction}:{r['candle_index']}",symbol=symbol,direction=direction.upper(),start_time=r['candle_time'],observations=[])
                require(active is not None and age==len(active['observations'])+1,'Orphan or invalid warning age')
                active['observations'].append(dict(candle_index=r['candle_index'],candle_time=r['candle_time'],state=state,age=age,max_opposing_pct=r[prefix+'max_opposing_pct']))
                if state in TERMINAL: finish(state)
            if active: finish('UNRESOLVED_DATA_END')
    return episodes

def self_test():
    def row(i,state,age,day=4,bar=None):
        return dict(symbol='TEST',candle_index=i,candle_time=f'2026-06-{day:02d}T09:{30+5*(i-1 if bar is None else bar):02d}:00',cl_session_bar=i-1 if bar is None else bar,cl_long_warning_state=state,cl_long_warning_age=age,cl_long_warning_max_opposing_pct=.3 if age else None,cl_short_warning_state='INACTIVE',cl_short_warning_age=None,cl_short_warning_max_opposing_pct=None)
    rows=[row(1,'WARNING_STARTED',1),row(2,'BROADER_ESCALATION',2),row(3,'WARNING_STARTED',1),row(4,'INACTIVE',None,5,0),row(5,'WARNING_STARTED',1,5,1)]
    assert [e['outcome'] for e in reconstruct(rows)]==['BROADER_ESCALATION','UNRESOLVED_SESSION_END','UNRESOLVED_DATA_END']
    try: reconstruct([row(1,'DETERIORATING',2)])
    except ValueError: pass
    else: raise AssertionError('Orphan accepted')
    print('SELF TEST PASS: escalation, session censoring, dataset censoring, orphan rejection')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); p.add_argument('--dataset',type=Path); p.add_argument('--out',type=Path); a=p.parse_args()
    if a.self_test: self_test(); return
    require(a.dataset and a.out and not a.out.exists(),'Specify dataset and new output directory')
    raw=(a.dataset/'features.json').read_bytes(); sha=hashlib.sha256(raw).hexdigest(); require(sha==PIN,'Dataset hash mismatch')
    rows=json.loads(raw); require(len(rows)==9360 and Counter(r['symbol'] for r in rows)=={'NVDA':4680,'AAPL':4680},'Dataset counts')
    episodes=reconstruct(rows); counts=Counter(e['outcome'] for e in episodes); by={}
    for e in episodes:
        key=e['symbol']+'_'+e['direction']; by.setdefault(key,Counter())[e['outcome']]+=1
    require(len(episodes)==368 and counts['LOCAL_RECOVERY']==162 and counts['BROADER_ESCALATION']==193,'Episode totals mismatch')
    require(len({e['episode_id'] for e in episodes})==368,'Duplicate episodes')
    summary=dict(experiment='ACADEMY-006A',research_only=True,input_sha256=sha,observations=len(rows),episodes=len(episodes),outcomes=counts,by_symbol_direction=by,model_trained=False,decision_policy='NO_TRADING_SIGNALS',episode_policy='SESSION_LOCAL; TERMINAL_OUTCOMES_NOT_CAUSAL_INPUTS')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'results'; stage.mkdir()
        for name,obj in [('episodes',episodes),('summary',summary)]: (stage/(name+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        require(not a.out.exists(),'Output appeared'); os.rename(stage,a.out)
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
