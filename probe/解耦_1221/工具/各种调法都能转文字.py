# 出包前必跑：python3 -I 本脚本 probe/解耦_1221/skills ；每种调法的结果都要能转成文字（《1591》新测试-1 写的自测，改成有错就退出 1）
import sys,json,random,datetime as d,glob,os
root=sys.argv[1]
bad=0
f=[p for p in glob.glob(root+'/**/key_levels.py',recursive=True) if 'technical' in p][0]
sys.path.insert(0,os.path.dirname(f)); import key_levels as k
def mk(seed,last):
    random.seed(seed);b=[];p=100;day=d.date(2025,12,24)
    while day<=d.date(2026,12,24):
        if day.weekday()<5:
            o=p;p*=1+random.gauss(0.001,.025);b.append(dict(date=str(day),open=o,high=max(o,p)*1.01,low=min(o,p)*.99,close=p,volume=2e8))
        day+=d.timedelta(1)
    s=last/p
    for x in b:
        for q in('open','high','low','close'):x[q]*=s
    return b
m=mk(1,140)
fv=[]
for x in m[-60:]:
    for i in range(78):
        h=9*60+30+5*i;fv.append(dict(time=f"{x['date']}T{h//60:02d}:{h%60:02d}:00-05:00",open=x['open'],high=x['high'],low=x['low'],close=x['close'],volume=1e6))
def find(o,p=''):
    if callable(o): return [p]
    if isinstance(o,dict): return [z for a,v in o.items() for z in find(v,p+'/'+str(a)[:40])]
    if isinstance(o,(list,tuple)): return [z for i,v in enumerate(o) for z in find(v,p+f'[{i}]')]
    return []
for prm in [dict(shares=100,cost=120),dict(cost=120),dict(cost=120,shares=100,need='stop'),dict(cost=600,shares=100),dict(cost=120,shares=100,need='buy'),dict(cost=120,shares=100,need='add'),dict(need='buy')]:
    data=dict(market=dict(bars=[dict(x) for x in m],actions=[],symbol='NVDA',latest_price=140.86,latest_at='2026-12-24T21:59:59+00:00',price_phase='post'),intraday=dict(bars=[dict(x) for x in fv],interval='5min'),bench=dict(bars=mk(2,740)))
    try:
        r=k.main(data,dict(prm,symbol='NVDA',lang='zh',checked=True))
        try: json.dumps(r); e='ok'
        except Exception as x: e=str(x)+' '+str(find(r)[:4]); bad=1
        if isinstance(r,dict) and r.get('error'): e='ERR '+str(r)[:160]; bad=1
    except Exception as x: e='CRASH '+repr(x); bad=1
    print(prm,'->',e)

sys.exit(bad)
