# 标普 1928–2021 每个大顶（回落≥20%）：200 日线换一半现金那条规矩，躲开了多少。只算价格，现金按 0 利息。2022 年起不读进计算、不打印。
import pandas as pd, numpy as np, os, sys
R='/home/claude/stock_data/'
x=pd.read_csv(R+'market_ext_1105/指数长历史_1123/标普500指数_日线.csv',usecols=['date','close'],parse_dates=['date'])
x=x[x.date<='2021-12-31'].dropna(); D=x.date.values; c=x.close.astype(float).values; n=len(c)
print(str(D[0])[:10],str(D[-1])[:10],n)
def tops(th=.2):
    r=[];hi=0;lo=0;down=False
    for i in range(n):
        if not down:
            if c[i]>=c[hi]: hi=i
            elif c[i]<=c[hi]*(1-th): down=True; lo=i
        else:
            if c[i]<c[lo]: lo=i
            elif c[i]>=c[lo]*(1+th): r.append((hi,lo)); down=False; hi=i
    if down: r.append((hi,lo))
    return r
def run(cut=.5,lo_n=3,hi_n=10):
    m=pd.Series(c).rolling(200).mean().values; w=np.zeros(n); out=False;armed=True;lo=hi=0;act=None;sh=1/c[0];cash=0;v=[];sell=[];buy=[]
    for i in range(n):
        if act=='S': k=sh*c[i]*cut; sh-=k/c[i]; cash+=k; out=True; sell.append(i)
        if act=='B': sh+=cash/c[i]; cash=0; out=False; armed=False; buy.append(i)
        act=None
        if m[i]==m[i]:
            lo=lo+1 if c[i]<m[i] else 0; hi=hi+1 if c[i]>m[i] else 0
            if hi and not out: armed=True
            if not out and armed and lo>=lo_n: act='S'
            elif out and hi>=hi_n: act='B'
        v.append(sh*c[i]+cash); w[i]=out
    return np.array(v),w,sell,buy
T=tops(); print('大顶',len(T))
dd=lambda v:(v/np.maximum.accumulate(v)-1).min()*100
for par in ((.5,3,10),(.5,3,5),(.5,3,20),(.5,2,10),(.5,5,10)):
    v,w,sell,buy=run(*par); rows=[]
    for h,l in T:
        a=(c[l]/c[h]-1)*100; b=(v[l]/v[h]-1)*100
        s=[i for i in sell if h<=i<=l]; at=(c[s[0]]/c[h]-1)*100 if s else None
        rows.append((str(D[h])[:10],str(D[l])[:10],round(a,1),round(b,1),round(b-a,1),bool(w[l]),None if at is None else round(at,1)))
    d=pd.DataFrame(rows,columns='顶 底 不换跌 换了跌 少亏 到底时换着 第一次卖时已跌'.split())
    y=(D[-1]-D[0])/np.timedelta64(1,'D')/365.25; A=lambda z:((z[-1]/z[0])**(1/y)-1)*100
    good=sum(c[b]<c[s] for s,b in zip(sell,buy))
    print(par,'少亏中间值',d.少亏.median(),'少亏>=5点的',int((d.少亏>=5).sum()),'/',len(d),'平均跌',round(d.不换跌.mean(),1),round(d.换了跌.mean(),1),'年化',round(A(c),2),round(A(v),2),'最深',round(dd(c),1),round(dd(v),1),'换了几次',len(sell),'买回更便宜',good,'/',len(buy))
    if par==(.5,3,10): print(d.to_string()); d.to_csv(R+'probe/大顶逃过几个_1224/逐个大顶.csv',index=False)
print('---- 老口径的 13 个大顶')
q=pd.read_csv(R+'probe/大周期三步走_1125/out/标普500指数_原来_每个大顶.csv'); print(list(q.columns))
col=[k for k in q.columns if '顶' in k or 'date' in k.lower() or '日' in k][0]
P=[int(np.searchsorted(D,np.datetime64(str(z)[:10]))) for z in q[col] if str(z)[:10]<'2022']
for par in ((.5,3,10),(.5,3,5),(.5,3,20),(.5,2,10),(.5,5,10)):
    v,w,sell,buy=run(*par); rows=[]
    for j,h in enumerate(P):
        e=P[j+1] if j+1<len(P) else n
        l=h+int(np.argmin(c[h:e])); a=(c[l]/c[h]-1)*100
        b=(v[h:l+1].min()/v[h]-1)*100
        s=[i for i in sell if h<=i<=l]
        rows.append((str(D[h])[:10],str(D[l])[:10],round(a,1),round(b,1),round(b-a,1),bool(w[l]),round((c[s[0]]/c[h]-1)*100,1) if s else None))
    d=pd.DataFrame(rows,columns='顶 底 不换跌 换了跌 少亏 到底时换着 第一次卖时已跌'.split())
    print(par,len(d),'到底时换着',int(d.到底时换着.sum()),'少亏>=5点',int((d.少亏>=5).sum()),'平均',round(d.不换跌.mean(),1),round(d.换了跌.mean(),1),'中间',d.不换跌.median(),d.换了跌.median(),'第一次卖时已跌中间',d.第一次卖时已跌.median())
    if par==(.5,3,10): print(d.to_string()); d.to_csv(R+'probe/大顶逃过几个_1224/老口径13个.csv',index=False)
