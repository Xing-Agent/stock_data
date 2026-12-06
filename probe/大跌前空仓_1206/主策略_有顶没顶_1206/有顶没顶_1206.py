# -*- coding: utf-8 -*-
"""主-策略快查：有顶部（高位横得久）和没顶部的回撤，跌多深、跌多久、低点后反弹多快、有没有回头再探底。
用跑批-3《965》的案卷（事后认的高低点，只当案例对照，不是能下单的规则）。只读到 2021-12-31。"""
import pandas as pd, numpy as np
R='/home/claude/stock_data/'
d=pd.read_csv(R+'probe/大跌前空仓_1206/out_案卷/案卷.csv',parse_dates=['高点日','低点日'])
px={}
for t,p in (('SPY','market_ext_1105/指数ETF长历史_1120/SPY_日线.csv'),('QQQ','market_ext_1105/指数ETF长历史_1120/QQQ_日线.csv')):
    x=pd.read_csv(R+p,parse_dates=['date']).set_index('date'); x=x[x.index<='2021-12-31']
    k=x['adjusted_close']/x['close']; px[t]=pd.DataFrame({'C':x['adjusted_close'],'L':x['low']*k,'H':x['high']*k})
rows=[]
for _,r in d.iterrows():
    x=px[r['指数']]; i=x.index.get_loc(r['低点日']); lo=x['C'].iloc[i]; hi=x['C'].loc[r['高点日']]
    def reb(n): 
        j=min(i+n,len(x)-1); return round((x['C'].iloc[j]/lo-1)*100,1)
    # 低点后第 10~60 天里，收盘有没有回到离低点 3% 以内（回头再探底）
    seg=x['C'].iloc[i+10:i+61]; retest=bool((seg<=lo*1.03).any()) if len(seg) else None
    # 收回一半跌幅用了几天
    half=lo+(hi-lo)/2; after=x['C'].iloc[i:]; hh=after[after>=half]
    halfd=int(x.index.get_loc(hh.index[0])-i) if len(hh) else None
    rows.append(dict(指数=r['指数'],高点=str(r['高点日'].date()),低点=str(r['低点日'].date()),跌幅=r['跌幅pct'],跌了几天=r['跌了几天'],
        高位天数=r['高点前120天里离高点5%以内的天数'],前12月涨=r['高点前12个月涨了pct'],低点后20天反弹=reb(20),低点后40天反弹=reb(40),
        回头再探底=retest,收回一半几天=halfd,收复几天=r['收复用了几天']))
o=pd.DataFrame(rows)
o['组']=np.where(o['前12月涨']<0,'熊市途中的反弹高点',np.where(o['高位天数']>=50,'有顶（高位横了50天以上）',np.where(o['高位天数']<=30,'没顶（高位不到30天）','中间')))
o.to_csv('有顶没顶_逐次.csv',index=False)
pd.set_option('display.width',250); pd.set_option('display.unicode.east_asian_width',True)
print(o.sort_values(['组','高位天数']).to_string(index=False))
g=o.groupby('组').agg(次数=('跌幅','size'),跌幅中位=('跌幅','median'),跌幅最深=('跌幅','min'),跌了几天中位=('跌了几天','median'),
    反弹20天中位=('低点后20天反弹','median'),收回一半天数中位=('收回一半几天','median'),收复天数中位=('收复几天','median'),
    回头再探底次数=('回头再探底','sum'))
print(g.to_string()); g.to_csv('有顶没顶_分组.csv')
for c in ['跌幅','跌了几天','收回一半几天','收复几天','低点后20天反弹']:
    s=o[o['前12月涨']>=0]; print(c,'和高位天数的秩相关',round(s['高位天数'].corr(s[c],method='spearman'),2), 'n=',len(s))
