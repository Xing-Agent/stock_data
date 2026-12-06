# -*- coding: utf-8 -*-
"""主-策略：把「有顶 / 没顶」的对照往前拉到 1971 年（纳斯达克综合指数，FRED 的 NASDAQCOM，只有收盘价）。
另看：没顶的急跌，高点那天和之前，价格以外的几样读数（VIX 1990 起、信用利差 BAA10Y 1986 起、已实现波动）。
高低点是事后认的（收盘价来回 10% 的转折），只当案例对照，不是能下单的规则。只读到 2021-12-31。"""
import pandas as pd, numpy as np
def rd(n):
    d=pd.read_csv(n+'.csv',parse_dates=['observation_date']).set_index('observation_date')[n]
    return pd.to_numeric(d,errors='coerce').dropna().loc[:'2021-12-31']
c=rd('NASDAQCOM'); vix=rd('VIXCLS'); baa=rd('BAA10Y')
ret=c.pct_change(); rv10=ret.rolling(10).std()*np.sqrt(252)*100; rv60=ret.rolling(60).std()*np.sqrt(252)*100
# 来回 10% 的转折
piv=[]; hi_i=0; lo_i=0; mode='up'; v=c.values
for i in range(1,len(v)):
    if mode=='up':
        if v[i]>v[hi_i]: hi_i=i
        elif v[i]<=v[hi_i]*0.9: piv.append(('H',hi_i)); mode='down'; lo_i=i
    else:
        if v[i]<v[lo_i]: lo_i=i
        elif v[i]>=v[lo_i]*1.1: piv.append(('L',lo_i)); mode='up'; hi_i=i
rows=[]
for k in range(len(piv)-1):
    if piv[k][0]!='H' or piv[k+1][0]!='L': continue
    h,l=piv[k][1],piv[k+1][1]
    if h<260: continue
    pk,tr=v[h],v[l]; d0,d1=c.index[h],c.index[l]
    near=int((v[h-120:h]>=pk*0.95).sum()); y12=(pk/v[h-252]-1)*100
    reb=lambda n:(v[min(l+n,len(v)-1)]/tr-1)*100
    seg=v[l+10:l+61]; retest=bool((seg<=tr*1.03).any()) if len(seg) else None
    half=tr+(pk-tr)/2; a=np.where(v[l:]>=half)[0]; a2=np.where(v[l:]>=pk)[0]
    g=lambda s,i:(float(s.reindex(c.index).ffill().iloc[i]) if pd.notna(s.reindex(c.index).ffill().iloc[i]) else None)
    b=baa.reindex(c.index).ffill(); bw=b-b.rolling(252).min()
    vx=vix.reindex(c.index).ffill()
    # 从高点起第一次收盘跌掉 5% 的那天
    f5=np.where(v[h:l+1]<=pk*0.95)[0]; i5=h+int(f5[0]) if len(f5) else None
    rows.append(dict(高点=str(d0.date()),低点=str(d1.date()),跌幅=round((tr/pk-1)*100,1),跌了几天=l-h,高位天数=near,前12月涨=round(y12,1),
        低点后20天反弹=round(reb(20),1),回头再探底=retest,收回一半几天=int(a[0]) if len(a) else None,收复几天=int(a2[0]) if len(a2) else None,
        高点时VIX=None if pd.isna(vx.iloc[h]) else round(float(vx.iloc[h]),1),
        高点前20天VIX变了=None if pd.isna(vx.iloc[h]) or pd.isna(vx.iloc[h-20]) else round(float(vx.iloc[h]-vx.iloc[h-20]),1),
        高点时利差比一年低点高=None if pd.isna(bw.iloc[h]) else round(float(bw.iloc[h]),2),
        高点时10天波动比60天=None if pd.isna(rv60.iloc[h]) else round(float(rv10.iloc[h]/rv60.iloc[h]),2),
        跌掉5pct那天=None if i5 is None else str(c.index[i5].date()),
        那天VIX=None if i5 is None or pd.isna(vx.iloc[i5]) else round(float(vx.iloc[i5]),1),
        那天VIX比高点时高=None if i5 is None or pd.isna(vx.iloc[i5]) or pd.isna(vx.iloc[h]) else round(float(vx.iloc[i5]-vx.iloc[h]),1),
        那天利差比一年低点高=None if i5 is None or pd.isna(bw.iloc[i5]) else round(float(bw.iloc[i5]),2),
        那天之后又跌=None if i5 is None else round((tr/v[i5]-1)*100,1)))
o=pd.DataFrame(rows)
o['组']=np.where(o['前12月涨']<0,'熊市途中的反弹高点',np.where(o['高位天数']>=50,'有顶',np.where(o['高位天数']<=30,'没顶','中间')))
o['段']=np.where(o['高点']<'2004','1972–2003','2004–2021')
o.to_csv('逐次_1971起.csv',index=False)
pd.set_option('display.width',260); pd.set_option('display.max_columns',40); pd.set_option('display.unicode.east_asian_width',True)
print(o[['高点','低点','跌幅','跌了几天','高位天数','前12月涨','低点后20天反弹','回头再探底','收回一半几天','收复几天','组']].to_string(index=False))
def agg(x): return pd.Series(dict(次数=len(x),跌幅中位=x['跌幅'].median(),跌幅最深=x['跌幅'].min(),跌了几天中位=x['跌了几天'].median(),反弹20天中位=x['低点后20天反弹'].median(),收回一半中位=x['收回一半几天'].median(),收复中位=x['收复几天'].median(),回头再探底=int(x['回头再探底'].sum())))
print(o.groupby(['段','组']).apply(agg).to_string()); print(o.groupby('组').apply(agg).to_string())
s=o[o['前12月涨']>=0]
for col in ['跌幅','跌了几天','收回一半几天','收复几天']: print(col,'和高位天数的秩相关',round(s['高位天数'].corr(s[col],method='spearman'),2),'n=',len(s))
print('--- 价格以外的读数（1990 年以后有 VIX 的）')
q=o[(o['高点时VIX'].notna())&(o['前12月涨']>=0)]
print(q[['高点','跌幅','跌了几天','组','高点时VIX','高点前20天VIX变了','高点时利差比一年低点高','高点时10天波动比60天','跌掉5pct那天','那天VIX','那天VIX比高点时高','那天利差比一年低点高','那天之后又跌']].to_string(index=False))
print(q.groupby('组')[['高点时VIX','高点前20天VIX变了','高点时利差比一年低点高','高点时10天波动比60天','那天VIX','那天VIX比高点时高','那天之后又跌']].median().to_string())
# 急跌里：跌掉 5% 那天 VIX 高低 和 之后又跌多少
qq=q[q['那天VIX'].notna()]
print('跌掉5%那天VIX 和 之后又跌 的秩相关',round(qq['那天VIX'].corr(qq['那天之后又跌'],method='spearman'),2),'n=',len(qq))
print('跌掉5%那天利差走阔 和 之后又跌',round(qq['那天利差比一年低点高'].corr(qq['那天之后又跌'],method='spearman'),2))
for th in (20,25,30):
    a_=qq[qq['那天VIX']>=th]['那天之后又跌']; b_=qq[qq['那天VIX']<th]['那天之后又跌']; print(f'那天VIX≥{th}: {len(a_)} 次, 之后又跌中位 {a_.median()}, 最深 {a_.min()}； <{th}: {len(b_)} 次, 中位 {b_.median()}, 最深 {b_.min()}')
for th in (0.3,0.5,0.8):
    a_=qq[qq['那天利差比一年低点高']>=th]['那天之后又跌']; b_=qq[qq['那天利差比一年低点高']<th]['那天之后又跌']; print(f'那天利差高出≥{th}: {len(a_)} 次, 中位 {a_.median()}, 最深 {a_.min()}； <{th}: {len(b_)} 次, 中位 {b_.median()}, 最深 {b_.min()}')
