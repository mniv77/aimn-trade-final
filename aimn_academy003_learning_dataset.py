#!/usr/bin/env python3
"""Research-only dataset builder. No orders, fitting or production writes."""
import argparse, hashlib, json, math, tempfile, os
from pathlib import Path
from datetime import datetime, timedelta

WINDOWS = (1, 3, 6, 12)
STEP = timedelta(minutes=5)
FLAGS = {'label-1795326760125-ae95pa4p92r':'DIRECTION_NOTE_CONFLICT', 'label-1794967995480-o2h29cko258':'DIRECTION_NOTE_CONFLICT', 'label-1795332794236-liu3lhwwyak':'ADMINISTRATIVE_EXIT'}

def require(ok, message):
    if not ok: raise ValueError(message)

def load(path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()

def validate(rows):
    require(isinstance(rows,list) and len(rows)>0,'Empty candles')
    stamps=[]
    for r in rows:
        t=datetime.fromisoformat(r['timestamp'])
        require(t.tzinfo is None,'Expected naive source coordinates')
        if stamps:
            require(t>stamps[-1],'Timestamp order')
            if t.date()==stamps[-1].date(): require(t-stamps[-1]==STEP,'Intraday gap')
        stamps.append(t)
        o,h,l,c,v=(r[k] for k in ('open','high','low','close','volume'))
        require(all(type(x) in (int,float) and math.isfinite(x) for x in (o,h,l,c,v)),'Invalid OHLCV')
        require(min(o,h,l,c)>0 and v>=0 and h>=max(o,c) and l<=min(o,c),'Invalid geometry')
    return stamps

def features(rows, stamps, i, symbol):
    r=rows[i]; c=r['close']; t=stamps[i]
    f=dict(symbol=symbol,candle_index=i+1,candle_time=t.isoformat(),available_time_provisional=(t+STEP).isoformat(),body_pct=100*(c/r['open']-1),range_pct=100*(r['high']-r['low'])/c)
    same=i>0 and stamps[i-1].date()==t.date()
    f['hlc']=''.join('U' if r[k]>rows[i-1][k] else 'D' if r[k]<rows[i-1][k] else 'F' for k in ('high','low','close')) if same else None
    f['opening_gap_pct']=100*(r['open']/rows[i-1]['close']-1) if i and not same else None
    for k in WINDOWS:
        prefix=f'w{k*5}_'; values=dict(return_pct=None,velocity_pct_per_min=None,velocity_change=None,efficiency=None,drawdown_pct=None,recovery_pct=None)
        if i>=k and stamps[i-k].date()==t.date():
            w=rows[i-k:i+1]; start=w[0]['close']; ret=100*(c/start-1); path=sum(abs(b['close']-a['close']) for a,b in zip(w,w[1:]))
            values.update(return_pct=ret,velocity_pct_per_min=ret/(5*k),efficiency=(c-start)/path if path else None,drawdown_pct=100*(1-c/max(a['high'] for a in w)),recovery_pct=100*(c/min(a['low'] for a in w)-1))
            if k>1: values['velocity_change']=100*(c/w[-2]['close']-1)/5-100*(w[-2]['close']/start-1)/(5*(k-1))
        f.update({prefix+a:b for a,b in values.items()})
    return f

def build(lessons, datasets):
    require(lessons['schema']=='aimn_ai_teaching_v1','Unknown schema')
    fs=[]; targets=[]; outcomes=[]; seen=set(); points=set()
    for sym,rows in datasets.items():
        stamps=validate(rows); index={t:i for i,t in enumerate(stamps)}
        for i in range(len(rows)): fs.append(features(rows,stamps,i,sym))
        for label in lessons['lessons']:
            if label['symbol']!=sym: continue
            lid=label['id']; require(lid not in seen,'Duplicate label'); seen.add(lid)
            require(label['direction']=='SHORT' and label['timeframe']=='5m' and label['source']=='HUMAN_HINDSIGHT','Unsupported lesson')
            require(label['kind'] in ('ENTER_SHORT','EXIT_SHORT'),'Unsupported action')
            i=index[datetime.fromisoformat(label['market_timestamp'])]; require(rows[i]['close']==label['close'],'Close mismatch')
            require((sym,i) not in points,'Duplicate teaching coordinate'); points.add((sym,i))
            flag=FLAGS.get(lid)
            targets.append(dict(symbol=sym,candle_index=i+1,label=label,review_flag=flag,eligible_for_future_review=flag is None))
            o=dict(symbol=sym,candle_index=i+1,label_id=lid)
            for k in WINDOWS:
                o[f'forward_{k*5}m_price_pct']=100*(rows[i+k]['close']/rows[i]['close']-1) if i+k<len(rows) and stamps[i+k].date()==stamps[i].date() else None
            outcomes.append(o)
    require(len(seen)==len(lessons['lessons']),'Unmatched lessons')
    return fs,targets,outcomes

def self_test():
    rows=[dict(timestamp=(datetime(2026,6,4,9,30)+i*STEP).isoformat(),open=100+i,high=101+i,low=99+i,close=100+i,volume=10) for i in range(20)]
    stamps=validate(rows)
    for i in range(len(rows)):
        assert features(rows,stamps,i,'TEST')==features(rows[:i+1],stamps[:i+1],i,'TEST')
    assert features(rows,stamps,0,'TEST')['w5_return_pct'] is None
    assert abs(features(rows,stamps,3,'TEST')['w15_return_pct']-3)<1e-9
    label=dict(id='test',symbol='TEST',direction='SHORT',timeframe='5m',source='HUMAN_HINDSIGHT',kind='ENTER_SHORT',market_timestamp=rows[3]['timestamp'],close=103)
    lessons=dict(schema='aimn_ai_teaching_v1',lessons=[label]); f,t,o=build(lessons,{'TEST':rows})
    assert len(f)==20 and len(t)==len(o)==1 and 'label' not in f[3]
    assert o[0]['forward_5m_price_pct']>0
    label['close']=999
    try: build(lessons,{'TEST':rows})
    except ValueError: pass
    else: raise AssertionError('Bad close accepted')
    print('SELF TEST PASS: 20 prefix checks, window, alignment, separation and mismatch rejection')

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--self-test',action='store_true'); p.add_argument('--lessons',type=Path); p.add_argument('--root',type=Path,default=Path(__file__).resolve().parent); p.add_argument('--out',type=Path); a=p.parse_args()
    if a.self_test: self_test(); return
    require(a.lessons is not None and a.out is not None,'Specify --lessons and --out')
    require(not a.out.exists(),'Output already exists')
    lessons,lh=load(a.lessons); datasets={}; hashes={}
    for sym in ('NVDA','AAPL'):
        datasets[sym],hashes[sym]=load(a.root/'kiss'/'visual_research'/f'aimn_{sym.lower()}_candles.json')
    f,t,o=build(lessons,datasets)
    summary=dict(experiment='ACADEMY-003',research_only=True,features=len(f),targets=len(t),outcomes=len(o),review_flags=sum(x['review_flag'] is not None for x in t),unlabeled=len(f)-len(t),unlabeled_policy='UNKNOWN_NOT_NEGATIVE',timestamp_policy='Naive source coordinates; availability plus five minutes provisional',source_sha256=hashes,lessons_sha256=lh,model_trained=False)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        stage=Path(tmp)/'dataset'; stage.mkdir()
        for name,obj in [('features',f),('targets',t),('outcomes',o),('summary',summary)]: (stage/f'{name}.json').write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
        require(not a.out.exists(),'Output appeared during build'); os.rename(stage,a.out)
    print(json.dumps(summary,indent=2))

if __name__=='__main__': main()
