# 297：Lin 12-12 补充「急拉要和量一起看：底下放量是真的，没放量是假的」，并让先问 Gemini 再测。
# 照 Gemini 给的定义（原话要点在《297》第一节）测：急跌后第一次反弹，直线急拉 / 慢慢盘涨 × 放量 / 缩量 → 之后再收破急跌最低点的比例。
# 单进程，只用 pandas / numpy。数据同《290》《292》《296》：1 小时线 ETF（QQQ SPY DIA IWM SMH）2015–2021 常规时段，币（BTC ETH）2017–2026。
import numpy as np, pandas as pd
E='/home/claude/stock_data/market_ext_1105/ETF和币_1120/'
ETF=('QQQ','SPY','DIA','IWM','SMH')

def etf_hour_all():
    x=pd.concat([pd.read_parquet(E+f'小时线_2015起/{y}.parquet',columns=['symbol','time_utc','session','open_adj','high_adj','low_adj','close_adj','volume']) for y in range(2015,2022)])
    x=x[x.session=='regular']
    return x.rename(columns={'time_utc':'d','open_adj':'o','high_adj':'h','low_adj':'l','close_adj':'c','volume':'v'})
def coin_hour_all():
    x=pd.concat([pd.read_parquet(E+f'币_小时线_Coinbase/{y}.parquet',columns=['symbol','time_utc','open','high','low','close','volume']) for y in range(2017,2027)])
    return x.rename(columns={'time_utc':'d','open':'o','high':'h','low':'l','close':'c','volume':'v'})

def prep(x,etf):
    x=x.sort_values('d').reset_index(drop=True)
    d=pd.to_datetime(x.d)
    h=x.h.values; l=x.l.values; c=x.c.values
    pc=np.r_[c[0],c[:-1]]
    x['atr']=pd.Series(np.maximum(h-l,np.maximum(abs(h-pc),abs(l-pc)))).rolling(14).mean().values
    if etf:
        # 同一时段相对量：除以过去 20 个交易日同一小时的平均量（Gemini 提的修正）
        hr=d.dt.hour; x['hr']=hr
        x['base']=x.groupby('hr')['v'].transform(lambda s:s.shift(1).rolling(20).mean())
        day=d.dt.date; x['first']=(day!=day.shift(1)).values
    else:
        x['base']=x.v.shift(1).rolling(20).mean()
        x['first']=False
    m=x.c.rolling(200).mean(); x['up']=(x.c>m)&(m>m.shift(50))
    return x

def events(x,etf):
    o=x.o.values;h=x.h.values;l=x.l.values;c=x.c.values;v=x.v.values;atr=x.atr.values;base=x.base.values
    first=x['first'].values; up=x.up.values; n=len(x); out=[]
    FW=12 if etf else 24; SW=20 if etf else 36
    t0=25
    while t0<n-60:
        hit=None
        for N in range(3,7):
            s=t0-N+1; a0=atr[t0-N]
            if np.isnan(a0) or a0<=0: continue
            hi=h[s:t0+1].max(); drop=hi-l[t0]
            if drop<3.0*a0: continue
            if l[t0]>l[t0-19:t0+1].min(): continue
            bear=(c[s:t0+1]<o[s:t0+1])
            if bear.mean()<0.6: continue
            if (o[s:t0+1]-c[s:t0+1])[bear].sum()<0.7*drop: continue
            hit=(N,hi,drop,a0); break
        if hit is None: t0+=1; continue
        N,hi,drop,a0=hit; lo=l[t0]; tgt=lo+0.382*drop; t1=None
        for m in range(t0+1,min(n,t0+16)):
            if l[m]<lo: break              # 先破了新低，这个低点不算
            if c[m]>=tgt: t1=m; break
        if t1 is None: t0+=1; continue
        k=t1-t0; seg=slice(t0+1,t1+1)
        mono=all(l[i]>=l[i-1] for i in range(t0+1,t1+1))
        if k<=3 and mono: style='直线急拉'
        elif 6<=k<=15 and (c[seg]<o[seg]).any() and l[seg].min()>lo: style='慢慢盘涨'
        else: style='其他'
        vb=base[t0-N]
        if np.isnan(vb) or vb<=0: t0=t1+1; continue
        rv=v[seg].mean()/vb; mx=v[seg][c[seg]>o[seg]].max()/vb if (c[seg]>o[seg]).any() else 0
        if rv<0.8 and mx<=1.2: vol='缩量'
        elif v[t0]>=2.0*vb and (rv>=1.5 or mx>=2.0): vol='放量（低点也爆量）'
        elif rv>=1.5 or mx>=2.0: vol='放量（只看反弹）'
        else: vol='中间'
        fail=bool((c[t1+1:t1+1+FW]<lo).any())
        ok=False
        for m in range(t1+1,min(n,t1+1+SW)):
            if c[m]<lo: break
            if c[m]>hi: ok=True; break
        out.append(dict(style=style,vol=vol,fail=fail,ok=ok,up=bool(up[t1]),open=bool(first[t0] or first[t1])))
        t0=t1+1
    return out

def table(ev,title,P):
    P(f'### {title}（共 {len(ev)} 次）')
    P('| | 缩量 | 中间 | 放量（只看反弹） | 放量（低点也爆量） | 合计 |')
    P('|---|---|---|---|---|---|')
    for s in ('直线急拉','其他','慢慢盘涨'):
        row=[]
        for vv in ('缩量','中间','放量（只看反弹）','放量（低点也爆量）',None):
            e=[x for x in ev if x['style']==s and (vv is None or x['vol']==vv)]
            row.append(f'{np.mean([x["fail"] for x in e]):.0%} / {np.mean([x["ok"] for x in e]):.0%}（{len(e)}）' if e else '-（0）')
        P(f'| {s} | '+' | '.join(row)+' |')
    P('')

lines=[]; P=lines.append
P('格子里：再收破急跌最低点的比例 / 先收复起跌点的比例（次数）。ETF 看 t1 之后 12 根、收复看 20 根；币看 24 根、收复看 36 根。')
P('')
ea=etf_hour_all(); ev_e=[]
for t in ETF:
    ev_e+=events(prep(ea[ea.symbol==t].copy(),True),True)
del ea
ca=coin_hour_all(); ev_c=[]
for t in ('BTC','ETH'):
    ev_c+=events(prep(ca[ca.symbol==t].copy(),False),False)
table([e for e in ev_e if not e['open']],'ETF 1 小时 2015–2021（去掉开盘第一根）',P)
table([e for e in ev_e if not e['open'] and not e['up']],'ETF 1 小时，大周期不在涨（去掉开盘第一根）',P)
table([e for e in ev_e if not e['open'] and e['up']],'ETF 1 小时，大周期在涨（去掉开盘第一根）',P)
table([e for e in ev_e if e['open']],'ETF 1 小时，碰到开盘第一根的（单独放）',P)
table(ev_c,'币 1 小时 2017–2026',P)
table([e for e in ev_c if not e['up']],'币 1 小时，大周期不在涨',P)
table([e for e in ev_c if e['up']],'币 1 小时，大周期在涨',P)
txt='\n'.join(lines); print(txt)
import os; os.makedirs('/home/claude/stock_data/手册/297-输出',exist_ok=True)
open('/home/claude/stock_data/手册/297-输出/结果.md','w',encoding='utf-8').write(txt+'\n')
