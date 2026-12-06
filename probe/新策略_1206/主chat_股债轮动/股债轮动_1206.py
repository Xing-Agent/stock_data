# -*- coding: utf-8 -*-
"""795 补：股债轮动（双动量，规则照《824》第 1 类）。只读到 2021-12-31。
下单那一刻知道什么：每月最后一个交易日收盘算，下月第一个交易日开盘调仓。
BIL 2007-05 才上市，之前「短债的 12 个月回报」用三个月国库券利率（DTB3）累出来代替，写明。"""
import pandas as pd, numpy as np, json, gzip
R='/home/claude/stock_data/'; END='2021-12-31'; SLIP=0.0005
def load(t):
    d=pd.read_csv(R+f'market_ext_1105/指数ETF长历史_1120/{t}_日线.csv',parse_dates=['date']).set_index('date').sort_index().loc[:END]
    k=d['adjusted_close']/d['close']; return pd.DataFrame({'O':d['open']*k,'C':d['adjusted_close']})
P={t:load(t) for t in ('SPY','EFA','AGG')}
j=json.load(gzip.open(R+'market_macro_1105/DTB3/daily.json.gz')); d=pd.DataFrame(j['data'])
tb=pd.Series(pd.to_numeric(d['close'],errors='coerce').values,index=pd.to_datetime(d['date'])).dropna().loc[:END]/100/252
cal=P['SPY'].index.intersection(P['EFA'].index).intersection(P['AGG'].index)
C=pd.DataFrame({t:P[t]['C'] for t in P}).reindex(cal); O=pd.DataFrame({t:P[t]['O'] for t in P}).reindex(cal)
cash=(1+tb.reindex(cal).ffill().fillna(0)).cumprod()
def run(look=252,safe='AGG',mode='dual'):
    ym=pd.Series(cal.to_period('M'),index=cal); last=ym.groupby(ym).apply(lambda x:x.index[-1]).values
    eq=1.0; hold=None; pend=None; out=[]; sw=0; hist=[]
    lastset=set(pd.to_datetime(last))
    for i,dt in enumerate(cal):
        if i>0 and hold: eq*=O[hold].iloc[i]/C[hold].iloc[i-1] if hold!='CASH' else 1
        if pend is not None and pend!=hold:
            eq*=(1-SLIP)**2 if hold else (1-SLIP); hold=pend; sw+=1
        pend=None
        if hold and hold!='CASH': eq*=C[hold].iloc[i]/O[hold].iloc[i]
        elif hold=='CASH' and i>0: eq*=cash.iloc[i]/cash.iloc[i-1]
        out.append(eq); hist.append(hold)
        if dt in lastset and i>=look:
            r={t:C[t].iloc[i]/C[t].iloc[i-look]-1 for t in ('SPY','EFA')}; rc=cash.iloc[i]/cash.iloc[i-look]-1
            w=max(r,key=r.get)
            if mode=='dual': pend=w if r[w]>rc else safe
            elif mode=='rel': pend=w
            elif mode=='abs_spy': pend='SPY' if r['SPY']>rc else safe
    return pd.Series(out,index=cal),pd.Series(hist,index=cal),sw
def st(e):
    y=(e.index[-1]-e.index[0]).days/365.25; a=e.resample('YE').last(); yr=a.pct_change().dropna(); y0=a.iloc[0]/e.iloc[0]-1
    return dict(年化=round(((e.iloc[-1]/e.iloc[0])**(1/y)-1)*100,1),最深亏=round((e/e.cummax()-1).min()*100,1),最差一年=round(min([y0]+list(yr))*100,1))
PER={'2005–2014':('2005-01-01','2014-12-31'),'2015–2021':('2015-01-01','2021-12-31')}
res={}
for nm,(a,b) in PER.items():
    res[nm]={}
    for lab,kw in (('默认（回看 12 个月，不行就拿债）',{}),('回看 6 个月',dict(look=126)),('回看 9 个月',dict(look=189)),('不行就拿现金（国库券）',dict(safe='CASH')),
                   ('只比美股和海外谁强，不躲',dict(mode='rel')),('只看美股自己，不行就拿债',dict(mode='abs_spy'))):
        e,h,sw=run(**kw); x=st(e[a:b]); hh=h[a:b]; x['各拿了多少天比例']={k:round(v*100) for k,v in hh.value_counts(normalize=True).items()}
        x['换仓次数']=int((hh!=hh.shift()).sum()-1); res[nm][lab]=x
    # 各年
    e,h,_=run(); ee=e[a:b]; yy=ee.resample('YE').last(); yr=yy.pct_change(); yr.iloc[0]=yy.iloc[0]/ee.iloc[0]-1
    res[nm]['默认·各年%']={str(k.year):round(v*100,1) for k,v in yr.items()}
json.dump(res,open('out_股债轮动.json','w'),ensure_ascii=False,indent=1)
for nm in res:
    print(nm)
    for k,v in res[nm].items(): print('  ',k,json.dumps(v,ensure_ascii=False))
